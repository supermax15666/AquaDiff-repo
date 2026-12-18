"""Zero-GPU unit tests for AquaDiff-Bench v1.1 deterministic routing & Repaired-R2 faithfulness."""

from __future__ import annotations

import io
import json
import unittest
from unittest import mock
from urllib import error as urlerr

from aquadiff import (
    LLMClient,
    Tools,
    build_source_metadata,
    check_faithfulness,
    compute_sweep,
    evaluate_batch,
    evaluate_structured,
    get_system_catalog,
    host_direct_final,
    host_validate,
    process_question,
    route_condition,
)
from aquadiff.core import _extract_json, _normalize_base_url, _strip_think_tags


class TestCoreRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tools = Tools()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tools.close()

    def test_catalog_counts(self) -> None:
        cat = get_system_catalog(self.tools, include_points=True)
        self.assertEqual(cat["total_records"], 785)
        self.assertEqual(cat["total_lineages"], 45)
        self.assertEqual(len(cat["systems"]), 4)
        self.assertTrue(all(len(s["points"]) == s["n_records"] for s in cat["systems"]))

    def test_db_hit_with_celsius_conversion(self) -> None:
        res = evaluate_structured(self.tools, "NaCl-H2O", 25.0, 1.0, temperature_unit="C", concentration_unit="mol/L")
        self.assertTrue(res["ok"])
        self.assertEqual(res["route_result"]["route"], "db_hit")
        self.assertEqual(res["final"]["answer_type"], "value")
        self.assertEqual(res["final"]["source_type"], "experimental_record")
        self.assertAlmostEqual(res["final"]["diffusion_1e9_m2_s"], 1.483, places=3)

    def test_metastable_supersaturated_db_hit_not_clamped(self) -> None:
        res = evaluate_structured(self.tools, "KCl-H2O", 293.0, 4.45)
        self.assertEqual(res["route_result"]["route"], "db_hit")
        self.assertTrue(res["route_result"]["supersaturation_advisory"])
        self.assertNotIn("saturation_clamp", res["route_result"])
        self.assertIn("saturat", res["final"]["notes"].lower())

    def test_supersaturation_clamp_to_ml(self) -> None:
        res = evaluate_structured(self.tools, "KCl-H2O", 298.15, 6.0)
        self.assertEqual(res["route_result"]["route"], "ml")
        self.assertIn("saturation_clamp", res["route_result"])
        self.assertLess(res["route_result"]["saturation_clamp"]["c_sat_mol_L"], 6.0)
        self.assertEqual(res["final"]["source_type"], "specialized_model")
        self.assertIn("registry ffbc8b45", res["final"]["source_reference"])

    def test_out_of_domain_refusal(self) -> None:
        res = evaluate_structured(self.tools, "LiCl-H2O", 250.0, 2.0)
        self.assertEqual(res["route_result"]["route"], "refuse_out_of_domain")
        self.assertEqual(res["final"]["answer_type"], "refusal")
        self.assertIn("temperature_K", res["meta"]["out_fields"])

    def test_density_dependent_unit_refusal(self) -> None:
        res = evaluate_structured(self.tools, "NaCl-H2O", 298.15, 10.0, concentration_unit="wt_percent")
        self.assertFalse(res["ok"])
        self.assertEqual(res["route_result"]["route"], "refuse_unit_unconvertible")
        self.assertEqual(res["final"]["answer_type"], "refusal")

    def test_r2_faithfulness_detects_source_reference_drift(self) -> None:
        r = route_condition(self.tools, "NaCl-H2O", 323.15, 1.5)
        self.assertEqual(r["route"], "ml")
        st, ref, val = build_source_metadata(r)
        good = {"answer_type": "value", "diffusion_1e9_m2_s": val, "source_type": st, "source_reference": ref, "notes": ""}
        bad = dict(good, source_reference="wrong-registry-id")
        self.assertTrue(check_faithfulness(r, good)["faithful"])
        fa_bad = check_faithfulness(r, bad)
        self.assertFalse(fa_bad["faithful"])
        self.assertFalse(fa_bad["checks"]["source_reference"])

    def test_host_direct_payload_mock_slm(self) -> None:
        llm = LLMClient(mock=True)
        stub = {
            "status": "ok",
            "system": "NaCl-H2O",
            "temperature": 25.0,
            "temperature_unit": "C",
            "concentration": 1.0,
            "concentration_unit": "mol/L",
            "issues": [],
        }
        rec = process_question(self.tools, llm, "NaCl at 25 C 1 M", stub_intent=stub, host_direct_payload=True)
        self.assertTrue(rec["final_host_authored"])
        self.assertTrue(rec["faithfulness"]["faithful"])
        self.assertEqual(rec["final"]["answer_type"], "value")

    def test_batch_evaluation(self) -> None:
        rows = [
            {"id": "B1", "system": "NaCl-H2O", "T_K": 298.15, "c_mol_L": 1.0},
            {"id": "B2", "system": "KCl-H2O", "T_K": 298.15, "c_mol_L": 6.0},
            {"id": "B3", "system": "LiCl-H2O", "T_K": 250.0, "c_mol_L": 2.0},
        ]
        out = evaluate_batch(self.tools, rows)
        self.assertEqual(out["summary"]["total"], 3)
        self.assertEqual(out["summary"]["db_hit"], 1)
        self.assertEqual(out["summary"]["ml"], 1)
        self.assertEqual(out["summary"]["saturation_clamp"], 1)
        self.assertEqual(out["summary"]["refusal"], 1)

    def test_isotherm_and_temp_sweep(self) -> None:
        iso = compute_sweep(self.tools, "NaCl-H2O", axis="c", fixed_value=298.15, n_points=50)
        self.assertTrue(iso["ok"] and iso["in_domain"])
        self.assertGreaterEqual(len(iso["curve"]), 50)
        self.assertGreater(len(iso["experimental"]), 10)
        self.assertIsNotNone(iso["c_sat_mol_L"])

        sw_t = compute_sweep(self.tools, "KCl-H2O", axis="T", fixed_value=1.0, n_points=40)
        self.assertTrue(sw_t["ok"] and sw_t["in_domain"])
        self.assertEqual(len(sw_t["curve"]), 40)

        ood = compute_sweep(self.tools, "LiCl-H2O", axis="c", fixed_value=250.0, n_points=30)
        self.assertTrue(ood["ok"])
        self.assertFalse(ood["in_domain"])

    def test_runtime_model_sha256_verification(self) -> None:
        # All 4 frozen regressors pass live SHA-256 verification and unpickle cleanly
        for sys_name in ("NaCl-H2O", "KCl-H2O", "LiCl-H2O", "CaCl2-H2O"):
            model_path = self.tools.registry_dir / f"{sys_name}.joblib"
            digest = self.tools._verify_model_sha256(sys_name, model_path)
            self.assertEqual(len(digest), 64)
            res = evaluate_structured(self.tools, sys_name, 300.0, 1.2345)
            self.assertEqual(res["route_result"]["route"], "ml")
            self.assertGreater(float(res["final"]["diffusion_1e9_m2_s"]), 0.0)
        # Tampered expected digest is rejected before joblib.load
        model_path = self.tools.registry_dir / "NaCl-H2O.joblib"
        orig_sha = self.tools.registry_systems["NaCl-H2O"]["artifact"]["sha256"]
        try:
            self.tools.registry_systems["NaCl-H2O"]["artifact"]["sha256"] = "0" * 64
            with self.assertRaises(RuntimeError):
                self.tools._verify_model_sha256("NaCl-H2O", model_path)
        finally:
            self.tools.registry_systems["NaCl-H2O"]["artifact"]["sha256"] = orig_sha

    def test_missing_concentration_unit_requests_clarification(self) -> None:
        for bad_unit in (None, "", "unknown"):
            ok, cond, err = host_validate({
                "status": "ok",
                "system": "NaCl-H2O",
                "temperature": 298.15,
                "temperature_unit": "K",
                "concentration": 0.5,
                "concentration_unit": bad_unit,
                "issues": [],
            })
            self.assertFalse(ok)
            self.assertIsNone(cond)
            self.assertEqual(err["route"], "clarify")

    def test_llm_base_url_normalization(self) -> None:
        self.assertEqual(_normalize_base_url("http://127.0.0.1:1234"), "http://127.0.0.1:1234/v1")
        self.assertEqual(_normalize_base_url("https://api.deepseek.com/"), "https://api.deepseek.com/v1")
        self.assertEqual(
            _normalize_base_url("https://api.deepseek.com/v1/chat/completions"),
            "https://api.deepseek.com/v1",
        )
        self.assertEqual(
            _normalize_base_url("https://dashscope.aliyuncs.com/compatible-mode/v1/"),
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        self.assertEqual(
            _normalize_base_url("https://open.bigmodel.cn/api/paas/v4/chat/completions"),
            "https://open.bigmodel.cn/api/paas/v4",
        )

    def test_llm_think_tags_and_nested_json_extraction(self) -> None:
        raw = (
            '<think>Draft thought with decoy {"status": "wrong"} inside thinking</think>\n'
            'Sure, here is the JSON:\n'
            '```json\n'
            '{"status": "ok", "system": "NaCl-H2O", "temperature": 25, '
            '"temperature_unit": "C", "concentration": 1.0, '
            '"concentration_unit": "mol/L", "issues": []}\n'
            '```'
        )
        self.assertNotIn("decoy", _strip_think_tags(raw))
        parsed = _extract_json(raw)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["status"], "ok")
        self.assertEqual(parsed["system"], "NaCl-H2O")

    def test_llm_http400_temperature_and_max_completion_tokens_fallback(self) -> None:
        client = LLMClient(base_url="https://example.test/v1", model="kimi-k2.5", api_key="sk-test")
        seen_bodies: list[dict] = []

        class _FakeResp:
            def __init__(self, payload: bytes) -> None:
                self._payload = payload

            def read(self) -> bytes:
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=60):
            body = json.loads(req.data.decode("utf-8"))
            seen_bodies.append(body)
            if len(seen_bodies) == 1:
                err_msg = b'{"error":{"message":"invalid temperature: only 1 is allowed; use max_completion_tokens"}}'
                raise urlerr.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(err_msg))
            ok_payload = json.dumps({
                "choices": [{"message": {"content": '{"status":"ok","system":"KCl-H2O"}'}}]
            }).encode("utf-8")
            return _FakeResp(ok_payload)

        with mock.patch("aquadiff.core._urlreq.urlopen", side_effect=fake_urlopen):
            obj, _raw, _lat = client.chat_json("sys", "user", max_tokens=256, temperature=0.0)
        self.assertEqual(len(seen_bodies), 2)
        self.assertIn("temperature", seen_bodies[0])
        self.assertIn("max_tokens", seen_bodies[0])
        self.assertNotIn("temperature", seen_bodies[1])
        self.assertNotIn("max_tokens", seen_bodies[1])
        self.assertEqual(seen_bodies[1]["max_completion_tokens"], 256)
        self.assertEqual(obj, {"status": "ok", "system": "KCl-H2O"})

    def test_llm_thinking_model_empty_content_retries_with_higher_budget(self) -> None:
        client = LLMClient(base_url="http://127.0.0.1:1234/v1", model="qwen/qwen3.8-27b")
        seen_caps: list[int] = []

        class _FakeResp:
            def __init__(self, payload: bytes) -> None:
                self._payload = payload

            def read(self) -> bytes:
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=90):
            body = json.loads(req.data.decode("utf-8"))
            seen_caps.append(body["max_tokens"])
            if len(seen_caps) == 1:
                resp = {
                    "choices": [{
                        "finish_reason": "length",
                        "message": {"content": "", "reasoning_content": "thinking..."},
                    }]
                }
            else:
                resp = {
                    "choices": [{
                        "finish_reason": "stop",
                        "message": {"content": "Saturation clamping prevents extrapolation above c_sat."},
                    }]
                }
            return _FakeResp(json.dumps(resp).encode("utf-8"))

        with mock.patch("aquadiff.core._urlreq.urlopen", side_effect=fake_urlopen):
            text, _lat = client.chat_text("sys", "user", max_tokens=512, retries=2)
        self.assertEqual(len(seen_caps), 2)
        self.assertEqual(seen_caps[0], 512)
        self.assertGreaterEqual(seen_caps[1], 4096)
        self.assertIn("Saturation clamping", text)

    def test_llm_native_anthropic_messages_and_models(self) -> None:
        client = LLMClient(
            base_url="https://api.anthropic.com/v1/messages",
            model="claude-sonnet-4-20250514",
            api_key="sk-ant-test",
        )
        self.assertEqual(client.base_url, "https://api.anthropic.com/v1")
        self.assertEqual(client.api_type, "anthropic")
        seen_reqs = []

        class _FakeResp:
            def __init__(self, payload: bytes) -> None:
                self._payload = payload

            def read(self) -> bytes:
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=90):
            seen_reqs.append((req.full_url, dict(req.header_items()), req.data))
            if req.full_url.endswith("/models"):
                return _FakeResp(json.dumps({"data": [{"id": "claude-sonnet-4-20250514"}]}).encode("utf-8"))
            return _FakeResp(json.dumps({
                "content": [
                    {"type": "thinking", "thinking": "hidden"},
                    {"type": "text", "text": '{"status":"ok","system":"NaCl-H2O"}'},
                ]
            }).encode("utf-8"))

        with mock.patch("aquadiff.core._urlreq.urlopen", side_effect=fake_urlopen):
            probe = client.probe()
            obj, _raw, _lat = client.chat_json("sys prompt", "user msg")
        self.assertTrue(probe["reachable"])
        self.assertEqual(probe["models"], ["claude-sonnet-4-20250514"])
        self.assertEqual(obj, {"status": "ok", "system": "NaCl-H2O"})
        # Verify Anthropic headers and /messages endpoint
        self.assertEqual(seen_reqs[1][0], "https://api.anthropic.com/v1/messages")
        hdrs = {k.lower(): v for k, v in seen_reqs[1][1].items()}
        self.assertEqual(hdrs.get("x-api-key"), "sk-ant-test")
        self.assertEqual(hdrs.get("anthropic-version"), "2023-06-01")


if __name__ == "__main__":
    unittest.main()
