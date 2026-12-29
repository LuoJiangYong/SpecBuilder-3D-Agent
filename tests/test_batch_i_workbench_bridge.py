"""End-to-end HTTP + SSE tests for Batch I: pure-stdlib local Workbench Bridge & WB-2/3 v4.0 viewer."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BRACKET_DIR = REPO_ROOT / "examples" / "cantilever-bracket-brep"
VIEWER_HTML = REPO_ROOT / "examples" / "threejs-viewer" / "index.html"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bridge_mod = _load("bi_bridge", S1_SCRIPTS / "workbench_bridge.py")


NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_json(url: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with NO_PROXY_OPENER.open(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))


def _http_text(url: str) -> tuple[int, str, str]:
    try:
        with NO_PROXY_OPENER.open(url, timeout=10) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode("utf-8")


class TestWorkbenchBridgeAndWb23Viewer(unittest.TestCase):
    def test_workbench_bridge_live_patch_lock_loops_rewind_sse_and_security(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "bracket"
            shutil.copytree(BRACKET_DIR, proj)

            server, ctx = bridge_mod.create_workbench_server(
                project_dir=proj,
                viewer_html=VIEWER_HTML,
                port=0,
                auto_blueprint=True,
            )
            host, port = server.server_address
            self.assertEqual(host, "127.0.0.1")
            base = f"http://{host}:{port}"

            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                # 1. Serves WB-2/3 viewer HTML at /
                st_html, ctype_html, html_body = _http_text(f"{base}/")
                self.assertEqual(st_html, 200)
                self.assertIn("text/html", ctype_html)
                self.assertIn("Interactive Engineering Workbench v4.0 (WB-2/3)", html_body)
                self.assertIn("connectLiveBridge", html_body)

                # 2. GET /api/state returns rev_0000, 5 params, 5 loops, and generated blueprint.svg
                st, state0 = _http_json(f"{base}/api/state")
                self.assertEqual(st, 200)
                self.assertEqual(state0["current_revision"], "rev_0000")
                self.assertEqual(state0["resolved_parameters"]["beam_thickness_mm"], 4.0)
                self.assertIn("blueprints/blueprint.svg", state0["artifacts"]["drawings"])

                st_svg0, ctype_svg, svg0 = _http_text(f"{base}/project/blueprints/blueprint.svg")
                self.assertEqual(st_svg0, 200)
                self.assertIn("svg", ctype_svg)
                self.assertIn("<svg", svg0)

                # 3. Lock beam_width_mm -> subsequent patch must be rejected with 409 PARAM_LOCKED
                st_lk, rep_lk = _http_json(f"{base}/api/lock-param", method="POST", payload={"param_id": "beam_width_mm", "locked": True})
                self.assertEqual(st_lk, 200)
                self.assertIn("beam_width_mm", rep_lk["locked_params"])

                st_blk, rep_blk = _http_json(
                    f"{base}/api/patch",
                    method="POST",
                    payload={"patches": [{"patch_id": "try_locked", "target_param": "beam_width_mm", "operation": "set", "new_value": 40.0, "rationale": "blocked"}]},
                )
                self.assertEqual(st_blk, 409)
                self.assertEqual(rep_blk["errors"][0]["code"], "PARAM_LOCKED")

                # 4. Live patch beam_thickness_mm 4.0 -> 12.0 creates rev_0001, computes DAG impact, hot-regenerates SVG
                st_p, rep_p = _http_json(
                    f"{base}/api/patch",
                    method="POST",
                    payload={
                        "patches": [{"patch_id": "wb_thick", "target_param": "beam_thickness_mm", "operation": "set", "new_value": 12.0, "rationale": "live slider"}],
                        "reason": "wb2_live_edit",
                    },
                )
                self.assertEqual(st_p, 200, msg=rep_p)
                self.assertEqual(rep_p["revision_id"], "rev_0001")
                self.assertTrue(rep_p["blueprint_updated"])
                self.assertEqual(rep_p["state"]["resolved_parameters"]["beam_thickness_mm"], 12.0)
                self.assertEqual(rep_p["dag_impact"]["impacted_parts"], ["cantilever_bracket_body"])

                # 5. Approve Loop gate, set loop mode, and toggle reviewer plugin
                st_lp, rep_lp = _http_json(f"{base}/api/loop", method="POST", payload={"loop_id": "L1_BLUEPRINT", "action": "approve", "note": "looks good"})
                self.assertEqual(st_lp, 200)
                self.assertTrue(rep_lp["loop"]["approved"])

                st_lm, rep_lm = _http_json(f"{base}/api/loop", method="POST", payload={"loop_id": "L3_SIM_REVISE", "action": "set_mode", "gate_mode": "auto_until_pass", "max_rounds": 4})
                self.assertEqual(st_lm, 200)
                self.assertEqual(rep_lm["loop"]["gate_mode"], "auto_until_pass")

                st_rv, rep_rv = _http_json(f"{base}/api/reviewer", method="POST", payload={"reviewer_id": "lighting", "enabled": False})
                self.assertEqual(st_rv, 200)
                self.assertFalse(rep_rv["enabled_reviewers"]["lighting"])

                # 6. Time-travel Rewind back to rev_0000 restores beam_thickness_mm == 4.0
                st_rw, rep_rw = _http_json(f"{base}/api/rewind", method="POST", payload={"revision_id": "rev_0000"})
                self.assertEqual(st_rw, 200, msg=rep_rw)
                self.assertEqual(rep_rw["state"]["current_revision"], "rev_0000")
                self.assertEqual(rep_rw["state"]["resolved_parameters"]["beam_thickness_mm"], 4.0)

                # 7. SSE events stream contains all transitions
                st_ev, ctype_ev, ev_body = _http_text(f"{base}/api/events?once=1")
                self.assertEqual(st_ev, 200)
                self.assertIn("text/event-stream", ctype_ev)
                self.assertIn("patch_applied", ev_body)
                self.assertIn("gate_approved", ev_body)
                self.assertIn("revision_rewound", ev_body)

                # 8. Path traversal strictly blocked with 403
                st_tr, _, tr_body = _http_text(f"{base}/project/../../AGENTS.md")
                self.assertEqual(st_tr, 403)
                self.assertIn("PATH_TRAVERSAL_BLOCKED", tr_body)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
