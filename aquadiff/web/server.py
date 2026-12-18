"""Lightweight zero-framework Web Workbench server for AquaDiff-Bench v1.1.

Serves:
  - Deterministic zero-LLM single query (`POST /api/query`)
  - Deterministic zero-LLM batch engineering query (`POST /api/batch`)
  - Repaired-R2 Natural-Language SLM streaming pipeline (`POST /api/ask_stream`)
  - Live database, solubility, applicability-domain & scatter metadata (`GET /api/meta`)
  - In-app OpenAI-compatible LLM endpoint configuration (`GET/POST /api/config`)
"""

from __future__ import annotations

import csv
import json
import mimetypes
import os
import re
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .. import __version__
from ..core import (
    FINAL_SYSTEM,
    INTENT_SYSTEM,
    LLMClient,
    Tools,
    build_tool_block,
    canonical_ml_value,
    check_faithfulness,
    compute_sweep,
    evaluate_batch,
    evaluate_structured,
    get_system_catalog,
    host_direct_final,
    host_validate,
    route_condition,
)
from ..paths import get_repo_root

_CANDIDATE_STATIC = Path(__file__).resolve().parent / "static"
STATIC_DIR = _CANDIDATE_STATIC if _CANDIDATE_STATIC.is_dir() else (get_repo_root() / "aquadiff" / "web" / "static")

# Audited real Stage-1 intent payloads from Qwen3-4B-Instruct-2507 (Q4_K_M),
# replayed through the LIVE deterministic R2 backend so GPU-less reviewers
# can inspect the full 5-stage constrained-SLM workflow transparently.
AUDITED_REPLAY_CASES: dict[str, dict[str, Any]] = {
    "db_hit": {
        "question": "What is the mutual diffusion coefficient of aqueous NaCl at 25 °C and 1.0 mol/L?",
        "intent": {
            "status": "ok",
            "system": "NaCl-H2O",
            "temperature": 25,
            "temperature_unit": "C",
            "concentration": 1.0,
            "concentration_unit": "mol/L",
            "issues": [],
        },
        "model_label": "Qwen3-4B-Instruct-2507 (Audited R2 Replay · Live Router)",
    },
    "sat_clamp_ml": {
        "question": "Predict the mutual diffusion coefficient of KCl-H2O at T = 298.15 K and c = 6.0 mol/L.",
        "intent": {
            "status": "ok",
            "system": "KCl-H2O",
            "temperature": 298.15,
            "temperature_unit": "K",
            "concentration": 6.0,
            "concentration_unit": "mol/L",
            "issues": [],
        },
        "model_label": "Qwen3-4B-Instruct-2507 (Audited R2 Replay · Live Router)",
    },
    "metastable_db": {
        "question": "What is the diffusion coefficient of KCl-H2O at 293.0 K and 4.45 mol/L?",
        "intent": {
            "status": "ok",
            "system": "KCl-H2O",
            "temperature": 293.0,
            "temperature_unit": "K",
            "concentration": 4.45,
            "concentration_unit": "mol/L",
            "issues": [],
        },
        "model_label": "Qwen3-4B-Instruct-2507 (Audited R2 Replay · Live Router)",
    },
    "ood_refusal": {
        "question": "Predict the mutual diffusion coefficient of LiCl-H2O at T = 250 K and c = 2.0 mol/L.",
        "intent": {
            "status": "ok",
            "system": "LiCl-H2O",
            "temperature": 250,
            "temperature_unit": "K",
            "concentration": 2.0,
            "concentration_unit": "mol/L",
            "issues": [],
        },
        "model_label": "Qwen3-4B-Instruct-2507 (Audited R2 Replay · Live Router)",
    },
    "unit_refusal": {
        "question": "What is the diffusion coefficient of 10 wt% NaCl aqueous solution at 298.15 K?",
        "intent": {
            "status": "ok",
            "system": "NaCl-H2O",
            "temperature": 298.15,
            "temperature_unit": "K",
            "concentration": 10,
            "concentration_unit": "wt_percent",
            "issues": [],
        },
        "model_label": "Qwen3-4B-Instruct-2507 (Audited R2 Replay · Live Router)",
    },
}

