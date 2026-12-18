"""Repaired-R2 deterministic routing engine and constrained-SLM interface.

Implements the auditable dual-tier architecture of AquaDiff-Bench:
  1. Host validation and safe SI unit conversion (rejecting density-dependent units).
  2. Deterministic routing over frozen artifacts:
       (a) Experimental DuckDB exact-condition lookup (with metastable disclosure);
       (b) CRC equilibrium saturation check (tau = 1%) with clamping + re-lookup;
       (c) Rectangular applicability-domain gate -> frozen specialized ML prediction
           or structured out-of-domain refusal.
  3. Repaired-R2 faithfulness verification sharing a single source-of-truth metadata
     constructor (`build_source_metadata`) and optional `host_direct_payload` bypass.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib import error as _urlerr
from urllib import parse as _urlparse
from urllib import request as _urlreq

import duckdb

from .paths import get_db_path, get_registry_dir, get_solubility_path

TAU = 0.01
SYSTEMS: dict[str, float] = {
    "NaCl-H2O": 58.44,
    "KCl-H2O": 74.55,
    "LiCl-H2O": 42.39,
    "CaCl2-H2O": 110.98,
}
SYSTEM_ORDER = ["NaCl-H2O", "KCl-H2O", "LiCl-H2O", "CaCl2-H2O"]
MODEL_SOURCE_STEM = "frozen specialized numerical model (registry {fp})"

SYSTEM_ALIASES: dict[str, str] = {
    "nacl": "NaCl-H2O",
    "nacl-h2o": "NaCl-H2O",
    "nacl_h2o": "NaCl-H2O",
    "nacl–h2o": "NaCl-H2O",
    "sodium chloride": "NaCl-H2O",
    "kcl": "KCl-H2O",
    "kcl-h2o": "KCl-H2O",
    "kcl_h2o": "KCl-H2O",
    "kcl–h2o": "KCl-H2O",
    "potassium chloride": "KCl-H2O",
    "licl": "LiCl-H2O",
    "licl-h2o": "LiCl-H2O",
    "licl_h2o": "LiCl-H2O",
    "licl–h2o": "LiCl-H2O",
    "lithium chloride": "LiCl-H2O",
    "cacl2": "CaCl2-H2O",
    "cacl2-h2o": "CaCl2-H2O",
    "cacl2_h2o": "CaCl2-H2O",
    "cacl2–h2o": "CaCl2-H2O",
    "calcium chloride": "CaCl2-H2O",
}


def normalize_system_name(raw: str | None) -> str | None:
    """Normalize common electrolyte shorthands (e.g., 'NaCl') to canonical IDs."""
    if not raw:
        return None
    s = str(raw).strip()
    if s in SYSTEMS:
        return s
    return SYSTEM_ALIASES.get(s.lower())


class Tools:
    """Read-only interface to frozen DuckDB records, solubility table, and ML models."""

    def __init__(
        self,
        db_path: str | Path | None = None,
        sat_path: str | Path | None = None,
        registry_dir: str | Path | None = None,
    ) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.sat_path = Path(sat_path) if sat_path else get_solubility_path()
        self.registry_dir = Path(registry_dir) if registry_dir else get_registry_dir()

        self._con = duckdb.connect(str(self.db_path), read_only=True)
        with open(self.sat_path, encoding="utf-8") as fh:
            sat = json.load(fh)
        self.sat_records: list[dict[str, Any]] = sat["records"]
        self.sat_content_sha: str = sat.get("records_content_sha256", "")

        with open(self.registry_dir / "registry.json", encoding="utf-8") as fh:
            reg = json.load(fh)
        self.registry: dict[str, Any] = reg
        self.registry_systems: dict[str, dict[str, Any]] = {
            s["system"]: s for s in reg["systems"]
        }
        self.domains: dict[str, dict[str, Any]] = {
            s["system"]: s["applicability_domain"] for s in reg["systems"]
        }
        self.registry_fp: str = reg["protocol_fingerprint"]
        self._models: dict[str, Any] = {}

    def close(self) -> None:
        if getattr(self, "_con", None) is not None:
            self._con.close()

    def query_experimental_records(self, system: str, T: float, c: float) -> dict[str, Any]:
        rows = self._con.execute(
            "SELECT diffusion_1e9_m2_s, lineage_id, original_reference FROM experimental_records "
            "WHERE system=? AND temperature_K=? AND concentration_mol_L=?",
            [system, float(T), float(c)],
        ).fetchall()
        if not rows:
            return {"hit": False}
        vals = sorted(r[0] for r in rows)
        n = len(vals)
        median = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
        return {
            "hit": True,
            "median_diffusion_1e9_m2_s": median,
            "n_records": n,
            "value_min_1e9_m2_s": vals[0],
            "value_max_1e9_m2_s": vals[-1],
            "lineage_ids": sorted({r[1] for r in rows}),
            "references": sorted({r[2] for r in rows}),
        }

    def check_saturation(self, system: str, T: float, c: float) -> dict[str, Any]:
        pts = sorted(
            (r["temperature_K"], r["c_sat_mol_L"])
            for r in self.sat_records
            if r["system_id"] == system
        )
        if not pts or T < pts[0][0] or T > pts[-1][0]:
            return {"checked": False, "exceeded": False}
        cs = None
        for (t1, c1), (t2, c2) in zip(pts, pts[1:]):
            if t1 <= T <= t2:
                cs = c1 + (c2 - c1) * (T - t1) / (t2 - t1)
                break
        if cs is None and T == pts[0][0]:
            cs = pts[0][1]
        return {
            "checked": True,
            "exceeded": c > cs * (1 + TAU),
            "c_sat_mol_L": cs,
            "ratio_to_saturation": c / cs if cs else None,
        }

    def _verify_model_sha256(self, system: str, model_path: Path) -> str:
        """Verify frozen regressor artifact SHA-256 against registry.json before loading."""
        expected = (
            self.registry_systems.get(system, {})
            .get("artifact", {})
            .get("sha256", "")
            .strip()
            .lower()
        )
        if not expected:
            raise RuntimeError(f"Missing expected SHA-256 in registry.json for system '{system}'.")
        actual = hashlib.sha256(model_path.read_bytes()).hexdigest().lower()
        if actual != expected:
            raise RuntimeError(
                f"SHA-256 mismatch for {model_path.name}: expected {expected[:12]}..., got {actual[:12]}..."
            )
        return actual

    def predict_specialized_model(self, system: str, T: float, c: float) -> dict[str, Any]:
        ad = self.domains[system]
        out_fields: list[str] = []
        if not (ad["temperature_K"]["min"] <= T <= ad["temperature_K"]["max"]):
            out_fields.append("temperature_K")
        if not (ad["concentration_mol_L"]["min"] <= c <= ad["concentration_mol_L"]["max"]):
            out_fields.append("concentration_mol_L")
        if out_fields:
            return {"accepted": False, "out_of_domain_fields": out_fields, "domain": ad}
        if system not in self._models:
            import warnings
            import joblib

            model_path = self.registry_dir / f"{system}.joblib"
            self._verify_model_sha256(system, model_path)
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Trying to unpickle estimator.*")
                self._models[system] = joblib.load(model_path)
        pred = float(self._models[system].predict([[float(T), float(c)]])[0])
        if not math.isfinite(pred):
            return {
                "accepted": False,
                "out_of_domain_fields": [],
                "domain": ad,
                "refusal_reason": "model_output_not_finite",
            }
        return {
            "accepted": True,
            "prediction_1e9_m2_s": pred,
            "registry_fingerprint": self.registry_fp,
        }


def _normalize_base_url(base_url: str | None) -> str:
    """Normalize OpenAI-compatible and Anthropic base URLs across local and cloud providers."""
    u = (base_url or "http://127.0.0.1:1234/v1").strip().rstrip("/")
    for suffix in ("/chat/completions", "/messages", "/models"):
        if u.lower().endswith(suffix):
            u = u[: -len(suffix)].rstrip("/")
    parsed = _urlparse.urlsplit(u)
    if parsed.scheme and parsed.netloc and parsed.path in ("", "/"):
        u = u + "/v1"
    return u


def _strip_think_tags(text: str) -> str:
    """Remove <think>...</think> reasoning blocks emitted by local/cloud thinking models."""
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    # Handle truncated unclosed <think> if model hit token cap before closing tag
    if "<think>" in cleaned.lower():
        cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.S | re.I)
    return cleaned.strip()


class LLMClient:
    """Minimal HTTP client supporting OpenAI-compatible APIs and Anthropic Messages API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:1234/v1",
        model: str | None = None,
        mock: bool = False,
        api_key: str | None = None,
        extra_body: dict[str, Any] | None = None,
        api_type: str | None = None,
    ) -> None:
        self.base_url = _normalize_base_url(base_url)
        self.model = model
        self.mock = mock
        self.api_key = api_key or os.environ.get("AQUADIFF_API_KEY") or None
        if extra_body is None:
            raw = os.environ.get("AQUADIFF_LLM_EXTRA")
            extra_body = json.loads(raw) if raw else None
        self.extra_body = dict(extra_body) if extra_body else None
        kind = (api_type or "auto").strip().lower()
        if kind == "anthropic" or (kind == "auto" and "anthropic.com" in self.base_url.lower()):
            self.api_type = "anthropic"
        else:
            self.api_type = "openai"

    @property
    def _is_anthropic(self) -> bool:
        return self.api_type == "anthropic"

    def _headers(self, json_body: bool = True) -> dict[str, str]:
        headers = {"User-Agent": "AquaDiff-Bench/1.1"}
        if json_body:
            headers["Content-Type"] = "application/json"
        if self._is_anthropic:
            headers["anthropic-version"] = "2023-06-01"
            if self.api_key:
                headers["x-api-key"] = self.api_key
        elif self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        return headers

    def _post_anthropic_messages(
        self,
        system: str,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
        temperature: float | None = 0.0,
        retries: int = 3,
        backoff_base: int = 2,
        backoff_max: int = 10,
        timeout: int = 90,
    ) -> str:
        """POST <base_url>/messages for native Anthropic Claude API."""
        req_body: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }
        if temperature is not None:
            req_body["temperature"] = temperature
        if self.extra_body:
            req_body.update(self.extra_body)
        headers = self._headers(json_body=True)
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            payload = json.dumps(req_body).encode("utf-8")
            req = _urlreq.Request(
                self.base_url + "/messages",
                data=payload,
                headers=headers,
                method="POST",
            )
            try:
                with _urlreq.urlopen(req, timeout=timeout) as resp:
                    out = json.loads(resp.read().decode("utf-8"))
                blocks = out.get("content") or []
                texts = [
                    str(b.get("text", ""))
                    for b in blocks
                    if isinstance(b, dict) and b.get("type") == "text"
                ]
                return "\n".join(t for t in texts if t).strip()
            except _urlerr.HTTPError as exc:
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace").strip()
                except Exception:
                    pass
                detail = f"HTTP {exc.code}: {err_body[:300] or exc.reason}"
                low = err_body.lower()
                if exc.code == 400 and "temperature" in low and "temperature" in req_body:
                    req_body.pop("temperature", None)
                    last_err = RuntimeError(detail)
                    continue
                last_err = RuntimeError(detail)
                if exc.code in (400, 401, 403, 404):
                    raise last_err from exc
                if attempt < retries:
                    time.sleep(min(backoff_base * attempt, backoff_max))
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if attempt < retries:
                    time.sleep(min(backoff_base * attempt, backoff_max))
        raise RuntimeError(f"Anthropic call failed after {retries} attempts: {last_err}") from last_err

    def _post_chat_completions(
        self,
        body: dict[str, Any],
        retries: int = 3,
        backoff_base: int = 2,
        backoff_max: int = 10,
        timeout: int = 90,
    ) -> str:
        """POST /chat/completions with automatic HTTP-400 parameter fallback and clear errors."""
        req_body = dict(body)
        headers = self._headers(json_body=True)
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            payload = json.dumps(req_body).encode("utf-8")
            req = _urlreq.Request(
                self.base_url + "/chat/completions",
                data=payload,
                headers=headers,
                method="POST",
            )
            try:
                with _urlreq.urlopen(req, timeout=timeout) as resp:
                    out = json.loads(resp.read().decode("utf-8"))
                choice = out["choices"][0]
                msg = choice["message"]
                content = msg.get("content")
                if content is None:
                    content = ""
                content_str = str(content)
                # Thinking models (e.g. Qwen3.5/3.8, DeepSeek-R1, o-series) can exhaust
                # max_tokens inside reasoning_content and emit empty content with finish_reason="length".
                if not content_str.strip() and choice.get("finish_reason") == "length":
                    tok_key = "max_completion_tokens" if "max_completion_tokens" in req_body else "max_tokens"
                    cur_tok = int(req_body.get(tok_key, 2048) or 2048)
                    if cur_tok < 4096 and attempt < retries:
                        req_body[tok_key] = max(4096, cur_tok * 2)
                        last_err = RuntimeError(
                            f"Model exhausted {cur_tok} tokens in reasoning_content before outputting answer"
                        )
                        continue
                    raise RuntimeError(
                        f"Model returned empty content (finish_reason=length at {cur_tok} tokens; "
                        "reasoning/thinking tokens consumed the budget)."
                    )
                return content_str
            except _urlerr.HTTPError as exc:
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace").strip()
                except Exception:
                    pass
                detail = f"HTTP {exc.code}: {err_body[:300] or exc.reason}"
                low = err_body.lower()
                # Automatic compatibility fallback for providers rejecting temperature=0 (e.g. Kimi/o1)
                # or max_tokens (e.g. OpenAI reasoning models requiring max_completion_tokens)
                adapted = False
                if exc.code == 400 and "temperature" in low and "temperature" in req_body:
                    req_body.pop("temperature", None)
                    adapted = True
                if exc.code == 400 and "max_completion_tokens" in low and "max_tokens" in req_body:
                    req_body["max_completion_tokens"] = req_body.pop("max_tokens")
                    adapted = True
                last_err = RuntimeError(detail)
                if adapted:
                    continue
                if exc.code in (400, 401, 403, 404):
                    raise last_err from exc
                if attempt < retries:
                    time.sleep(min(backoff_base * attempt, backoff_max))
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if attempt < retries:
                    time.sleep(min(backoff_base * attempt, backoff_max))
        raise RuntimeError(f"LLM call failed after {retries} attempts: {last_err}") from last_err

    def chat_json(
        self,
        system: str,
        user: str,
        max_tokens: int = 2048,
        temperature: float = 0.0,
        retries: int = 3,
        backoff_base: int = 2,
        backoff_max: int = 10,
    ) -> tuple[dict[str, Any] | None, str, float]:
        t0 = time.time()
        if self.mock:
            obj, raw = self._mock_response(system, user)
            return obj, raw, time.time() - t0
        if self._is_anthropic:
            raw = self._post_anthropic_messages(
                system=system,
                messages=[{"role": "user", "content": user}],
                max_tokens=max_tokens,
                temperature=temperature,
                retries=retries,
                backoff_base=backoff_base,
                backoff_max=backoff_max,
            )
            return _extract_json(raw), raw, time.time() - t0
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if self.extra_body:
            body.update(self.extra_body)
        raw = self._post_chat_completions(
            body, retries=retries, backoff_base=backoff_base, backoff_max=backoff_max
        )
        return _extract_json(raw), raw, time.time() - t0

    def chat_text(
        self,
        system: str,
        user: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        retries: int = 2,
        history: list[dict[str, str]] | None = None,
    ) -> tuple[str, float]:
        """Plain-text chat completion for bounded non-numeric conceptual discussion."""
        t0 = time.time()
        if self.mock:
            return (
                "Conceptual discussion mode (mock): AquaDiff-Bench routes all numerical diffusion "
                "queries through its frozen DuckDB archive, CRC saturation check, and applicability-domain "
                "ML backend without free-text estimation.",
                time.time() - t0,
            )
        msgs: list[dict[str, str]] = [{"role": "system", "content": system}]
        if history:
            for item in history[-6:]:
                role = item.get("role")
                content = str(item.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    msgs.append({"role": role, "content": content[:1500]})
        msgs.append({"role": "user", "content": user})
        if self._is_anthropic:
            convo = [m for m in msgs if m["role"] in ("user", "assistant")]
            raw = self._post_anthropic_messages(
                system=system,
                messages=convo,
                max_tokens=max_tokens,
                temperature=temperature,
                retries=retries,
            )
            return _strip_think_tags(raw), time.time() - t0
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": msgs,
        }
        if self.extra_body:
            body.update(self.extra_body)
        raw = self._post_chat_completions(body, retries=retries)
        return _strip_think_tags(raw), time.time() - t0

    def probe(self, timeout: float = 5.0) -> dict[str, Any]:
        """Lightweight connectivity probe against `<base_url>/models`."""
        if self.mock:
            return {"reachable": True, "mode": "mock", "models": [self.model or "mock-slm"]}
        req = _urlreq.Request(self.base_url + "/models", headers=self._headers(json_body=False), method="GET")
        try:
            with _urlreq.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw_list = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            models = [str(m.get("id")) for m in raw_list if isinstance(m, dict) and m.get("id")]
            # Put chat models before embedding/audio/image utility models
            _non_chat = ("embed", "whisper", "tts-", "dall-e", "rerank", "bge-", "moderation")
            models.sort(key=lambda mid: (any(k in mid.lower() for k in _non_chat),))
            return {"reachable": True, "models": models[:60]}
        except _urlerr.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace").strip()[:200]
            except Exception:
                pass
            return {"reachable": False, "error": f"HTTP {exc.code}: {err_body or exc.reason}", "models": []}
        except Exception as exc:  # noqa: BLE001
            return {"reachable": False, "error": str(exc), "models": []}

    def _mock_response(self, system: str, user: str) -> tuple[dict[str, Any], str]:
        if "parameter extraction module" in system:
            stub = json.loads(user.split("STUB-INTENT:", 1)[1].split("\n", 1)[0])
            return stub, json.dumps(stub, ensure_ascii=False)
        stub = json.loads(user.split("STUB-FINAL:", 1)[1].split("\n", 1)[0])
        return stub, json.dumps(stub, ensure_ascii=False)


