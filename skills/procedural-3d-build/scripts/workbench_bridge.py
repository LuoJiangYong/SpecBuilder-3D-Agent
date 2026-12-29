"""Local Real-Time Engineering Workbench Bridge (WB-2/3) for SpecBuilder-3D-Agent.

Pure Python 3.11+ standard library `ThreadingHTTPServer` bound strictly to `127.0.0.1`.
Exposes contract-governed HTTP JSON + Server-Sent Events (SSE) APIs over a local project:
  - GET  /                    : serves Three.js Interactive Engineering Workbench v4.0
  - GET  /api/state           : current parts.json, ledger.json (loops, revisions, reviewers),
                                resolved parameters/datums & discovered project artifacts
  - GET  /api/events          : live SSE stream tailing `.run_state/events.jsonl` (?once=1 supported)
  - POST /api/patch           : applies parametric design_patches -> creates rev_NNNN -> computes
                                DAG impact -> hot-regenerates blueprints/blueprint.svg
  - POST /api/rewind          : rewinds parts.json to rev_NNNN -> computes DAG impact -> updates SVG
  - POST /api/lock-param      : locks or unlocks a named parameter in parts.json & ledger
  - POST /api/loop            : approves/reopens a Loop gate or sets gate_mode/max_rounds
  - POST /api/reviewer        : enables or disables a decoupled domain reviewer plugin
  - GET  /project/<rel_path>  : sandboxed read-only file server (blocks path traversal with 403)

Zero third-party dependencies. Zero cross-skill references.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import orchestrator_state  # noqa: E402
import render_blueprint_svg  # noqa: E402
import resolve_params  # noqa: E402

DEFAULT_VIEWER_HTML = Path(__file__).resolve().parents[3] / "examples" / "threejs-viewer" / "index.html"


class WorkbenchContext:
    """Thread-safe controller bridging HTTP endpoints to deterministic Skill 1 scripts."""

    def __init__(
        self,
        *,
        project_dir: Path,
        ledger_path: Path | None = None,
        viewer_html: Path | None = None,
        auto_blueprint: bool = True,
    ) -> None:
        self.project_dir = project_dir.resolve()
        self.parts_file = self.project_dir / "parts.json"
        if not self.parts_file.is_file():
            raise FileNotFoundError(f"Missing parts.json in project_dir: {self.project_dir}")

        self.ledger_path = (ledger_path or (self.project_dir / ".run_state" / "ledger.json")).resolve()
        self.viewer_html = (viewer_html or DEFAULT_VIEWER_HTML).resolve()
        self.auto_blueprint = auto_blueprint
        self._lock = threading.RLock()

        if not self.ledger_path.is_file():
            init_rep = orchestrator_state.init_ledger(self.parts_file, self.ledger_path, stage="L1_CONTRACT")
            if not init_rep.get("ok"):
                raise RuntimeError(f"Failed to initialize ledger: {init_rep}")

        if self.auto_blueprint:
            self.regenerate_blueprint()

    def regenerate_blueprint(self) -> dict[str, Any]:
        parts_data = json.loads(self.parts_file.read_text(encoding="utf-8"))
        bp_out = self.project_dir / "blueprints" / "blueprint.svg"
        return render_blueprint_svg.render_blueprint_svg(parts_data, output_svg=bp_out)

    def _discover_artifacts(self) -> dict[str, list[str]]:
        glbs: list[str] = []
        svgs: list[str] = []
        reviews: list[str] = []
        for p in sorted(self.project_dir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(self.project_dir).as_posix()
            if rel.startswith(".run_state/"):
                continue
            suf = p.suffix.lower()
            if suf in {".glb", ".gltf"}:
                glbs.append(rel)
            elif suf == ".svg":
                svgs.append(rel)
            elif suf == ".json" and ("review" in p.name.lower() or "simulation-result" in p.name.lower()):
                reviews.append(rel)
        return {"models": glbs, "drawings": svgs, "reviews": reviews}

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            parts_data = json.loads(self.parts_file.read_text(encoding="utf-8"))
            ledger = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            resolved = resolve_params.resolve_parts_parameters(parts_data)
            return {
                "ok": True,
                "bridge_version": "4.0-wb23",
                "project_id": parts_data.get("project_id", ""),
                "current_revision": ledger.get("current_revision", "rev_0000"),
                "stage": ledger.get("stage", ""),
                "halted": ledger.get("halted", False),
                "parts": parts_data,
                "resolved_parameters": resolved.get("resolved_parameters", {}),
                "resolved_datums": resolved.get("resolved_datums", {}),
                "loops": ledger.get("loops", {}),
                "enabled_reviewers": ledger.get("enabled_reviewers", {}),
                "locked_params": ledger.get("locked_params", []),
                "revisions": ledger.get("revisions", []),
                "artifacts": self._discover_artifacts(),
            }

    def apply_patch(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            patches = payload.get("patches") or payload.get("design_patches")
            if not patches:
                return 400, {"ok": False, "errors": [{"code": "EMPTY_PATCHES", "message": "Provide non-empty 'patches' list"}]}
            rep = orchestrator_state.apply_design_patch(
                self.ledger_path,
                patches_input=patches,
                reason=str(payload.get("reason", "workbench_live_patch")),
                allow_locked_override=bool(payload.get("allow_locked_override", False)),
            )
            if not rep.get("ok"):
                err_codes = {e.get("code") for e in rep.get("errors", [])}
                status = 409 if "PARAM_LOCKED" in err_codes else 400
                return status, rep

            bp_rep = self.regenerate_blueprint() if payload.get("rebuild_blueprint", self.auto_blueprint) else None
            return 200, {
                **rep,
                "blueprint_updated": bool(bp_rep and bp_rep.get("ok")),
                "blueprint_rel": "blueprints/blueprint.svg" if (bp_rep and bp_rep.get("ok")) else None,
                "state": self.get_state(),
            }

    def rewind(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            rev_id = str(payload.get("revision_id", "")).strip()
            if not rev_id:
                return 400, {"ok": False, "errors": [{"code": "MISSING_REVISION_ID", "message": "revision_id is required"}]}
            rep = orchestrator_state.rewind_revision(self.ledger_path, revision_id=rev_id)
            if not rep.get("ok"):
                return 404, rep
            bp_rep = self.regenerate_blueprint() if self.auto_blueprint else None
            return 200, {
                **rep,
                "blueprint_updated": bool(bp_rep and bp_rep.get("ok")),
                "blueprint_rel": "blueprints/blueprint.svg" if (bp_rep and bp_rep.get("ok")) else None,
                "state": self.get_state(),
            }

    def lock_param(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            pid = str(payload.get("param_id", "")).strip()
            locked = bool(payload.get("locked", True))
            if not pid:
                return 400, {"ok": False, "errors": [{"code": "MISSING_PARAM_ID", "message": "param_id is required"}]}
            rep = orchestrator_state.lock_parameter(self.ledger_path, param_id=pid, locked=locked)
            return (200 if rep.get("ok") else 404), {**rep, "state": self.get_state() if rep.get("ok") else None}

    def update_loop(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            lid = str(payload.get("loop_id", "")).strip()
            action = str(payload.get("action", "approve")).strip()
            if action in {"approve", "reopen"}:
                rep = orchestrator_state.approve_gate(
                    self.ledger_path,
                    loop_id=lid,
                    approved=(action == "approve"),
                    note=str(payload.get("note", "")),
                )
            elif action == "set_mode":
                rep = orchestrator_state.set_loop_mode(
                    self.ledger_path,
                    loop_id=lid,
                    gate_mode=str(payload.get("gate_mode", "manual_gate")),
                    max_rounds=int(payload["max_rounds"]) if payload.get("max_rounds") is not None else None,
                )
            else:
                return 400, {"ok": False, "errors": [{"code": "INVALID_ACTION", "message": f"Unsupported loop action '{action}'"}]}
            return (200 if rep.get("ok") else 400), {**rep, "state": self.get_state() if rep.get("ok") else None}

    def toggle_reviewer(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            rid = str(payload.get("reviewer_id", "")).strip()
            if not rid:
                return 400, {"ok": False, "errors": [{"code": "MISSING_REVIEWER_ID", "message": "reviewer_id is required"}]}
            rep = orchestrator_state.toggle_reviewer(self.ledger_path, reviewer_id=rid, enabled=bool(payload.get("enabled", True)))
            return (200 if rep.get("ok") else 400), {**rep, "state": self.get_state() if rep.get("ok") else None}

    def read_events_lines(self) -> list[str]:
        ev_file = self.ledger_path.parent / "events.jsonl"
        if not ev_file.is_file():
            return []
        return [ln.strip() for ln in ev_file.read_text(encoding="utf-8").splitlines() if ln.strip()]


def make_handler(ctx: WorkbenchContext) -> type[BaseHTTPRequestHandler]:
    class WorkbenchHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            raw = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(self, code: int, data: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any] | None:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2 * 1024 * 1024:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path in {"/", "/index.html"}:
                if ctx.viewer_html.is_file():
                    self._send_bytes(200, ctx.viewer_html.read_bytes(), "text/html; charset=utf-8")
                else:
                    self._send_json(404, {"ok": False, "errors": [{"code": "VIEWER_NOT_FOUND", "message": str(ctx.viewer_html)}]})
                return

            if path == "/api/state":
                self._send_json(200, ctx.get_state())
                return

            if path == "/api/events":
                once = qs.get("once", ["0"])[0] == "1"
                lines = ctx.read_events_lines()
                if once:
                    body = "".join(f"data: {ln}\n\n" for ln in lines).encode("utf-8")
                    self._send_bytes(200, body, "text/event-stream; charset=utf-8")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                sent = 0
                try:
                    for _ in range(120):
                        cur = ctx.read_events_lines()
                        while sent < len(cur):
                            self.wfile.write(f"data: {cur[sent]}\n\n".encode("utf-8"))
                            self.wfile.flush()
                            sent += 1
                        time.sleep(0.5)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                return

            if path.startswith("/project/"):
                raw_rel = urllib.parse.unquote(path[len("/project/") :])
                if ".." in raw_rel.replace("\\", "/").split("/"):
                    self._send_json(403, {"ok": False, "errors": [{"code": "PATH_TRAVERSAL_BLOCKED", "message": "Path traversal forbidden"}]})
                    return
                target = (ctx.project_dir / raw_rel).resolve()
                try:
                    target.relative_to(ctx.project_dir)
                except ValueError:
                    self._send_json(403, {"ok": False, "errors": [{"code": "PATH_TRAVERSAL_BLOCKED", "message": "Path escapes project root"}]})
                    return
                if not target.is_file():
                    self._send_json(404, {"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "path": raw_rel}]})
                    return
                ctype, _ = mimetypes.guess_type(target.name)
                if target.suffix.lower() == ".glb":
                    ctype = "model/gltf-binary"
                elif target.suffix.lower() == ".svg":
                    ctype = "image/svg+xml; charset=utf-8"
                self._send_bytes(200, target.read_bytes(), ctype or "application/octet-stream")
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "errors": [{"code": "NOT_FOUND", "path": path}]})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"ok": False, "errors": [{"code": "INVALID_JSON", "message": "Expected JSON object body"}]})
                return

            if path == "/api/patch":
                code, rep = ctx.apply_patch(body)
                self._send_json(code, rep)
            elif path == "/api/rewind":
                code, rep = ctx.rewind(body)
                self._send_json(code, rep)
            elif path == "/api/lock-param":
                code, rep = ctx.lock_param(body)
                self._send_json(code, rep)
            elif path == "/api/loop":
                code, rep = ctx.update_loop(body)
                self._send_json(code, rep)
            elif path == "/api/reviewer":
                code, rep = ctx.toggle_reviewer(body)
                self._send_json(code, rep)
            else:
                self._send_json(404, {"ok": False, "errors": [{"code": "NOT_FOUND", "path": path}]})

    return WorkbenchHandler


def create_workbench_server(
    *,
    project_dir: Path,
    ledger_path: Path | None = None,
    viewer_html: Path | None = None,
    port: int = 8765,
    auto_blueprint: bool = True,
) -> tuple[ThreadingHTTPServer, WorkbenchContext]:
    """Create a loopback-only (127.0.0.1) WB-2/3 HTTP server ready for serve_forever()."""
    ctx = WorkbenchContext(
        project_dir=project_dir,
        ledger_path=ledger_path,
        viewer_html=viewer_html,
        auto_blueprint=auto_blueprint,
    )
    server = ThreadingHTTPServer(("127.0.0.1", int(port)), make_handler(ctx))
    return server, ctx


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start local 127.0.0.1 WB-2/3 Real-Time Engineering Workbench Bridge.")
    parser.add_argument("--project-dir", type=Path, required=True, help="Project directory containing parts.json")
    parser.add_argument("--ledger", type=Path, default=None, help="Optional orchestrator ledger path")
    parser.add_argument("--viewer-html", type=Path, default=None, help="Optional viewer index.html path")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port (default 8765; 0 for ephemeral)")
    parser.add_argument("--no-auto-blueprint", action="store_true")
    args = parser.parse_args(argv)

    server, ctx = create_workbench_server(
        project_dir=args.project_dir,
        ledger_path=args.ledger,
        viewer_html=args.viewer_html,
        port=args.port,
        auto_blueprint=not args.no_auto_blueprint,
    )
    host, actual_port = server.server_address
    print(
        json.dumps(
            {
                "ok": True,
                "url": f"http://{host}:{actual_port}/?bridge=1",
                "project_dir": str(ctx.project_dir),
                "ledger_path": str(ctx.ledger_path),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