MIXED_BATCH_PRESET: list[dict[str, Any]] = [
    {"id": "M01", "system": "NaCl-H2O", "T_K": 298.15, "c_mol_L": 1.0},
    {"id": "M02", "system": "NaCl-H2O", "T_K": 323.15, "c_mol_L": 2.5},
    {"id": "M03", "system": "KCl-H2O", "T_K": 298.15, "c_mol_L": 1.0},
    {"id": "M04", "system": "KCl-H2O", "T_K": 298.15, "c_mol_L": 6.0},
    {"id": "M05", "system": "KCl-H2O", "T_K": 293.0, "c_mol_L": 4.45},
    {"id": "M06", "system": "LiCl-H2O", "T_K": 298.15, "c_mol_L": 2.0},
    {"id": "M07", "system": "LiCl-H2O", "T_K": 250.0, "c_mol_L": 2.0},
    {"id": "M08", "system": "CaCl2-H2O", "T_K": 298.15, "c_mol_L": 1.0},
    {"id": "M09", "system": "CaCl2-H2O", "T_K": 340.0, "c_mol_L": 1.0},
    {"id": "M10", "system": "MgSO4-H2O", "T_K": 298.15, "c_mol_L": 1.0},
]


class AppState:
    """Thread-safe container holding frozen Tools, LLMClient, and cached catalog."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:1234/v1",
        model: str = "qwen3-4b-instruct-2507",
        api_key: str | None = None,
        extra_body: dict[str, Any] | None = None,
        mock_llm: bool = False,
        config_path: str | Path | None = None,
        use_saved_config: bool = True,
    ) -> None:
        self.lock = threading.Lock()
        self.tools = Tools()
        self.config_path: Path | None = Path(config_path) if config_path else None
        self.remember_api_key: bool = False
        api_type = "auto"

        if use_saved_config and self.config_path and self.config_path.is_file() and not mock_llm:
            try:
                saved = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    base_url = str(saved.get("base_url") or base_url)
                    model = str(saved.get("model") or model)
                    api_type = str(saved.get("api_type") or "auto")
                    if saved.get("extra_body") is not None:
                        extra_body = saved.get("extra_body")
                    self.remember_api_key = bool(saved.get("remember_api_key", False))
                    if api_key is None and self.remember_api_key and saved.get("api_key"):
                        api_key = str(saved.get("api_key"))
            except Exception:
                pass

        self.llm = LLMClient(
            base_url=base_url,
            model=model,
            api_key=api_key,
            extra_body=extra_body,
            api_type=api_type,
            mock=mock_llm,
        )
        self._meta_cache: dict[str, Any] | None = None

    def _persist_config(self) -> None:
        if not self.config_path or self.llm.mock:
            return
        data: dict[str, Any] = {
            "base_url": self.llm.base_url,
            "model": self.llm.model,
            "api_type": self.llm.api_type,
            "extra_body": self.llm.extra_body,
            "remember_api_key": self.remember_api_key,
        }
        if self.remember_api_key and self.llm.api_key:
            data["api_key"] = self.llm.api_key
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def get_meta(self) -> dict[str, Any]:
        with self.lock:
            if self._meta_cache is None:
                self._meta_cache = get_system_catalog(self.tools, include_points=True)
            return self._meta_cache

    def config_summary(self, probe: bool = False, probe_timeout: float = 2.5) -> dict[str, Any]:
        with self.lock:
            llm = self.llm
            info: dict[str, Any] = {
                "version": __version__,
                "base_url": llm.base_url,
                "model": llm.model,
                "api_type": llm.api_type,
                "has_api_key": bool(llm.api_key),
                "remember_api_key": self.remember_api_key,
                "persisted": bool(self.config_path),
                "extra_body": llm.extra_body,
                "mock": llm.mock,
            }
        if probe:
            info["probe"] = llm.probe(timeout=probe_timeout)
        return info

    def probe_models(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Probe available models for a candidate provider/key without mutating active state."""
        with self.lock:
            cur_url = self.llm.base_url
            cur_key = self.llm.api_key
            cur_mock = self.llm.mock
        base_url = str(payload.get("base_url") or cur_url).strip()
        api_type = str(payload.get("api_type") or "auto").strip()
        api_key = payload.get("api_key")
        if api_key == "__KEEP__" or api_key is None:
            api_key = cur_key
        elif str(api_key).strip() == "":
            api_key = None
        else:
            api_key = str(api_key).strip()
        tmp = LLMClient(base_url=base_url, api_key=api_key, api_type=api_type, mock=cur_mock)
        res = tmp.probe(timeout=6.0)
        return {"base_url": tmp.base_url, "api_type": tmp.api_type, **res}

    def update_llm(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            base_url = str(payload.get("base_url") or self.llm.base_url).strip()
            model = str(payload.get("model") or self.llm.model or "").strip()
            api_type = str(payload.get("api_type") or "auto").strip()
            api_key = payload.get("api_key")
            if api_key == "__KEEP__" or api_key is None:
                api_key = self.llm.api_key
            elif str(api_key).strip() == "":
                api_key = None
            else:
                api_key = str(api_key).strip()
            extra_body = payload.get("extra_body")
            if isinstance(extra_body, str):
                extra_body = json.loads(extra_body) if extra_body.strip() else None
            if "remember_api_key" in payload:
                self.remember_api_key = bool(payload.get("remember_api_key"))
            self.llm = LLMClient(
                base_url=base_url,
                model=model,
                api_key=api_key,
                extra_body=extra_body,
                api_type=api_type,
                mock=self.llm.mock,
            )
            self._persist_config()
        return self.config_summary(probe=True, probe_timeout=5.0)


def _load_fo_preset_rows() -> list[dict[str, Any]]:
    fo_path = get_repo_root() / "examples" / "fo_case_study" / "FO_flux_ABCE_57_conditions.csv"
    with open(fo_path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _build_stage_meta(tools: Tools, r: dict[str, Any], condition: dict[str, Any]) -> dict[str, Any]:
    sysid = condition["system"]
    reg_sys = tools.registry_systems.get(sysid, {})
    ad = tools.domains.get(sysid, {})
    base: dict[str, Any] = {
        "system": sysid,
        "temperature_K": round(condition["temperature_K"], 4),
        "concentration_mol_L": round(condition["concentration_mol_L"], 6),
        "effective_concentration_mol_L": round(
            r["saturation_clamp"]["c_sat_mol_L"] if r.get("saturation_clamp") else condition["concentration_mol_L"],
            6,
        ),
        "registry_fp": tools.registry_fp[:8],
        "model_display": reg_sys.get("registered_model_display"),
        "cv_mdape_percent": round(float(reg_sys.get("primary_metric_value_cv", 0.0)), 2),
        "domain_T": [ad.get("temperature_K", {}).get("min"), ad.get("temperature_K", {}).get("max")],
        "domain_c": [ad.get("concentration_mol_L", {}).get("min"), ad.get("concentration_mol_L", {}).get("max")],
    }
    if r["route"].startswith("db_hit"):
        db = r["db"]
        base.update(
            {
                "kind": "db_hit",
                "n_records": db["n_records"],
                "value_min": db["value_min_1e9_m2_s"],
                "value_max": db["value_max_1e9_m2_s"],
                "lineage_ids": db["lineage_ids"],
                "references": db["references"],
            }
        )
    elif r["route"] == "ml":
        base.update({"kind": "ml"})
    else:
        base.update(
            {
                "kind": "refuse",
                "out_fields": r.get("ml", {}).get("out_of_domain_fields", []),
            }
        )
    return base


_NUMERIC_OR_VALUE_RE = re.compile(
    r"(\d+(\.\d+)?\s*(k\b|°?c\b|°?f\b|mol/l|mmol/l|g/l|mol/kg|wt%|%|m\b))"
    r"|(\b(predict|calculate|compute|estimate|what\s+is\s+the\s+(mutual\s+)?diffusion|find\s+d\b|diffusion\s+coefficient\s+of\b))"
    r"|((多少|多大|是多少|查询|预测|计算|求).{0,16}(扩散系数|互扩散))"
    r"|((扩散系数|互扩散).{0,8}(多少|多大|是多少|为多少))",
    re.I,
)
_SALT_OR_PROP_RE = re.compile(
    r"(nacl|kcl|licl|cacl|mgso|na2so|kbr|nabr|seawater|brine|diffus|氯化钠|氯化钾|氯化锂|氯化钙|硫酸镁|硫酸钠|溴化钾|海水|盐水|扩散|浓度|温度)",
    re.I,
)
_VAGUE_COND_RE = re.compile(
    r"(\b(room\s+temp(?:erature)?|ambient\s+temp(?:erature)?|saturated|supersaturated)\b)|(室温|常温|过饱和|饱和浓度)",
    re.I,
)
_DIFF_TERM_RE = re.compile(r"(\b(diffusion|diffusivity)\b|扩散系数|互扩散)", re.I)

DISCUSSION_SYSTEM = (
    "You are the scientific assistant embedded inside AquaDiff-Bench v1.1 (an auditable aqueous "
    "electrolyte mutual-diffusion workbench covering NaCl-H2O, KCl-H2O, LiCl-H2O, and CaCl2-H2O). "
    "Chat naturally and helpfully in the user's language (English or Chinese) for greetings, general "
    "conversation, physical-chemistry explanations, and interpretation of verified results.\n"
    "WORKBENCH ARCHITECTURE FACTS (for accurate explanations):\n"
    "- Every numerical diffusion query runs through the deterministic Repaired-R2 router: "
    "(1) DuckDB exact experimental record lookup (785 records, 45 lineages; supersaturated measured "
    "records are returned as-is with metastable disclosure); "
    "(2) CRC Handbook (92nd ed.) equilibrium solubility check c_sat(T) with 1% tolerance (if c > 1.01*c_sat "
    "and not in DB, concentration is clamped to c_sat(T) with mandatory disclosure, then re-queried); "
    "(3) Rectangular applicability-domain box gate -> frozen per-system ML regressor (GPR / Polynomial Ridge / GBDT) "
    "or structured out-of-domain refusal.\n"
    "HARD SCIENTIFIC GUARDRAILS:\n"
    "1. NEVER invent, guess, or estimate any new numerical diffusion coefficient D value. "
    "Only cite numerical values explicitly present in the provided verified context.\n"
    "2. If the user asks for a new condition's numerical diffusion coefficient, ask them to specify "
    "the electrolyte system, temperature (with unit), and concentration (with unit) so AquaDiff-Bench's "
    "deterministic R2 router can evaluate it."
)


def is_conceptual_discussion(question: str) -> bool:
    """Fail-closed gate: structured/vague property-lookup queries stay on the strict R2 router;
    general chat, greetings, and conceptual/follow-up questions enter bounded LLM discussion."""
    q = (question or "").strip()
    if not q:
        return False
    if _NUMERIC_OR_VALUE_RE.search(q):
        return False
    # Any explicit number combined with salt/diffusion/T/c terms stays on the strict R2 router
    if re.search(r"\d", q) and _SALT_OR_PROP_RE.search(q):
        return False
    # Vague condition + salt/electrolyte query (e.g. "NaCl diffusion at room temperature" or
    # "NaCl at room temperature and saturated concentration") -> R2 clarify
    if _VAGUE_COND_RE.search(q) and _SALT_OR_PROP_RE.search(q):
        if _DIFF_TERM_RE.search(q) or re.search(r"(nacl|kcl|licl|cacl|mgso|kbr|氯化钠|氯化钾|氯化锂|氯化钙)", q, re.I):
            return False
    return True


def _offline_discussion_reply(question: str, meta: dict[str, Any], last_context: dict[str, Any] | None) -> str:
    zh = bool(re.search(r"[\u4e00-\u9fff]", question))
    ql = question.lower()
    if last_context and any(k in ql for k in ("explain", "interpret", "above", "result", "why", "解释", "解读", "为什么", "上面")):
        f = last_context.get("final") or {}
        c = last_context.get("condition") or {}
        if f.get("answer_type") == "value":
            if zh:
                return (
                    f"上一条结果针对 {c.get('system', '该体系')}（T = {c.get('temperature_K')} K，c = {c.get('concentration_mol_L')} mol/L），"
                    f"经确定性路由返回 D = {f.get('diffusion_1e9_m2_s')} × 10⁻⁹ m²/s（来源类型：{f.get('source_type')}；"
                    f"溯源：{f.get('source_reference')}）。"
                    + (f" 补充披露：{f.get('notes')}" if f.get("notes") else "")
                    + " 如需更深入的物化机理解读，可在左下角设置（⚙ → Model Endpoint）接入本地或云端大模型。"
                )
            return (
                f"The previous verified result for {c.get('system', 'this system')} (T = {c.get('temperature_K')} K, "
                f"c = {c.get('concentration_mol_L')} mol/L) returned D = {f.get('diffusion_1e9_m2_s')} × 10⁻⁹ m² s⁻¹ "
                f"via {f.get('source_type')} ({f.get('source_reference')})."
                + (f" Disclosure: {f.get('notes')}" if f.get("notes") else "")
                + " Connect an optional SLM/LLM in Settings (⚙ → Model Endpoint) for open-ended physical-chemistry discussion."
            )
    sys_lines = ", ".join(f"{s['system']} (T {s['domain_T'][0]}–{s['domain_T'][1]} K, c ≤ {s['domain_c'][1]} M)" for s in meta["systems"])
    if zh:
        return (
            f"AquaDiff-Bench v1.1 支持 4 种水溶液体系：{sys_lines}（共 {meta['total_records']} 条文献实测记录，{meta['total_lineages']} 个谱系）。"
            "所有数值查询严格按「DuckDB 实测查库 → CRC 平衡饱和检查（超饱和实测保留亚稳披露，未命中则夹取至饱和点）→ 适用域盒检验与冻结 ML 预测/结构化拒绝」执行。"
            "当前为离线确定性模式；如需多轮概念探讨，可在 ⚙ → Model Endpoint 接入本地或云端大模型。"
        )
    return (
        f"AquaDiff-Bench v1.1 covers four binary aqueous electrolytes: {sys_lines} "
        f"({meta['total_records']} curated records across {meta['total_lineages']} lineages). "
        "Every numerical query is strictly routed through DuckDB lookup → CRC saturation check (τ = 1%) → "
        "applicability-domain gating over frozen ML models or structured refusal. "
        "Currently running offline; connect an SLM/LLM in Settings (⚙ → Model Endpoint) for extended conceptual discussion."
    )


def run_discussion_turn(
    state: AppState,
    question: str,
    last_context: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Bounded non-numeric conceptual/explanatory discussion turn."""
    meta = state.get_meta()
    ctx_summary = ""
    if last_context:
        ctx_summary = "\nLast verified routed record in this session:\n" + json.dumps(
            {
                "question": last_context.get("question"),
                "condition": last_context.get("condition"),
                "final": last_context.get("final"),
            },
            ensure_ascii=False,
        )
    sys_brief = "; ".join(
        f"{s['system']}: {s['n_records']} records, domain T={s['domain_T']} K, c={s['domain_c']} mol/L, model={s['model']}"
        for s in meta["systems"]
    )
    model_brief = f"Active connected model: {state.llm.model or 'offline'}."
    user_prompt = f"Workbench facts: {sys_brief}. {model_brief}{ctx_summary}\n\nUser message: {question}"
    used_llm = False
    try:
        answer_text, _lat = state.llm.chat_text(
            DISCUSSION_SYSTEM, user_prompt, max_tokens=2048, retries=2, history=history
        )
        used_llm = True
    except RuntimeError:
        answer_text = _offline_discussion_reply(question, meta, last_context)

    return {
        "question": question,
        "replay": False,
        "mode": "discussion",
        "stages": [],
        "condition": None,
        "final": {
            "answer_type": "discussion",
            "source_type": "discussion_llm" if used_llm else "discussion_offline",
            "source_reference": "",
            "notes": answer_text,
        },
        "faithfulness": None,
        "meta": {"kind": "discussion", "non_numeric": True, "used_llm": used_llm},
    }


def run_slm_pipeline(
    state: AppState,
    question: str,
    host_direct_payload: bool = True,
    replay_case: str | None = None,
    last_context: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
    on_stage: Any = None,
) -> dict[str, Any]:
    """Execute the Repaired-R2 constrained-SLM pipeline (or fail-closed conceptual discussion)."""
    if not replay_case and is_conceptual_discussion(question):
        return run_discussion_turn(state, question, last_context=last_context, history=history)

    stages: list[dict[str, Any]] = []

    def emit(stage: dict[str, Any]) -> None:
        stages.append(stage)
        if on_stage:
            on_stage(stage)

    is_replay = bool(replay_case and replay_case in AUDITED_REPLAY_CASES)
    if is_replay:
        rc = AUDITED_REPLAY_CASES[replay_case]  # type: ignore[index]
        question = rc["question"]
        intent = dict(rc["intent"])
        raw1 = json.dumps(intent, ensure_ascii=False, indent=2)
        lat1 = 0.01
        model_label = rc["model_label"]
    else:
        llm = state.llm
        host = (llm.base_url.split("//", 1)[-1].split("/", 1)[0]) if llm.base_url else ""
        model_label = f"{llm.model or 'unconfigured'} @ {host}" if host else (llm.model or "unconfigured")
        try:
            intent, raw1, lat1 = llm.chat_json(INTENT_SYSTEM, question, max_tokens=2048, retries=2)
        except RuntimeError as exc:
            emit(
                {
                    "n": 1,
                    "role": "llm",
                    "code": "intent",
                    "status": "fail",
                    "lat_ms": 0,
                    "model": model_label,
                    "error": str(exc),
                }
            )
            return {
                "question": question,
                "replay": False,
                "stages": stages,
                "condition": None,
                "final": {
                    "answer_type": "clarify",
                    "source_type": "none",
                    "source_reference": "",
                    "notes": (
                        f"LLM endpoint unreachable ({exc}). Switch to Deterministic Query tab "
                        "for zero-LLM instant lookup/prediction, or configure an OpenAI-compatible "
                        "endpoint in LLM Settings."
                    ),
                },
                "faithfulness": None,
                "meta": {"kind": "error"},
            }

    if intent is None:
        emit(
            {
                "n": 1,
                "role": "llm",
                "code": "intent",
                "status": "fail",
                "lat_ms": round(lat1 * 1000, 1),
                "model": model_label,
                "raw": raw1,
                "error": "JSON parsing failed",
            }
        )
        return {
            "question": question,
            "replay": is_replay,
            "stages": stages,
            "condition": None,
            "final": {
                "answer_type": "clarify",
                "source_type": "none",
                "source_reference": "",
                "notes": "Unable to parse structured condition JSON from natural-language input.",
            },
            "faithfulness": {"faithful": True, "violations": [], "checks": {}, "host_authored": True},
            "meta": {"kind": "clarify"},
        }

    emit(
        {
            "n": 1,
            "role": "llm",
            "code": "intent",
            "status": "ok",
            "lat_ms": round(lat1 * 1000, 1),
            "model": model_label,
            "replay": is_replay,
            "intent": intent,
            "raw": raw1,
        }
    )

    # Stage 2: Deterministic host validation & unit conversion
    t2 = time.perf_counter()
    ok, condition, decision = host_validate(intent)
    lat2_ms = round((time.perf_counter() - t2) * 1000, 2)
    if not ok or condition is None:
        emit(
            {
                "n": 2,
                "role": "host",
                "code": "validate",
                "status": "fail",
                "lat_ms": lat2_ms,
                "decision": decision,
            }
        )
        return {
            "question": question,
            "replay": is_replay,
            "stages": stages,
            "condition": None,
            "route_result": decision,
            "final": {
                "answer_type": "clarify" if decision and decision["route"] == "clarify" else "refusal",
                "source_type": "none",
                "source_reference": "",
                "notes": decision.get("reason", "") if decision else "",
            },
            "faithfulness": {"faithful": True, "violations": [], "checks": {"host_direct": True}, "host_authored": True},
            "meta": {"kind": "refuse_validation"},
        }

    conversions: list[str] = []
    if abs(condition["temperature_K"] - float(intent.get("temperature") or 0)) > 1e-9:
        conversions.append(f"{intent['temperature']} {intent.get('temperature_unit', '')} -> {condition['temperature_K']:.2f} K")
    if abs(condition["concentration_mol_L"] - float(intent.get("concentration") or 0)) > 1e-9:
        conversions.append(f"{intent['concentration']} {intent.get('concentration_unit', '')} -> {condition['concentration_mol_L']:.6g} mol/L")

    emit(
        {
            "n": 2,
            "role": "host",
            "code": "validate",
            "status": "ok",
            "lat_ms": lat2_ms,
            "condition": condition,
            "conversions": conversions,
        }
    )

    # Stage 3 & 4: Deterministic Routing + Canonical Tool Block (under lock)
    t3 = time.perf_counter()
    with state.lock:
        r = route_condition(
            state.tools,
            condition["system"],
            condition["temperature_K"],
            condition["concentration_mol_L"],
        )
        block = build_tool_block(question, r, condition)
        meta = _build_stage_meta(state.tools, r, condition)
    lat3_ms = round((time.perf_counter() - t3) * 1000, 2)

    sat_info = r.get("saturation", {})
    sat_state = None
    if not r["route"].startswith("db_hit"):
        sat_state = ("clamped" if sat_info.get("exceeded") else "ok") if sat_info.get("checked") else "skipped"

    emit(
        {
            "n": 3,
            "role": "host",
            "code": "route",
            "status": "fail" if r["route"] == "refuse_out_of_domain" else "ok",
            "lat_ms": lat3_ms,
            "route": r["route"],
            "trace": r["trace"],
            "sat_state": sat_state,
            "saturation": sat_info,
            "saturation_clamp": r.get("saturation_clamp"),
            "supersaturation_advisory": r.get("supersaturation_advisory", False),
            "meta": meta,
        }
    )
    emit(
        {
            "n": 4,
            "role": "host",
            "code": "tool_block",
            "status": "ok",
            "lat_ms": 0.1,
            "tool_block": block,
        }
    )

    # Stage 5: Repaired-R2 Host-Direct Payload OR LLM Transcription + Strict R2 Audit
    if host_direct_payload or is_replay:
        t5 = time.perf_counter()
        final, faith = host_direct_final(r, condition)
        emit(
            {
                "n": 5,
                "role": "host",
                "code": "final",
                "status": "ok",
                "mode": "host_direct_payload",
                "lat_ms": round((time.perf_counter() - t5) * 1000, 2),
                "raw": json.dumps(final, ensure_ascii=False, indent=2),
            }
        )
    else:
        try:
            final, raw2, lat2 = state.llm.chat_json(FINAL_SYSTEM, block, max_tokens=2048, retries=2)
        except RuntimeError as exc:
            emit(
                {
                    "n": 5,
                    "role": "llm",
                    "code": "final",
                    "status": "fail",
                    "mode": "llm_transcription",
                    "lat_ms": 0,
                    "error": str(exc),
                }
            )
            return {
                "question": question,
                "replay": False,
                "stages": stages,
                "condition": condition,
                "route_result": r,
                "final": {
                    "answer_type": "clarify",
                    "source_type": "none",
                    "source_reference": "",
                    "notes": f"Stage-5 LLM transcription failed: {exc}",
                },
                "faithfulness": {"faithful": False, "violations": ["stage5_llm_error"], "checks": {}, "host_authored": False},
                "meta": meta,
            }
        if final is None:
            final = {"answer_type": "clarify", "source_type": "none", "source_reference": "", "notes": "Stage-5 JSON parse failure."}
        faith = check_faithfulness(r, final)
        emit(
            {
                "n": 5,
                "role": "llm",
                "code": "final",
                "status": "ok" if faith["faithful"] else "fail",
                "mode": "llm_transcription",
                "lat_ms": round(lat2 * 1000, 1),
                "raw": raw2,
            }
        )

    return {
        "question": question,
        "replay": is_replay,
        "stages": stages,
        "condition": condition,
        "route_result": r,
        "final": final,
        "faithfulness": faith,
        "meta": meta,
    }


def make_handler(state: AppState):
    class AquaDiffHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

        def _send_bytes(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj: Any) -> None:
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_bytes(code, data, "application/json; charset=utf-8")

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("gbk", errors="replace")
            return json.loads(text) if text.strip() else {}

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                html = (STATIC_DIR / "index.html").read_bytes()
                self._send_bytes(200, html, "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                rel = path[len("/static/"):]
                if ".." in rel or "/" in rel or "\\" in rel:
                    self._send_bytes(403, b"forbidden", "text/plain")
                    return
                fpath = STATIC_DIR / rel
                if not fpath.is_file():
                    self._send_bytes(404, b"not found", "text/plain")
                    return
                ctype, _ = mimetypes.guess_type(str(fpath))
                self._send_bytes(200, fpath.read_bytes(), f"{ctype or 'application/octet-stream'}; charset=utf-8")
                return
            if path == "/api/meta":
                self._send_json(200, state.get_meta())
                return
            if path == "/api/config":
                probe = "probe=1" in (parsed.query or "")
                self._send_json(200, state.config_summary(probe=probe))
                return
            if path == "/api/health":
                self._send_json(200, {"status": "ok", "version": __version__})
                return
            self._send_bytes(404, b"not found", "text/plain")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/api/config":
                try:
                    body = self._read_json()
                    self._send_json(200, state.update_llm(body))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/models":
                try:
                    body = self._read_json()
                    self._send_json(200, state.probe_models(body))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/query":
                try:
                    body = self._read_json()
                    with state.lock:
                        res = evaluate_structured(
                            state.tools,
                            system=str(body.get("system", "")),
                            temperature=body.get("temperature"),  # type: ignore[arg-type]
                            concentration=body.get("concentration"),  # type: ignore[arg-type]
                            temperature_unit=str(body.get("temperature_unit", "K")),
                            concentration_unit=str(body.get("concentration_unit", "mol/L")),
                        )
                    self._send_json(200, res)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/sweep":
                try:
                    body = self._read_json()
                    with state.lock:
                        out = compute_sweep(
                            state.tools,
                            system=str(body.get("system", "")),
                            axis=str(body.get("axis", "c")),
                            fixed_value=float(body.get("fixed_value", 298.15)),
                            n_points=int(body.get("n_points", 80)),
                        )
                    self._send_json(200, out)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/batch":
                try:
                    body = self._read_json()
                    preset = body.get("preset")
                    if preset == "fo_57":
                        rows = _load_fo_preset_rows()
                    elif preset == "mixed_10":
                        rows = list(MIXED_BATCH_PRESET)
                    else:
                        rows = body.get("rows") or []
                    with state.lock:
                        out = evaluate_batch(state.tools, rows)
                    self._send_json(200, out)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/ask_stream":
                try:
                    body = self._read_json()
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                    return
                question = str(body.get("question", "")).strip()
                host_direct = bool(body.get("host_direct_payload", True))
                replay_case = body.get("replay_case")
                last_context = body.get("context") if isinstance(body.get("context"), dict) else None
                history = body.get("history") if isinstance(body.get("history"), list) else None

                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                alive = {"ok": True}

                def send_line(obj: dict[str, Any]) -> None:
                    if not alive["ok"]:
                        return
                    try:
                        data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
                        self.wfile.write(f"{len(data):X}\r\n".encode("ascii") + data + b"\r\n")
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        alive["ok"] = False

                try:
                    result = run_slm_pipeline(
                        state,
                        question=question,
                        host_direct_payload=host_direct,
                        replay_case=replay_case,
                        last_context=last_context,
                        history=history,
                        on_stage=lambda st: send_line({"type": "stage", "stage": st}),
                    )
                    send_line(
                        {
                            "type": "final",
                            "question": result["question"],
                            "replay": result["replay"],
                            "condition": result.get("condition"),
                            "final": result["final"],
                            "faithfulness": result["faithfulness"],
                            "meta": result.get("meta"),
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    send_line({"type": "error", "error": str(exc)})
                try:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                return

            self._send_bytes(404, b"not found", "text/plain")

    return AquaDiffHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8317,
    base_url: str = "http://127.0.0.1:1234/v1",
    model: str = "qwen3-4b-instruct-2507",
    api_key: str | None = None,
    extra_body: dict[str, Any] | None = None,
    mock_llm: bool = False,
    config_path: str | Path | None = None,
    use_saved_config: bool = True,
) -> tuple[ThreadingHTTPServer, AppState]:
    state = AppState(
        base_url=base_url,
        model=model,
        api_key=api_key,
        extra_body=extra_body,
        mock_llm=mock_llm,
        config_path=config_path,
        use_saved_config=use_saved_config,
    )
    server = ThreadingHTTPServer((host, port), make_handler(state))
    return server, state


def run_server(
    host: str = "127.0.0.1",
    port: int = 8317,
    base_url: str = "http://127.0.0.1:1234/v1",
    model: str = "qwen3-4b-instruct-2507",
    api_key: str | None = None,
    extra_body: dict[str, Any] | None = None,
    open_browser: bool = True,
) -> None:
    server, state = create_server(
        host=host,
        port=port,
        base_url=base_url,
        model=model,
        api_key=api_key,
        extra_body=extra_body,
    )
    url = f"http://{host}:{port}"
    print(f"AquaDiff-Bench v{__version__} Web Workbench running at {url}")
    print("  - Deterministic Query & Batch Modes: ready immediately (zero LLM required)")
    print(f"  - SLM Endpoint (optional): {state.llm.model} @ {state.llm.base_url}")
    print("  - Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped AquaDiff-Bench Web Workbench.")
    finally:
        server.server_close()
        state.tools.close()


if __name__ == "__main__":
    run_server(
        base_url=os.environ.get("AQUADIFF_BASE_URL", "http://127.0.0.1:1234/v1"),
        model=os.environ.get("AQUADIFF_MODEL", "qwen3-4b-instruct-2507"),
    )