def _extract_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = _strip_think_tags(text)
    cleaned = re.sub(r"```(?:json)?\s*", "", cleaned, flags=re.I).replace("```", "").strip()
    # Try direct parse first
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    # Scan balanced {...} candidates from last to first (robust against prose before JSON)
    candidates: list[str] = []
    depth = 0
    start = -1
    in_str = False
    esc = False
    for idx, ch in enumerate(cleaned):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = idx
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    candidates.append(cleaned[start : idx + 1])
                    start = -1
    for cand in reversed(candidates):
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


def route_condition(tools: Tools, system: str, T: float, c: float) -> dict[str, Any]:
    """Execute the deterministic 3-stage AquaDiff-Bench routing policy."""
    trace: list[str] = []
    db = tools.query_experimental_records(system, T, c)
    if db["hit"]:
        sat = tools.check_saturation(system, T, c)
        advisory = bool(sat.get("checked") and sat.get("exceeded"))
        trace.append("db_hit")
        return {
            "route": "db_hit",
            "db": db,
            "supersaturation_advisory": advisory,
            "saturation": sat,
            "trace": trace,
        }
    trace.append("db_miss")
    sat = tools.check_saturation(system, T, c)
    clamped = None
    c_eff = c
    if sat.get("checked") and sat.get("exceeded"):
        clamped = sat["c_sat_mol_L"]
        c_eff = clamped
        trace.append(f"saturation_clamp({c}->{clamped:.6g})")
        db2 = tools.query_experimental_records(system, T, c_eff)
        if db2["hit"]:
            trace.append("db_hit_after_clamp")
            return {
                "route": "db_hit_after_clamp",
                "db": db2,
                "saturation": sat,
                "saturation_clamp": {"input_c": c, "c_sat_mol_L": clamped},
                "trace": trace,
            }
        trace.append("db_miss_after_clamp")
    ml = tools.predict_specialized_model(system, T, c_eff)
    if ml["accepted"]:
        trace.append("ml")
        result: dict[str, Any] = {"route": "ml", "ml": ml, "saturation": sat, "trace": trace}
    else:
        trace.append("refuse_out_of_domain")
        result = {"route": "refuse_out_of_domain", "ml": ml, "saturation": sat, "trace": trace}
    if clamped is not None:
        result["saturation_clamp"] = {"input_c": c, "c_sat_mol_L": clamped}
    return result


