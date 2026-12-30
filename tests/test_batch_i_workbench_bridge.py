"""End-to-end HTTP + SSE tests for Batch I / I+: pure-stdlib local Workbench Bridge & WB-3 v4.1 viewer."""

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
VIEWER_HTML = REPO_ROOT / "workbench" / "index.html"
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
        with NO_PROXY_OPENER.open(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))


def _http_text(url: str, *, headers: dict[str, str] | None = None) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with NO_PROXY_OPENER.open(req, timeout=15) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode("utf-8")


class TestWorkbenchBridgeAndWb3Viewer(unittest.TestCase):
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
                # 1. Serves modular WB-3 v4.1 workbench HTML at / plus static styles/ & js/ ES modules
                st_html, ctype_html, html_body = _http_text(f"{base}/")
                self.assertEqual(st_html, 200)
                self.assertIn("text/html", ctype_html)
                self.assertIn("Interactive Engineering Workbench v4.1 (WB-3)", html_body)
                self.assertIn("./styles/tokens.css", html_body)
                self.assertIn("./js/app.js", html_body)
                self.assertIn("svg-lightbox", html_body)

                st_css, ctype_css, css_body = _http_text(f"{base}/styles/tokens.css")
                self.assertEqual(st_css, 200)
                self.assertIn("text/css", ctype_css)
                self.assertIn("--canvas-bg", css_body)

                st_app, ctype_js, app_body = _http_text(f"{base}/js/app.js")
                self.assertEqual(st_app, 200)
                self.assertIn("javascript", ctype_js)
                self.assertIn("connectLiveBridge", app_body)
                self.assertIn("bridgeApplyReviewPatch", app_body)

                st_ld, _, ld_body = _http_text(f"{base}/js/lookdev.js")
                self.assertEqual(st_ld, 200)
                self.assertIn("getProceduralTexturePack", ld_body)

                st_pt, _, pt_body = _http_text(f"{base}/js/physics_telemetry.js")
                self.assertEqual(st_pt, 200)
                self.assertIn("simulation-result-v1", pt_body)

                # Static workbench route blocks directory traversal with 403
                st_wb_tr, _, wb_tr_body = _http_text(f"{base}/js/../../AGENTS.md")
                self.assertEqual(st_wb_tr, 403)
                self.assertIn("PATH_TRAVERSAL_BLOCKED", wb_tr_body)

                # 2. GET /api/state returns rev_0000, 5 params, 5 loops, lookdev defaults & blueprint.svg
                st, state0 = _http_json(f"{base}/api/state")
                self.assertEqual(st, 200)
                self.assertEqual(state0["bridge_version"], "4.1-wb3")
                self.assertEqual(state0["current_revision"], "rev_0000")
                self.assertEqual(state0["resolved_parameters"]["beam_thickness_mm"], 4.0)
                self.assertIn("blueprints/blueprint.svg", state0["artifacts"]["drawings"])
                self.assertFalse(state0["capabilities"]["can_rebuild"])
                self.assertEqual(state0["lookdev"]["lighting_preset"], "studio_soft")

                st_svg0, ctype_svg, svg0 = _http_text(f"{base}/project/blueprints/blueprint.svg")
                self.assertEqual(st_svg0, 200)
                self.assertIn("svg", ctype_svg)
                self.assertIn("<svg", svg0)

                # 3. Lock beam_width_mm -> subsequent patch rejected with 409 PARAM_LOCKED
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

                # 4. Security RCE guard: client-supplied shell command fields strictly rejected (400)
                st_rce, rep_rce = _http_json(
                    f"{base}/api/rebuild",
                    method="POST",
                    payload={"cmd": "echo pwned"},
                )
                self.assertEqual(st_rce, 400)
                self.assertEqual(rep_rce["errors"][0]["code"], "UNTRUSTED_COMMAND_REJECTED")

                # Without hook configured, /api/rebuild returns honest HOOK_NOT_CONFIGURED
                st_nh, rep_nh = _http_json(f"{base}/api/rebuild", method="POST", payload={})
                self.assertEqual(st_nh, 400)
                self.assertEqual(rep_nh["errors"][0]["code"], "HOOK_NOT_CONFIGURED")

                # 5. Live patch beam_thickness_mm 4.0 -> 12.0 creates rev_0001, computes DAG impact, hot-regenerates SVG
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

                # 6. Persist validated Look-Dev lighting & surface micro-texture settings
                st_ld, rep_ld = _http_json(
                    f"{base}/api/lookdev",
                    method="POST",
                    payload={
                        "lighting_preset": "dramatic_rim",
                        "texture_mode": "brushed_metal",
                        "exposure": 1.25,
                        "key_azimuth_deg": 120.0,
                        "bump_strength": 0.55,
                        "clearcoat": 0.4,
                        "edge_creases": True,
                    },
                )
                self.assertEqual(st_ld, 200, msg=rep_ld)
                self.assertEqual(rep_ld["lookdev"]["lighting_preset"], "dramatic_rim")
                self.assertEqual(rep_ld["lookdev"]["texture_mode"], "brushed_metal")
                self.assertTrue(rep_ld["lookdev"]["edge_creases"])

                # 7. Approve Loop gate, set loop mode, and toggle reviewer plugin
                st_lp, rep_lp = _http_json(f"{base}/api/loop", method="POST", payload={"loop_id": "L1_BLUEPRINT", "action": "approve", "note": "looks good"})
                self.assertEqual(st_lp, 200)
                self.assertTrue(rep_lp["loop"]["approved"])

                st_lm, rep_lm = _http_json(f"{base}/api/loop", method="POST", payload={"loop_id": "L3_SIM_REVISE", "action": "set_mode", "gate_mode": "auto_until_pass", "max_rounds": 4})
                self.assertEqual(st_lm, 200)
                self.assertEqual(rep_lm["loop"]["gate_mode"], "auto_until_pass")

                st_rv, rep_rv = _http_json(f"{base}/api/reviewer", method="POST", payload={"reviewer_id": "lighting", "enabled": False})
                self.assertEqual(st_rv, 200)
                self.assertFalse(rep_rv["enabled_reviewers"]["lighting"])

                # 8. Time-travel Rewind back to rev_0000 restores beam_thickness_mm == 4.0
                st_rw, rep_rw = _http_json(f"{base}/api/rewind", method="POST", payload={"revision_id": "rev_0000"})
                self.assertEqual(st_rw, 200, msg=rep_rw)
                self.assertEqual(rep_rw["state"]["current_revision"], "rev_0000")
                self.assertEqual(rep_rw["state"]["resolved_parameters"]["beam_thickness_mm"], 4.0)

                # 9. SSE events stream supports id: framing & Last-Event-ID incremental resume
                st_ev, ctype_ev, ev_body = _http_text(f"{base}/api/events?once=1")
                self.assertEqual(st_ev, 200)
                self.assertIn("text/event-stream", ctype_ev)
                self.assertIn("id: 1\n", ev_body)
                self.assertIn("patch_applied", ev_body)
                self.assertIn("lookdev_updated", ev_body)
                self.assertIn("revision_rewound", ev_body)
                total_events = len(ctx.read_events_lines())
                self.assertGreaterEqual(total_events, 4)

                # Resume from Last-Event-ID = total_events - 1 -> only the final event returned
                st_res, _, res_body = _http_text(f"{base}/api/events?once=1", headers={"Last-Event-ID": str(total_events - 1)})
                self.assertEqual(st_res, 200)
                self.assertIn(f"id: {total_events}\n", res_body)
                self.assertNotIn("id: 1\n", res_body)

                # 10. Path traversal strictly blocked with 403
                st_tr, _, tr_body = _http_text(f"{base}/project/../../AGENTS.md")
                self.assertEqual(st_tr, 403)
                self.assertIn("PATH_TRAVERSAL_BLOCKED", tr_body)
            finally:
                server.shutdown()
                server.server_close()

    def test_workbench_whitelisted_rebuild_and_simulate_hooks_closed_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "bracket"
            shutil.copytree(BRACKET_DIR, proj)

            # Pure-stdlib mock hooks that read parts.json and emit deterministic artifact + review files
            rebuild_script = proj / "_hook_rebuild.py"
            rebuild_script.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "proj = Path(sys.argv[1])\n"
                "parts = json.loads((proj / 'parts.json').read_text(encoding='utf-8'))\n"
                "thick = next(p['value'] for p in parts['parameters'] if p['id'] == 'beam_thickness_mm')\n"
                "(proj / 'rebuilt_thickness.txt').write_text(str(thick), encoding='utf-8')\n"
                "print('REBUILT_MM=' + str(thick))\n",
                encoding="utf-8",
            )
            sim_script = proj / "_hook_sim.py"
            sim_script.write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "proj = Path(sys.argv[1])\n"
                "thick = float((proj / 'rebuilt_thickness.txt').read_text(encoding='utf-8'))\n"
                "verdict = 'PASS' if thick >= 12.0 else 'HARD_VETO'\n"
                "rev = {'review_id': 'hook_fea', 'domain': 'stress_fea', 'verdict': verdict, 'overall_score': 9.0 if verdict == 'PASS' else 1.0, 'criteria_scores': {'fos': 9.0}}\n"
                "(proj / 'fea_engineering_review.json').write_text(json.dumps(rev), encoding='utf-8')\n"
                "print('SIM_VERDICT=' + verdict)\n",
                encoding="utf-8",
            )

            server, _ = bridge_mod.create_workbench_server(
                project_dir=proj,
                viewer_html=VIEWER_HTML,
                port=0,
                auto_blueprint=True,
                rebuild_cmd=[sys.executable, str(rebuild_script), "{project_dir}"],
                simulate_cmd=[sys.executable, str(sim_script), "{project_dir}"],
                hook_timeout_seconds=30,
            )
            host, port = server.server_address
            base = f"http://{host}:{port}"
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                st0, state0 = _http_json(f"{base}/api/state")
                self.assertEqual(st0, 200)
                self.assertTrue(state0["capabilities"]["can_rebuild"])
                self.assertTrue(state0["capabilities"]["can_simulate"])

                # 1. Explicit rebuild + simulate on rev_0000 (4 mm -> HARD_VETO)
                st_rb0, rep_rb0 = _http_json(f"{base}/api/rebuild", method="POST", payload={})
                self.assertEqual(st_rb0, 200, msg=rep_rb0)
                self.assertEqual((proj / "rebuilt_thickness.txt").read_text(encoding="utf-8"), "4.0")

                st_sim0, rep_sim0 = _http_json(f"{base}/api/simulate", method="POST", payload={})
                self.assertEqual(st_sim0, 200, msg=rep_sim0)
                self.assertIn("fea_engineering_review.json", rep_sim0["state"]["artifacts"]["reviews"])
                self.assertEqual(json.loads((proj / "fea_engineering_review.json").read_text(encoding="utf-8"))["verdict"], "HARD_VETO")

                # 2. Patch 4 -> 15 mm with default auto_rebuild=True -> rebuild runs automatically!
                st_p, rep_p = _http_json(
                    f"{base}/api/patch",
                    method="POST",
                    payload={
                        "patches": [{"patch_id": "fea_reinforce", "target_param": "beam_thickness_mm", "operation": "set", "new_value": 15.0, "rationale": "reinforce"}],
                        "reason": "fea_patch",
                    },
                )
                self.assertEqual(st_p, 200, msg=rep_p)
                self.assertTrue(rep_p["rebuild"]["ok"])
                self.assertEqual((proj / "rebuilt_thickness.txt").read_text(encoding="utf-8"), "15.0")

                # 3. Re-simulate -> now PASS
                st_sim1, rep_sim1 = _http_json(f"{base}/api/simulate", method="POST", payload={})
                self.assertEqual(st_sim1, 200, msg=rep_sim1)
                self.assertEqual(json.loads((proj / "fea_engineering_review.json").read_text(encoding="utf-8"))["verdict"], "PASS")

                # 4. Rewind back to rev_0000 -> auto_rebuild rolls 3D artifact back to 4.0 mm!
                st_rw, rep_rw = _http_json(f"{base}/api/rewind", method="POST", payload={"revision_id": "rev_0000"})
                self.assertEqual(st_rw, 200, msg=rep_rw)
                self.assertTrue(rep_rw["rebuild"]["ok"])
                self.assertEqual((proj / "rebuilt_thickness.txt").read_text(encoding="utf-8"), "4.0")
            finally:
                server.shutdown()
                server.server_close()

    def test_build_pages_site_generates_drawings_bracket_glbs_and_valid_fea_reviews(self) -> None:
        pages_mod = _load("bi_pages", REPO_ROOT / "scripts" / "build_pages_site.py")
        rev_val = _load("bi_rev_val", REPO_ROOT / "contracts" / "validators" / "validate_engineering_review.py")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "_site"
            rep = pages_mod.build_pages_site(out, fetch_releases=False, sync_showcase_svg=False)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "styles" / "tokens.css").is_file())
            self.assertTrue((out / "styles" / "workbench.css").is_file())
            self.assertTrue((out / "js" / "app.js").is_file())
            self.assertTrue((out / "js" / "catalog.js").is_file())
            self.assertTrue((out / "js" / "physics_telemetry.js").is_file())
            manifest = json.loads((out / "showcase_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["asset_count"], 7)
            self.assertEqual(len(manifest["assets"]), 7)
            self.assertEqual(len(rep["drawings_built"]), 7)
            for rel_svg in rep["drawings_built"]:
                self.assertIn("<svg", (out / rel_svg).read_text(encoding="utf-8"))
            for glb_info in rep["bracket_glbs"]:
                raw = Path(glb_info["path"]).read_bytes()
                self.assertEqual(raw[:4], b"glTF")
                self.assertGreater(len(raw), 500)
            for rel_rev in rep["reviews_built"]:
                issues, _ = rev_val.validate_engineering_review_data(json.loads((out / rel_rev).read_text(encoding="utf-8")))
                self.assertEqual(issues, [], msg=issues)

    def test_workbench_esm_module_graph_and_legacy_stub_integrity(self) -> None:
        import re

        wb_dir = REPO_ROOT / "workbench"
        js_dir = wb_dir / "js"
        exports_by_file: dict[str, set[str]] = {}
        for jf in sorted(js_dir.glob("*.js")):
            txt = jf.read_text(encoding="utf-8")
            exports_by_file[jf.name] = set(
                re.findall(r"\bexport\s+(?:async\s+)?(?:function|const|let|var|class)\s+([A-Za-z0-9_$]+)", txt)
            )
        self.assertGreaterEqual(len(exports_by_file), 9)

        for jf in sorted(js_dir.glob("*.js")):
            txt = jf.read_text(encoding="utf-8")
            for m in re.finditer(r"import\s*\{([^}]+)\}\s*from\s*'\./([^']+)'", txt, flags=re.DOTALL):
                names_raw, target = m.group(1), m.group(2)
                self.assertIn(target, exports_by_file, msg=f"{jf.name} imports missing module {target}")
                for item in names_raw.split(","):
                    item = item.strip()
                    if not item:
                        continue
                    orig = item.split(" as ")[0].strip()
                    self.assertIn(orig, exports_by_file[target], msg=f"{jf.name} imports '{orig}' not exported by {target}")

        # Verify workbench/index.html references existing local CSS/JS files
        html = (wb_dir / "index.html").read_text(encoding="utf-8")
        for rel in ("styles/tokens.css", "styles/workbench.css", "js/app.js"):
            self.assertIn(f"./{rel}", html)
            self.assertTrue((wb_dir / rel).is_file())


if __name__ == "__main__":
    unittest.main()
