"""End-to-end HTTP tests for the AquaDiff-Bench v1.1 Web Workbench server."""

from __future__ import annotations

import json
import threading
import unittest
from urllib import request as urlreq

from aquadiff.web.server import create_server


class TestWebAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server, cls.state = create_server(host="127.0.0.1", port=0, mock_llm=True)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.state.tools.close()

    def _get_json(self, path: str) -> dict:
        with urlreq.urlopen(self.base + path, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            return json.loads(resp.read().decode("utf-8"))

    def _post_json(self, path: str, payload: dict) -> dict:
        req = urlreq.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlreq.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            return json.loads(resp.read().decode("utf-8"))

    def test_index_and_static_assets(self) -> None:
        for path in ["/", "/static/styles.css", "/static/app.js"]:
            with urlreq.urlopen(self.base + path, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                self.assertGreater(len(resp.read()), 500)

    def test_meta_endpoint(self) -> None:
        meta = self._get_json("/api/meta")
        self.assertEqual(meta["total_records"], 785)
        self.assertEqual(meta["total_lineages"], 45)
        self.assertEqual(len(meta["systems"]), 4)
        self.assertTrue(len(meta["systems"][0]["points"]) > 100)

    def test_deterministic_query_endpoint(self) -> None:
        res = self._post_json(
            "/api/query",
            {"system": "NaCl-H2O", "temperature": 25, "temperature_unit": "C", "concentration": 1.0, "concentration_unit": "mol/L"},
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["route_result"]["route"], "db_hit")

    def test_batch_fo57_preset(self) -> None:
        res = self._post_json("/api/batch", {"preset": "fo_57"})
        self.assertEqual(res["summary"]["total"], 57)
        self.assertEqual(res["summary"]["db_hit"], 19)
        self.assertEqual(res["summary"]["ml"], 38)
        self.assertEqual(res["summary"]["refusal"], 0)

    def test_sweep_endpoint(self) -> None:
        res = self._post_json(
            "/api/sweep",
            {"system": "NaCl-H2O", "axis": "c", "fixed_value": 298.15, "n_points": 40},
        )
        self.assertTrue(res["ok"] and res["in_domain"])
        self.assertGreaterEqual(len(res["curve"]), 40)
        self.assertGreater(len(res["experimental"]), 10)

    def test_ask_stream_audited_replay(self) -> None:
        req = urlreq.Request(
            self.base + "/api/ask_stream",
            data=json.dumps({"replay_case": "sat_clamp_ml", "host_direct_payload": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlreq.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            lines = [json.loads(ln) for ln in resp.read().decode("utf-8").splitlines() if ln.strip()]
        types = [e["type"] for e in lines]
        self.assertIn("stage", types)
        self.assertEqual(types[-1], "final")
        final_ev = lines[-1]
        self.assertTrue(final_ev["faithfulness"]["faithful"])
        self.assertEqual(final_ev["final"]["source_type"], "specialized_model")

    def test_plan_a_fail_closed_routing_vs_conceptual_discussion(self) -> None:
        from aquadiff.web.server import is_conceptual_discussion

        # Numerical / property queries MUST NEVER enter conceptual discussion
        self.assertFalse(is_conceptual_discussion("What is the mutual diffusion coefficient of MgSO4 at 298 K and 1.0 mol/L?"))
        self.assertFalse(is_conceptual_discussion("Explain what D is for NaCl at 25 C and 1.0 M"))
        self.assertFalse(is_conceptual_discussion("氯化钠 298.15 K、10 wt% 的扩散系数是多少？"))
        self.assertFalse(is_conceptual_discussion("NaCl at 298.15 K and 0.5"))
        self.assertFalse(is_conceptual_discussion("What is the diffusion coefficient of NaCl at room temperature?"))
        self.assertFalse(is_conceptual_discussion("NaCl diffusion at room temperature"))
        self.assertFalse(is_conceptual_discussion("NaCl at room temperature and saturated concentration"))
        # General chat & conceptual / follow-up questions CAN enter bounded discussion
        self.assertTrue(is_conceptual_discussion("Why does saturation clamping happen?"))
        self.assertTrue(is_conceptual_discussion("解释一下适用域盒和饱和夹取的原理"))
        self.assertTrue(is_conceptual_discussion("你是什么模型？"))
        self.assertTrue(is_conceptual_discussion("聊聊正渗透膜传质"))
        self.assertTrue(is_conceptual_discussion("谢谢，解释得很清楚"))

        req = urlreq.Request(
            self.base + "/api/ask_stream",
            data=json.dumps({"question": "Explain how saturation clamping works"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlreq.urlopen(req, timeout=10) as resp:
            lines = [json.loads(ln) for ln in resp.read().decode("utf-8").splitlines() if ln.strip()]
        self.assertEqual(lines[-1]["final"]["answer_type"], "discussion")
        self.assertTrue(lines[-1]["meta"]["non_numeric"])

    def test_models_probe_endpoint(self) -> None:
        res = self._post_json(
            "/api/models",
            {"base_url": "https://api.deepseek.com", "api_key": "sk-demo", "api_type": "openai"},
        )
        self.assertTrue(res["reachable"])
        self.assertEqual(res["base_url"], "https://api.deepseek.com/v1")
        self.assertEqual(res["api_type"], "openai")

    def test_config_persistence_across_restart(self) -> None:
        import pathlib
        import tempfile
        from aquadiff.web.server import AppState

        with tempfile.TemporaryDirectory() as td:
            cfg_file = pathlib.Path(td) / "config.json"
            s1 = AppState(config_path=cfg_file, mock_llm=False)
            try:
                s1.llm.base_url = "https://api.deepseek.com/v1"
                s1.llm.model = "deepseek-chat"
                s1.llm.api_key = "sk-persist-demo"
                s1.remember_api_key = True
                s1._persist_config()
            finally:
                s1.tools.close()

            s2 = AppState(config_path=cfg_file, mock_llm=False)
            try:
                self.assertEqual(s2.llm.base_url, "https://api.deepseek.com/v1")
                self.assertEqual(s2.llm.model, "deepseek-chat")
                self.assertEqual(s2.llm.api_key, "sk-persist-demo")
                # Unchecking remember_api_key clears key from disk while preserving model/url
                s2.remember_api_key = False
                s2._persist_config()
                raw = json.loads(cfg_file.read_text(encoding="utf-8"))
                self.assertNotIn("api_key", raw)
                self.assertEqual(raw["model"], "deepseek-chat")
            finally:
                s2.tools.close()


if __name__ == "__main__":
    unittest.main()