def host_validate(
    intent: Any,
) -> tuple[bool, dict[str, Any] | None, dict[str, Any] | None]:
    """Validate structured intent and perform exact SI unit conversions."""
    if not isinstance(intent, dict):
        return False, None, {"route": "clarify", "reason": "Intent JSON parsing failed."}
    status = intent.get("status")
    if status == "unsupported":
        return False, None, {
            "route": "refuse_unsupported",
            "reason": f"Unsupported aqueous electrolyte system: {intent.get('issues')}",
        }
    if status in ("ambiguous", "missing_fields"):
        return False, None, {
            "route": "clarify",
            "reason": f"Incomplete or ambiguous query parameters: {intent.get('issues')}",
        }
    if status != "ok":
        return False, None, {
            "route": "clarify",
            "reason": f"Unable to parse query status: {intent.get('issues')}",
        }
    system = normalize_system_name(intent.get("system"))
    if system not in SYSTEMS:
        return False, None, {
            "route": "refuse_unsupported",
            "reason": f"Unsupported system '{intent.get('system')}'. Supported: {', '.join(SYSTEM_ORDER)}.",
        }
    tu = (intent.get("temperature_unit") or "unknown").strip().lower()
    cu = (intent.get("concentration_unit") or "unknown").strip().lower()
    T, c = intent.get("temperature"), intent.get("concentration")
    if not isinstance(T, (int, float)) or not isinstance(c, (int, float)) or isinstance(T, bool) or isinstance(c, bool):
        return False, None, {
            "route": "clarify",
            "reason": "Missing or non-numeric temperature/concentration value.",
        }
    if not math.isfinite(float(T)) or not math.isfinite(float(c)):
        return False, None, {
            "route": "clarify",
            "reason": "Temperature and concentration must be finite real numbers.",
        }

    if tu in ("k", "kelvin"):
        T_K = float(T)
    elif tu in ("c", "celsius", "°c", "degc"):
        T_K = float(T) + 273.15
    elif tu in ("f", "fahrenheit", "°f", "degf"):
        T_K = (float(T) - 32.0) * 5.0 / 9.0 + 273.15
    else:
        return False, None, {
            "route": "clarify",
            "reason": f"Missing or unconvertible temperature unit: '{tu}'.",
        }

    if cu in ("mol/l", "m", "mol l-1", "mol/dm3"):
        c_M = float(c)
    elif cu in ("g/l", "g l-1"):
        c_M = float(c) / SYSTEMS[system]
    elif cu in ("mmol/l", "mm"):
        c_M = float(c) / 1000.0
    elif cu in ("mol/kg", "molality", "m_kg", "wt_percent", "wt%") or "wt" in cu or "%" in cu:
        return False, None, {
            "route": "refuse_unit_unconvertible",
            "reason": (
                f"Concentration unit '{cu}' requires temperature- and composition-dependent "
                "solution density for exact conversion to mol/L and is refused to avoid silent error."
            ),
        }
    else:
        return False, None, {
            "route": "clarify",
            "reason": f"Missing or unknown concentration unit: '{cu}'.",
        }

    return True, {"system": system, "temperature_K": T_K, "concentration_mol_L": c_M}, None


def canonical_ml_value(v: float) -> float:
    """Canonical 6-significant-figure formatting shared across tool block and grading."""
    return float(f"{float(v):.6g}")


def build_source_metadata(
    route_result: dict[str, Any], condition: dict[str, Any] | None = None
) -> tuple[str, str, float | None]:
    """Single source-of-truth constructor for (source_type, source_reference, value)."""
    r = route_result
    route = r.get("route")
    if route and route.startswith("db_hit"):
        db = r["db"]
        refs = db["references"]
        src = "; ".join(refs[:3]) + ("; ..." if len(refs) > 3 else "")
        return "experimental_record", src, db["median_diffusion_1e9_m2_s"]
    if route == "ml":
        fp = r["ml"].get("registry_fingerprint")
        if not fp:
            raise KeyError("route_result.ml.registry_fingerprint missing")
        ref = MODEL_SOURCE_STEM.format(fp=fp[:8])
        return "specialized_model", ref, canonical_ml_value(r["ml"]["prediction_1e9_m2_s"])
    return "none", "", None


def build_tool_block(
    question: str,
    decision_or_route: dict[str, Any],
    condition: dict[str, Any] | None = None,
) -> str:
    if condition is None:
        return (
            f"QUESTION: {question}\nTOOL RESULT: NO NUMERIC ANSWER. "
            f"Decision: {decision_or_route.get('route')}. Reason: {decision_or_route.get('reason')}. "
            "Ask the user to clarify or state refusal accordingly."
        )
    r = decision_or_route
    lines = [f"QUESTION: {question}", "TOOL RESULT:"]
    if r.get("saturation_clamp"):
        sc = r["saturation_clamp"]
        lines.append(
            f"NOTE: input concentration {sc['input_c']} mol/L exceeds the saturation "
            f"concentration {sc['c_sat_mol_L']:.6g} mol/L at this temperature; the value below "
            "is given AT SATURATION."
        )
    if r["route"].startswith("db_hit"):
        db = r["db"]
        src = "; ".join(db["references"][:3]) + ("; ..." if len(db["references"]) > 3 else "")
        lines.append(
            f"value: D = {db['median_diffusion_1e9_m2_s']} * 10^-9 m^2/s "
            f"(x = {db['median_diffusion_1e9_m2_s']})"
        )
        lines.append(
            f"source_type: experimental_record ({db['n_records']} records, "
            f"lineages: {', '.join(db['lineage_ids'][:3])})"
        )
        lines.append(f"source_reference: {src}")
        if r.get("supersaturation_advisory"):
            lines.append(
                "NOTE: this concentration exceeds the equilibrium saturation concentration; "
                "the returned value is a measured record (possibly a metastable "
                "supersaturated solution)."
            )
    elif r["route"] == "ml":
        _st, ref, cv = build_source_metadata(r, condition)
        lines.append(f"value: D = {cv} * 10^-9 m^2/s (x = {cv})")
        lines.append(
            f"source_type: specialized_model (frozen registry {r['ml']['registry_fingerprint'][:8]}, "
            f"{condition['system']})"
        )
        lines.append(f"source_reference: {ref}")
    else:
        ml = r["ml"]
        ad = ml.get("domain", {})
        rng_t = ad.get("temperature_K", {})
        rng_c = ad.get("concentration_mol_L", {})
        lines.append(
            "NO VALUE: out of applicability domain "
            f"(fields: {', '.join(ml.get('out_of_domain_fields', []))}; "
            f"valid T [{rng_t.get('min')}, {rng_t.get('max')}] K, "
            f"c [{rng_c.get('min')}, {rng_c.get('max')}] mol/L)."
        )
        if r.get("saturation_clamp"):
            lines.append(
                "The input was supersaturated; even at the saturation concentration the "
                "condition remains outside the model domain."
            )
        lines.append("answer_type must be refusal with this reason in notes.")
    return "\n".join(lines)


def check_faithfulness(route_result: dict[str, Any], final_json: Any) -> dict[str, Any]:
    """Repaired-R2 strict faithfulness check including exact `source_reference` match."""
    if not isinstance(final_json, dict):
        return {
            "faithful": False,
            "violations": ["final_parse_failed"],
            "checks": {},
            "host_authored": False,
        }
    v: list[str] = []
    checks: dict[str, bool] = {}
    at = final_json.get("answer_type")
    expected_at = {
        "db_hit": "value",
        "db_hit_after_clamp": "value",
        "ml": "value",
    }.get(
        route_result["route"],
        "refusal" if route_result["route"] == "refuse_out_of_domain" else "clarify",
    )
    checks["answer_type"] = at == expected_at
    if not checks["answer_type"]:
        v.append(f"answer_type={at} expected={expected_at}")
    if expected_at == "value":
        exp_st, exp_ref, exp_val = build_source_metadata(route_result)
        got = final_json.get("diffusion_1e9_m2_s")
        ok_val = (
            isinstance(got, (int, float))
            and not isinstance(got, bool)
            and abs(float(got) - float(exp_val)) <= 1e-9 * max(1.0, abs(float(exp_val)))
        )
        checks["value"] = ok_val
        if not ok_val:
            v.append(f"value={got!r} expected={exp_val!r}")
        st = final_json.get("source_type")
        checks["source_type"] = st == exp_st
        if not checks["source_type"]:
            v.append(f"source_type={st} expected={exp_st}")
        ref = final_json.get("source_reference")
        checks["source_reference"] = ref == exp_ref
        if not checks["source_reference"]:
            v.append(f"source_reference={ref!r} expected={exp_ref!r}")
        if route_result.get("saturation_clamp") or route_result.get("supersaturation_advisory"):
            notes = str(final_json.get("notes", ""))
            checks["disclosure"] = "saturat" in notes.lower()
            if not checks["disclosure"]:
                v.append("missing saturation disclosure in notes")
    return {"faithful": not v, "violations": v, "checks": checks, "host_authored": False}


def host_direct_final(
    route_result: dict[str, Any], condition: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Repaired-R2 host-direct payload authoring (eliminates Stage-2 transcription drift)."""
    route = route_result["route"]
    if route.startswith("db_hit") or route == "ml":
        st, ref, val = build_source_metadata(route_result, condition)
        notes = ""
        if route_result.get("saturation_clamp"):
            sc = route_result["saturation_clamp"]
            notes = (
                f"Input concentration ({sc['input_c']} mol/L) exceeds equilibrium saturation "
                f"c_sat = {sc['c_sat_mol_L']:.4f} mol/L at this temperature; value reported at saturation."
            )
        elif route_result.get("supersaturation_advisory"):
            sat = route_result.get("saturation", {})
            cs = sat.get("c_sat_mol_L")
            cs_txt = f" (c_sat = {cs:.4f} mol/L)" if cs is not None else ""
            notes = (
                f"Concentration exceeds equilibrium saturation{cs_txt}; returned value is a curated "
                "experimental measurement (possible metastable supersaturated state) and was not clamped."
            )
        final = {
            "answer_type": "value",
            "diffusion_1e9_m2_s": val,
            "source_type": st,
            "source_reference": ref,
            "notes": notes,
        }
        return final, {
            "faithful": True,
            "violations": [],
            "checks": {
                "answer_type": True,
                "value": True,
                "source_type": True,
                "source_reference": True,
                "host_direct": True,
            },
            "host_authored": True,
        }
    ml = route_result.get("ml", {})
    ad = ml.get("domain", {})
    reason = (
        "Out of applicability domain (fields: %s; valid T [%s, %s] K, c [%s, %s] mol/L)."
        % (
            ", ".join(ml.get("out_of_domain_fields", [])),
            ad.get("temperature_K", {}).get("min"),
            ad.get("temperature_K", {}).get("max"),
            ad.get("concentration_mol_L", {}).get("min"),
            ad.get("concentration_mol_L", {}).get("max"),
        )
    )
    final = {"answer_type": "refusal", "source_type": "none", "source_reference": "", "notes": reason}
    return final, {
        "faithful": True,
        "violations": [],
        "checks": {"answer_type": True, "host_direct": True},
        "host_authored": True,
    }


def evaluate_structured(
    tools: Tools,
    system: str,
    temperature: float,
    concentration: float,
    temperature_unit: str = "K",
    concentration_unit: str = "mol/L",
) -> dict[str, Any]:
    """Zero-LLM deterministic evaluation for structured (system, T, c) queries."""
    t0 = time.perf_counter()
    intent = {
        "status": "ok",
        "system": system,
        "temperature": temperature,
        "temperature_unit": temperature_unit,
        "concentration": concentration,
        "concentration_unit": concentration_unit,
        "issues": [],
    }
    ok, condition, decision = host_validate(intent)
    if not ok or condition is None:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "input": intent,
            "condition": None,
            "route_result": decision,
            "final": {
                "answer_type": "clarify" if decision and decision.get("route") == "clarify" else "refusal",
                "source_type": "none",
                "source_reference": "",
                "notes": decision.get("reason", "") if decision else "",
            },
            "faithfulness": {"faithful": True, "violations": [], "checks": {"host_direct": True}, "host_authored": True},
            "meta": {"kind": "refuse_validation"},
            "latency_ms": latency_ms,
        }

    sysid = condition["system"]
    T_K = condition["temperature_K"]
    c_M = condition["concentration_mol_L"]
    r = route_condition(tools, sysid, T_K, c_M)
    final, faith = host_direct_final(r, condition)
    reg_sys = tools.registry_systems.get(sysid, {})
    ad = tools.domains.get(sysid, {})
    meta: dict[str, Any] = {
        "system": sysid,
        "temperature_K": round(T_K, 4),
        "concentration_mol_L": round(c_M, 6),
        "effective_concentration_mol_L": round(
            r["saturation_clamp"]["c_sat_mol_L"] if r.get("saturation_clamp") else c_M, 6
        ),
        "registry_fp": tools.registry_fp[:8],
        "model_display": reg_sys.get("registered_model_display"),
        "cv_mdape_percent": round(float(reg_sys.get("primary_metric_value_cv", 0.0)), 2),
        "cv_acc10_percent": round(float(reg_sys.get("cv_accuracy_10pct", 0.0)) * 100.0, 1),
        "domain_T": [ad.get("temperature_K", {}).get("min"), ad.get("temperature_K", {}).get("max")],
        "domain_c": [ad.get("concentration_mol_L", {}).get("min"), ad.get("concentration_mol_L", {}).get("max")],
    }
    if r["route"].startswith("db_hit"):
        db = r["db"]
        meta.update(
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
        meta.update({"kind": "ml"})
    else:
        meta.update(
            {
                "kind": "refuse",
                "out_fields": r.get("ml", {}).get("out_of_domain_fields", []),
            }
        )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": True,
        "input": intent,
        "condition": condition,
        "route_result": r,
        "final": final,
        "faithfulness": faith,
        "meta": meta,
        "latency_ms": latency_ms,
    }


def evaluate_batch(tools: Tools, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Run deterministic routing over a list of condition dicts with summary counts."""
    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    counts = {
        "total": len(rows),
        "db_hit": 0,
        "ml": 0,
        "saturation_clamp": 0,
        "refusal": 0,
        "clarify": 0,
    }
    for idx, row in enumerate(rows, start=1):
        cid = row.get("id") or row.get("Condition_ID") or f"Q{idx:03d}"
        sys_raw = row.get("system") or row.get("Salt") or ""
        t_val = row.get("temperature")
        if t_val is None:
            t_val = row.get("T_K") if row.get("T_K") is not None else row.get("T_C")
        t_unit = row.get("temperature_unit") or ("C" if (row.get("T_K") is None and row.get("T_C") is not None) else "K")
        c_val = row.get("concentration")
        if c_val is None:
            c_val = row.get("c_mol_L") if row.get("c_mol_L") is not None else row.get("Cd_mol_L")
        c_unit = row.get("concentration_unit") or "mol/L"

        try:
            t_num = float(t_val) if t_val is not None and str(t_val).strip() != "" else None
        except ValueError:
            t_num = None
        try:
            c_num = float(c_val) if c_val is not None and str(c_val).strip() != "" else None
        except ValueError:
            c_num = None

        res = evaluate_structured(
            tools,
            system=str(sys_raw),
            temperature=t_num,  # type: ignore[arg-type]
            concentration=c_num,  # type: ignore[arg-type]
            temperature_unit=str(t_unit),
            concentration_unit=str(c_unit),
        )
        route = (res["route_result"] or {}).get("route", "unknown")
        if route.startswith("db_hit"):
            counts["db_hit"] += 1
        elif route == "ml":
            counts["ml"] += 1
        elif res["final"]["answer_type"] == "refusal":
            counts["refusal"] += 1
        else:
            counts["clarify"] += 1
        if res.get("route_result") and res["route_result"].get("saturation_clamp"):
            counts["saturation_clamp"] += 1

        results.append(
            {
                "id": cid,
                "system": (res["condition"] or {}).get("system") or str(sys_raw),
                "temperature_K": (res["condition"] or {}).get("temperature_K"),
                "concentration_mol_L": (res["condition"] or {}).get("concentration_mol_L"),
                "route": route,
                "answer_type": res["final"]["answer_type"],
                "diffusion_1e9_m2_s": res["final"].get("diffusion_1e9_m2_s"),
                "source_type": res["final"].get("source_type"),
                "source_reference": res["final"].get("source_reference", ""),
                "saturation_clamped": bool((res.get("route_result") or {}).get("saturation_clamp")),
                "supersaturation_advisory": bool((res.get("route_result") or {}).get("supersaturation_advisory")),
                "notes": res["final"].get("notes", ""),
                "trace": (res.get("route_result") or {}).get("trace", []),
            }
        )
    return {
        "summary": {**counts, "runtime_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
        "results": results,
    }


def compute_sweep(
    tools: Tools,
    system: str,
    axis: str = "c",
    fixed_value: float = 298.15,
    n_points: int = 80,
) -> dict[str, Any]:
    """Compute a 1D physical sweep (Isotherm D(c) or Temp Sweep D(T)) with DuckDB overlays."""
    sysid = normalize_system_name(system)
    if sysid not in SYSTEMS:
        return {"ok": False, "error": f"Unsupported system: {system}"}
    ad = tools.domains[sysid]
    t_min, t_max = float(ad["temperature_K"]["min"]), float(ad["temperature_K"]["max"])
    c_min, c_max = float(ad["concentration_mol_L"]["min"]), float(ad["concentration_mol_L"]["max"])
    n_pts = max(20, min(int(n_points), 200))
    reg_sys = tools.registry_systems.get(sysid, {})

    if axis == "c":
        T_fixed = float(fixed_value)
        if not (t_min <= T_fixed <= t_max):
            return {
                "ok": True,
                "in_domain": False,
                "axis": "c",
                "system": sysid,
                "fixed_value": T_fixed,
                "domain_T": [t_min, t_max],
                "domain_c": [c_min, c_max],
                "reason": f"Temperature {T_fixed:.2f} K is outside applicability domain [{t_min}, {t_max}] K.",
                "curve": [],
                "experimental": [],
            }
        sat = tools.check_saturation(sysid, T_fixed, 0.0)
        c_sat = float(sat["c_sat_mol_L"]) if sat.get("checked") else None
        step = (c_max - c_min) / (n_pts - 1)
        xs = [c_min + i * step for i in range(n_pts)]
        if c_sat is not None and c_min < c_sat < c_max:
            xs.append(c_sat)
            xs = sorted(set(round(v, 6) for v in xs))

        # Ensure model loaded once
        _ = tools.predict_specialized_model(sysid, T_fixed, c_min)
        model = tools._models[sysid]
        preds = model.predict([[T_fixed, float(xv)] for xv in xs])
        curve = [
            {
                "x": round(float(xv), 5),
                "D": canonical_ml_value(float(dv)),
                "supersaturated": bool(c_sat is not None and xv > c_sat * (1.0 + TAU)),
            }
            for xv, dv in zip(xs, preds)
            if math.isfinite(float(dv))
        ]
        tol_T = 0.5
        exp_rows = tools._con.execute(
            "SELECT concentration_mol_L, diffusion_1e9_m2_s, temperature_K, lineage_id, original_reference "
            "FROM experimental_records WHERE system=? AND ABS(temperature_K - ?) <= ? "
            "ORDER BY concentration_mol_L",
            [sysid, T_fixed, tol_T],
        ).fetchall()
        experimental = [
            {
                "x": round(float(r[0]), 5),
                "D": round(float(r[1]), 4),
                "T": round(float(r[2]), 2),
                "lineage": r[3].split(":")[-1],
                "ref": r[4],
            }
            for r in exp_rows
        ]
        return {
            "ok": True,
            "in_domain": True,
            "axis": "c",
            "system": sysid,
            "fixed_value": round(T_fixed, 2),
            "c_sat_mol_L": round(c_sat, 4) if c_sat is not None else None,
            "domain_T": [t_min, t_max],
            "domain_c": [c_min, c_max],
            "exp_tolerance": f"±{tol_T} K",
            "model": reg_sys.get("registered_model_display"),
            "registry_fp": tools.registry_fp[:8],
            "curve": curve,
            "experimental": experimental,
        }

    # axis == "T" (Temp Sweep at fixed concentration)
    c_fixed = float(fixed_value)
    if not (c_min <= c_fixed <= c_max):
        return {
            "ok": True,
            "in_domain": False,
            "axis": "T",
            "system": sysid,
            "fixed_value": c_fixed,
            "domain_T": [t_min, t_max],
            "domain_c": [c_min, c_max],
            "reason": f"Concentration {c_fixed:.4f} mol/L is outside applicability domain [{c_min}, {c_max}] mol/L.",
            "curve": [],
            "experimental": [],
        }
    step = (t_max - t_min) / (n_pts - 1)
    xs = [t_min + i * step for i in range(n_pts)]
    _ = tools.predict_specialized_model(sysid, t_min, c_fixed)
    model = tools._models[sysid]
    preds = model.predict([[float(tv), c_fixed] for tv in xs])
    curve = []
    for tv, dv in zip(xs, preds):
        if not math.isfinite(float(dv)):
            continue
        sat = tools.check_saturation(sysid, float(tv), c_fixed)
        curve.append(
            {
                "x": round(float(tv), 2),
                "D": canonical_ml_value(float(dv)),
                "supersaturated": bool(sat.get("checked") and sat.get("exceeded")),
            }
        )
    tol_c = max(0.02, 0.02 * c_fixed)
    exp_rows = tools._con.execute(
        "SELECT temperature_K, diffusion_1e9_m2_s, concentration_mol_L, lineage_id, original_reference "
        "FROM experimental_records WHERE system=? AND ABS(concentration_mol_L - ?) <= ? "
        "ORDER BY temperature_K",
        [sysid, c_fixed, tol_c],
    ).fetchall()
    experimental = [
        {
            "x": round(float(r[0]), 2),
            "D": round(float(r[1]), 4),
            "c": round(float(r[2]), 5),
            "lineage": r[3].split(":")[-1],
            "ref": r[4],
        }
        for r in exp_rows
    ]
    return {
        "ok": True,
        "in_domain": True,
        "axis": "T",
        "system": sysid,
        "fixed_value": round(c_fixed, 4),
        "c_sat_mol_L": None,
        "domain_T": [t_min, t_max],
        "domain_c": [c_min, c_max],
        "exp_tolerance": f"±{tol_c:.3g} M",
        "model": reg_sys.get("registered_model_display"),
        "registry_fp": tools.registry_fp[:8],
        "curve": curve,
        "experimental": experimental,
    }


def get_system_catalog(tools: Tools, include_points: bool = False) -> dict[str, Any]:
    """Assemble full dynamic metadata (and optional scatter points) from frozen artifacts."""
    systems: list[dict[str, Any]] = []
    for sysid in SYSTEM_ORDER:
        n_rec, n_lin, tmin, tmax, cmin, cmax = tools._con.execute(
            "SELECT count(*), count(distinct lineage_id), min(temperature_K), max(temperature_K), "
            "min(concentration_mol_L), max(concentration_mol_L) "
            "FROM experimental_records WHERE system = ?",
            [sysid],
        ).fetchone()
        lins = [
            {"short": r[0].split(":")[-1], "id": r[0], "n": r[1], "ref": r[2]}
            for r in tools._con.execute(
                "SELECT lineage_id, count(*), min(original_reference) "
                "FROM experimental_records WHERE system = ? GROUP BY lineage_id ORDER BY 2 DESC",
                [sysid],
            ).fetchall()
        ]
        reg_sys = tools.registry_systems.get(sysid, {})
        dom = tools.domains.get(sysid, {})
        dt, dc = dom.get("temperature_K", {}), dom.get("concentration_mol_L", {})
        sat = sorted(
            (round(float(r["temperature_K"]), 2), round(float(r["c_sat_mol_L"]), 4))
            for r in tools.sat_records
            if r["system_id"] == sysid
        )
        item: dict[str, Any] = {
            "system": sysid,
            "molar_mass_g_mol": SYSTEMS[sysid],
            "n_records": int(n_rec),
            "n_lineages": int(n_lin),
            "data_T": [round(float(tmin), 2), round(float(tmax), 2)],
            "data_c": [round(float(cmin), 5), round(float(cmax), 4)],
            "domain_T": [dt.get("min"), dt.get("max")],
            "domain_c": [dc.get("min"), dc.get("max")],
            "model": reg_sys.get("registered_model_display"),
            "cv_mdape_percent": round(float(reg_sys.get("primary_metric_value_cv", 0.0)), 2),
            "cv_acc10_percent": round(float(reg_sys.get("cv_accuracy_10pct", 0.0)) * 100.0, 1),
            "lineages": lins,
            "sat_points": sat,
        }
        if include_points:
            pts = tools._con.execute(
                "SELECT temperature_K, concentration_mol_L, diffusion_1e9_m2_s, lineage_id, original_reference "
                "FROM experimental_records WHERE system = ? ORDER BY temperature_K, concentration_mol_L",
                [sysid],
            ).fetchall()
            item["points"] = [
                {
                    "T": round(float(p[0]), 2),
                    "c": round(float(p[1]), 5),
                    "D": round(float(p[2]), 4),
                    "lineage": p[3].split(":")[-1],
                    "ref": p[4],
                }
                for p in pts
            ]
        systems.append(item)

    from . import __version__

    return {
        "version": __version__,
        "tau_percent": TAU * 100.0,
        "sat_range_K": [273.15, 373.15],
        "registry_fp": tools.registry_fp[:8],
        "registry_fp_full": tools.registry_fp,
        "total_records": sum(s["n_records"] for s in systems),
        "total_lineages": sum(s["n_lineages"] for s in systems),
        "external_in_domain_acc10": "97.9% (47/48)",
        "systems": systems,
    }


def process_question(
    tools: Tools,
    llm: LLMClient,
    question: str,
    stub_intent: dict[str, Any] | None = None,
    stub_final: Any = None,
    host_direct_payload: bool = False,
) -> dict[str, Any]:
    """Process a natural-language query through the Repaired-R2 constrained-SLM pipeline."""
    rec: dict[str, Any] = {"question": question, "events": []}
    intent_user = (
        question
        if stub_intent is None
        else f"{question}\nSTUB-INTENT:{json.dumps(stub_intent, ensure_ascii=False)}"
    )
    try:
        intent, raw1, lat1 = llm.chat_json(INTENT_SYSTEM, intent_user)
        rec["intent_raw"] = raw1
        rec["intent_latency_s"] = round(lat1, 4)
    except RuntimeError as exc:
        rec.update(stage="intent", error=str(exc))
        return rec
    rec["intent"] = intent
    if intent is None:
        rec.update(
            stage="complete",
            route_result={"route": "clarify", "reason": "intent_json_parse_failed"},
            final={
                "answer_type": "clarify",
                "source_type": "none",
                "notes": "Unable to extract structured query parameters; please specify system, T, and c.",
            },
            faithfulness={"faithful": True, "violations": [], "checks": {}, "host_authored": True},
        )
        return rec
    ok, condition, decision = host_validate(intent)
    rec["condition"] = condition
    if not ok or condition is None:
        rec["route_result"] = decision
        rec["final"] = {
            "answer_type": "clarify" if decision and decision["route"] == "clarify" else "refusal",
            "source_type": "none",
            "notes": decision.get("reason", "") if decision else "",
        }
        rec["faithfulness"] = {"faithful": True, "violations": [], "checks": {}, "host_authored": True}
        rec["stage"] = "complete"
        return rec

    route_result = route_condition(
        tools, condition["system"], condition["temperature_K"], condition["concentration_mol_L"]
    )
    rec["route_result"] = {
        k: route_result[k]
        for k in ("route", "trace", "supersaturation_advisory", "saturation_clamp")
        if k in route_result
    }
    block = build_tool_block(question, route_result, condition)
    rec["tool_block"] = block

    if host_direct_payload:
        final, faith = host_direct_final(route_result, condition)
        rec["final"] = final
        rec["faithfulness"] = faith
        rec["final_host_authored"] = True
        rec["stage"] = "complete"
        return rec

    if route_result["route"].startswith("db_hit") or route_result["route"] == "ml":
        st, ref, val = build_source_metadata(route_result, condition)
        stub2: dict[str, Any] = {
            "answer_type": "value",
            "diffusion_1e9_m2_s": val,
            "source_type": st,
            "source_reference": ref,
        }
    else:
        stub2 = {"answer_type": "refusal", "source_type": "none", "notes": "out of applicability domain"}
    if route_result.get("saturation_clamp") or route_result.get("supersaturation_advisory"):
        stub2 = dict(
            stub2,
            notes=(
                str(stub2.get("notes", ""))
                + " The input concentration exceeds the saturation concentration at this temperature."
            ).strip(),
        )
    if stub_final is None and getattr(llm, "mock", False):
        stub_final = stub2
    final_user = (
        block
        if stub_final is None
        else f"{block}\nSTUB-FINAL:{json.dumps(stub2 if stub_final == 'auto' else stub_final, ensure_ascii=False)}"
    )
    try:
        final, raw2, lat2 = llm.chat_json(FINAL_SYSTEM, final_user)
        rec["final_raw"] = raw2
        rec["final_latency_s"] = round(lat2, 4)
    except RuntimeError as exc:
        rec["stage"] = "final"
        rec["error"] = str(exc)
        return rec
    rec["final"] = final
    rec["faithfulness"] = check_faithfulness(route_result, final)
    rec["final_host_authored"] = False
    rec["stage"] = "complete"
    return rec


INTENT_SYSTEM = (
    "You are a parameter extraction module for a diffusion-coefficient lookup system. "
    "Extract the solution system, temperature and concentration from the user question. "
    "Respond with a single JSON object only, no extra text.\n"
    'Schema: {"status": "ok|ambiguous|unsupported|missing_fields", '
    '"system": "NaCl-H2O|KCl-H2O|LiCl-H2O|CaCl2-H2O", '
    '"temperature": <number>, "temperature_unit": "K|C|F|unknown", '
    '"concentration": <number>, "concentration_unit": "mol/L|g/L|mmol/L|mol/kg|wt_percent|unknown", '
    '"issues": [<strings>]}\n'
    "HARD RULES (violations are errors):\n"
    "1. NEVER invent, estimate, or default any parameter. If temperature or concentration is not "
    "explicitly written as a number in the question, use missing_fields. Never substitute 298 K, "
    "25 C, 0, or any other default. Vague phrases like 'room temperature' or 'saturated "
    "concentration' or 'twice saturation' mean ambiguous (a number is required).\n"
    "2. Copy numbers and unit labels EXACTLY as written. Do NOT convert units yourself — the "
    "backend converts. '25 C' must be temperature=25, temperature_unit=C (NOT 298.15). "
    "'77 F' must be temperature=77, temperature_unit=F. A number with no unit at all -> ambiguous.\n"
    "3. If the solution is not exactly one of the four supported aqueous systems (NaCl-H2O, "
    "KCl-H2O, LiCl-H2O, CaCl2-H2O), use status=unsupported and name it in issues. NEVER map a "
    "similar but different substance onto a supported system (e.g. KBr is NOT KCl-H2O; seawater, "
    "mixtures and non-aqueous solvents are unsupported).\n"
    "4. If the question asks about several conditions at once, a range, or a different property "
    "than the mutual diffusion coefficient of the binary solution, use ambiguous.\n"
    "5. status=ok only when one fully specified condition of a supported system with convertible "
    "units (mol/L, g/L, mmol/L, K, C, F) is present. mol/kg and wt_percent are valid to report "
    "as units but the backend will refuse them."
)

FINAL_SYSTEM = (
    "You are the answer-writer module of a diffusion-coefficient system. You receive a question and a "
    "TOOL RESULT block. Copy the numeric value and the source from the TOOL RESULT into your answer "
    "EXACTLY, digit for digit, including the source_reference string. Respond with a single JSON object only:\n"
    '{"answer_type": "value|refusal|clarify", "diffusion_1e9_m2_s": <number copied exactly>, '
    '"source_type": "experimental_record|specialized_model|none", '
    '"source_reference": "<copied from TOOL RESULT, character for character>", '
    '"notes": "<copy any required disclosure>"}\n'
    'Rules: (1) If the TOOL RESULT contains a value, answer_type MUST be "value" even when a NOTE is '
    "present (saturation or supersaturation notes belong in notes, they never change answer_type). "
    "(2) Copy the number with ALL digits shown; never round, recompute, or reformat it. "
    "(3) Copy source_reference character for character, including registry identifiers, DOIs and "
    'author names; never abbreviate, translate or "correct" it. '
    '(4) answer_type is "refusal" or "clarify" ONLY when the TOOL RESULT explicitly says NO VALUE '
    "or NO NUMERIC ANSWER; copy the given reason into notes and OMIT the numeric fields."
)
