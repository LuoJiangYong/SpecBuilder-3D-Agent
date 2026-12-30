"""Local Real-Time Engineering Workbench Bridge (WB-2/3) for SpecBuilder-3D-Agent.

Pure Python 3.11+ standard library `ThreadingHTTPServer` bound strictly to `127.0.0.1`.
Exposes contract-governed HTTP JSON + Server-Sent Events (SSE) APIs over a local project:
  - GET  /                    : serves Three.js Interactive Engineering Workbench v4.1
  - GET  /api/state           : current parts.json, ledger.json (loops, revisions, reviewers),
                                resolved parameters/datums, lookdev state, hook capabilities & artifacts
  - GET  /api/events          : live SSE stream tailing `.run_state/events.jsonl`
                                (supports Last-Event-ID / ?since=N resume, keepalive heartbeats & ?once=1)
  - POST /api/patch           : applies parametric design_patches -> creates rev_NNNN -> computes
                                DAG impact -> hot-regenerates blueprints/blueprint.svg -> optional rebuild hook
  - POST /api/rewind          : rewinds parts.json to rev_NNNN -> updates SVG -> optional rebuild hook
  - POST /api/rebuild         : triggers server-whitelisted 3D/2D rebuild hook (single-flight + timeout guard)
  - POST /api/simulate        : triggers server-whitelisted physics/FEA simulation hook (zero cross-skill import)
  - POST /api/lookdev         : persists validated lighting & surface micro-texture presets in `.run_state/lookdev.json`
  - POST /api/lock-param      : locks or unlocks a named parameter in parts.json & ledger
  - POST /api/loop            : approves/reopens a Loop gate or sets gate_mode/max_rounds
  - POST /api/reviewer        : enables or disables a decoupled domain reviewer plugin
  - GET  /project/<rel_path>  : sandboxed read-only file server (blocks path traversal with 403)

Security guarantees:
  - Loopback-only (`127.0.0.1`) binding.
  - Rebuild & simulation commands are NEVER accepted from HTTP requests (server-side whitelist only).
  - Strict single-flight job lock & hard subprocess timeout teardown.
  - Zero third-party dependencies. Zero cross-skill references.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import mimetypes
import os
import shlex
import subprocess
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

DEFAULT_VIEWER_HTML = Path(__file__).resolve().parents[3] / "workbench" / "index.html"

UNTRUSTED_CMD_KEYS = {"cmd", "command", "rebuild_cmd", "simulate_cmd", "shell", "exec"}

DEFAULT_LOOKDEV: dict[str, Any] = {
    "lighting_preset": "studio_soft",
    "exposure": 1.08,
    "key_azimuth_deg": 42.0,
    "key_elevation_deg": 52.0,
    "key_intensity": 2.35,
    "rim_intensity": 0.85,
    "fill_intensity": 0.72,
    "env_intensity": 1.0,
    "shadow_opacity": 0.22,
    "texture_mode": "clean",
    "bump_strength": 0.25,
    "texture_scale": 2.0,
    "roughness_offset": 0.0,
    "metalness_offset": 0.0,
    "clearcoat": 0.0,
    "edge_creases": False,
}

ALLOWED_LIGHTING_PRESETS = {"studio_soft", "high_key_cad", "dramatic_rim", "warm_foundry", "night_lab"}
ALLOWED_TEXTURE_MODES = {"clean", "brushed_metal", "cast_sandblast", "machined_carbon", "weathered"}


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_hook_argv(cmd: str | list[str] | None) -> list[str] | None:
    if cmd is None:
        return None
    if isinstance(cmd, list):
        cleaned = [str(tok) for tok in cmd if str(tok)]
        return cleaned or None
    text = str(cmd).strip()
    if not text:
        return None
    tokens = shlex.split(text, posix=(os.name != "nt"))
    out: list[str] = []
    for tok in tokens:
        if len(tok) >= 2 and ((tok[0] == '"' and tok[-1] == '"') or (tok[0] == "'" and tok[-1] == "'")):
            out.append(tok[1:-1])
        else:
            out.append(tok)
    return out or None


def _expand_hook_argv(template_argv: list[str], vars_map: dict[str, str]) -> list[str]:
    expanded: list[str] = []
    for tok in template_argv:
        cur = tok
        for k, v in vars_map.items():
            cur = cur.replace("{" + k + "}", v)
        expanded.append(cur)
    return expanded


def _sanitize_lookdev(raw: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    if isinstance(raw.get("lighting_preset"), str) and raw["lighting_preset"] in ALLOWED_LIGHTING_PRESETS:
        out["lighting_preset"] = raw["lighting_preset"]
    if isinstance(raw.get("texture_mode"), str) and raw["texture_mode"] in ALLOWED_TEXTURE_MODES:
        out["texture_mode"] = raw["texture_mode"]
    if "edge_creases" in raw:
        out["edge_creases"] = bool(raw["edge_creases"])
    float_bounds: dict[str, tuple[float, float]] = {
        "exposure": (0.3, 2.5),
        "key_azimuth_deg": (0.0, 360.0),
        "key_elevation_deg": (5.0, 88.0),
        "key_intensity": (0.0, 5.0),
        "rim_intensity": (0.0, 3.5),
        "fill_intensity": (0.0, 3.0),
        "env_intensity": (0.0, 3.0),
        "shadow_opacity": (0.0, 0.8),
        "bump_strength": (0.0, 1.0),
        "texture_scale": (0.25, 12.0),
        "roughness_offset": (-0.6, 0.6),
        "metalness_offset": (-0.6, 0.6),
        "clearcoat": (0.0, 1.0),
    }
    for key, (lo, hi) in float_bounds.items():
        if key in raw and isinstance(raw[key], (int, float)) and not isinstance(raw[key], bool):
            out[key] = round(max(lo, min(hi, float(raw[key]))), 4)
    return out


class WorkbenchContext:
    """Thread-safe controller bridging HTTP endpoints to deterministic Skill 1 scripts & whitelisted hooks."""

    def __init__(
        self,
        *,
        project_dir: Path,
        ledger_path: Path | None = None,
        viewer_html: Path | None = None,
        auto_blueprint: bool = True,
        rebuild_cmd: str | list[str] | None = None,
        simulate_cmd: str | list[str] | None = None,
        hook_timeout_seconds: int = 180,
    ) -> None:
        self.project_dir = project_dir.resolve()
        self.parts_file = self.project_dir / "parts.json"
        if not self.parts_file.is_file():
            raise FileNotFoundError(f"Missing parts.json in project_dir: {self.project_dir}")

        self.ledger_path = (ledger_path or (self.project_dir / ".run_state" / "ledger.json")).resolve()
        self.lookdev_path = self.ledger_path.parent / "lookdev.json"
        self.viewer_html = (viewer_html or DEFAULT_VIEWER_HTML).resolve()
        self.auto_blueprint = auto_blueprint
        self.rebuild_argv = _parse_hook_argv(rebuild_cmd)
        self.simulate_argv = _parse_hook_argv(simulate_cmd)
        self.hook_timeout_seconds = max(5, int(hook_timeout_seconds))

        self._lock = threading.RLock()
        self._job_lock = threading.Lock()
        self._active_job: dict[str, Any] | None = None
        self._last_job: dict[str, Any] | None = None
        self.shutdown_event = threading.Event()

        if not self.ledger_path.is_file():
            init_rep = orchestrator_state.init_ledger(self.parts_file, self.ledger_path, stage="L1_CONTRACT")
            if not init_rep.get("ok"):
                raise RuntimeError(f"Failed to initialize ledger: {init_rep}")

        if not self.lookdev_path.is_file():
            self.lookdev_path.parent.mkdir(parents=True, exist_ok=True)
            self.lookdev_path.write_text(json.dumps(DEFAULT_LOOKDEV, indent=2) + "\n", encoding="utf-8")

        if self.auto_blueprint:
            self.regenerate_blueprint()

    def _append_event(self, event_name: str, detail: dict[str, Any]) -> None:
        ev_file = self.ledger_path.parent / "events.jsonl"
        ev_file.parent.mkdir(parents=True, exist_ok=True)
        record = {"ts": _utc_now(), "event": event_name, **detail}
        with self._lock:
            with ev_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _check_no_untrusted_cmd(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]] | None:
        bad = sorted(k for k in payload.keys() if str(k).lower() in UNTRUSTED_CMD_KEYS)
        if bad:
            return 400, {
                "ok": False,
                "errors": [
                    {
                        "code": "UNTRUSTED_COMMAND_REJECTED",
                        "message": f"Client-supplied command fields are forbidden for security: {bad}",
                    }
                ],
            }
        return None

    def regenerate_blueprint(self) -> dict[str, Any]:
        parts_data = json.loads(self.parts_file.read_text(encoding="utf-8"))
        bp_out = self.project_dir / "blueprints" / "blueprint.svg"
        return render_blueprint_svg.render_blueprint_svg(parts_data, output_svg=bp_out)

    def _discover_artifacts(self) -> tuple[dict[str, list[str]], dict[str, int]]:
        glbs: list[str] = []
        svgs: list[str] = []
        reviews: list[str] = []
        mtimes: dict[str, int] = {}
        for p in sorted(self.project_dir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(self.project_dir).as_posix()
            if rel.startswith(".run_state/") or p.name.startswith("._tmp_"):
                continue
            suf = p.suffix.lower()
            mt = int(p.stat().st_mtime * 1000)
            if suf in {".glb", ".gltf"}:
                glbs.append(rel)
                mtimes[rel] = mt
            elif suf == ".svg":
                svgs.append(rel)
                mtimes[rel] = mt
            elif suf == ".json" and ("review" in p.name.lower() or "simulation-result" in p.name.lower()):
                reviews.append(rel)
                mtimes[rel] = mt
        # Prefer engineering_review over simulation_result for primary review slot
        reviews.sort(key=lambda r: (0 if "review" in Path(r).name.lower() else 1, r))
        return {"models": glbs, "drawings": svgs, "reviews": reviews}, mtimes

    def _load_lookdev(self) -> dict[str, Any]:
        try:
            if self.lookdev_path.is_file():
                raw = json.loads(self.lookdev_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return _sanitize_lookdev(raw, DEFAULT_LOOKDEV)
        except (OSError, json.JSONDecodeError):
            pass
        return dict(DEFAULT_LOOKDEV)

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            parts_data = json.loads(self.parts_file.read_text(encoding="utf-8"))
            ledger = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            resolved = resolve_params.resolve_parts_parameters(parts_data)
            artifacts, mtimes = self._discover_artifacts()
            return {
                "ok": True,
                "bridge_version": "4.1-wb3",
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
                "artifacts": artifacts,
                "artifact_mtimes": mtimes,
                "lookdev": self._load_lookdev(),
                "capabilities": {
                    "can_rebuild": self.rebuild_argv is not None,
                    "can_simulate": self.simulate_argv is not None,
                    "hook_timeout_seconds": self.hook_timeout_seconds,
                },
                "job_status": {
                    "busy": self._active_job is not None,
                    "active_job": self._active_job,
                    "last_job": self._last_job,
                },
            }

    def _execute_hook(self, *, kind: str, trigger: str, async_mode: bool = False) -> tuple[int, dict[str, Any]]:
        template_argv = self.rebuild_argv if kind == "rebuild" else self.simulate_argv
        if template_argv is None:
            return 400, {
                "ok": False,
                "errors": [
                    {
                        "code": "HOOK_NOT_CONFIGURED",
                        "message": f"Server was started without --{kind}-cmd whitelist hook.",
                    }
                ],
            }

        if not self._job_lock.acquire(blocking=False):
            return 409, {
                "ok": False,
                "errors": [
                    {
                        "code": "JOB_ALREADY_RUNNING",
                        "message": f"Another workbench job is currently running: {self._active_job}",
                    }
                ],
            }

        with self._lock:
            ledger = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            rev_id = str(ledger.get("current_revision", "rev_0000"))

        job_id = f"{kind}_{rev_id}_{int(time.time() * 1000)}"
        job_meta = {
            "job_id": job_id,
            "kind": kind,
            "trigger": trigger,
            "revision_id": rev_id,
            "started_at": _utc_now(),
        }
        self._active_job = job_meta
        self._append_event(f"{kind}_started", job_meta)

        vars_map = {
            "project_dir": str(self.project_dir),
            "parts_json": str(self.parts_file),
            "revision_id": rev_id,
            "ledger_path": str(self.ledger_path),
        }
        argv = _expand_hook_argv(template_argv, vars_map)
        env = dict(os.environ)
        env.update(
            {
                "SPECBUILDER_PROJECT_DIR": str(self.project_dir),
                "SPECBUILDER_PARTS_JSON": str(self.parts_file),
                "SPECBUILDER_REVISION_ID": rev_id,
                "SPECBUILDER_LEDGER_PATH": str(self.ledger_path),
            }
        )

        def _run_job() -> dict[str, Any]:
            t0 = time.monotonic()
            ok = False
            rc = -1
            stdout_tail = ""
            stderr_tail = ""
            timed_out = False
            try:
                proc = subprocess.run(
                    argv,
                    cwd=str(self.project_dir),
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=self.hook_timeout_seconds,
                    shell=False,
                    check=False,
                )
                rc = int(proc.returncode)
                stdout_tail = (proc.stdout or "")[-1200:]
                stderr_tail = (proc.stderr or "")[-1200:]
                ok = rc == 0
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                stderr_tail = f"Hook timed out after {self.hook_timeout_seconds}s and was terminated (auto_teardown)."
                if exc.stderr:
                    stderr_tail += "\n" + str(exc.stderr)[-600:]
            except OSError as exc:
                stderr_tail = f"Failed to spawn hook process: {exc}"

            elapsed = round(time.monotonic() - t0, 3)
            if ok and kind == "rebuild" and self.auto_blueprint:
                try:
                    self.regenerate_blueprint()
                except Exception:
                    pass

            summary = {
                "ok": ok,
                "job_id": job_id,
                "kind": kind,
                "trigger": trigger,
                "revision_id": rev_id,
                "returncode": rc,
                "timed_out": timed_out,
                "elapsed_seconds": elapsed,
                "finished_at": _utc_now(),
                "stdout_tail": stdout_tail,
                "stderr_tail": stderr_tail,
            }
            self._last_job = summary
            self._active_job = None
            self._job_lock.release()
            self._append_event(f"{kind}_completed" if ok else f"{kind}_failed", summary)
            return summary

        if async_mode:
            threading.Thread(target=_run_job, daemon=True).start()
            return 202, {
                "ok": True,
                "queued": True,
                "job": job_meta,
                "state": self.get_state(),
            }

        summary = _run_job()
        return (200 if summary["ok"] else 500), {
            "ok": summary["ok"],
            "job": summary,
            "state": self.get_state(),
        }

    def trigger_rebuild(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        guard = self._check_no_untrusted_cmd(payload)
        if guard is not None:
            return guard
        return self._execute_hook(
            kind="rebuild",
            trigger=str(payload.get("trigger", "manual_api")),
            async_mode=bool(payload.get("async", False)),
        )

    def trigger_simulate(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        guard = self._check_no_untrusted_cmd(payload)
        if guard is not None:
            return guard
        return self._execute_hook(
            kind="simulate",
            trigger=str(payload.get("trigger", "manual_api")),
            async_mode=bool(payload.get("async", False)),
        )

    def update_lookdev(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            cur = self._load_lookdev()
            if payload.get("reset"):
                updated = dict(DEFAULT_LOOKDEV)
            else:
                updated = _sanitize_lookdev(payload, cur)
            self.lookdev_path.parent.mkdir(parents=True, exist_ok=True)
            self.lookdev_path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
        self._append_event("lookdev_updated", {"lookdev": updated})
        return 200, {"ok": True, "lookdev": updated, "state": self.get_state()}

    def apply_patch(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        guard = self._check_no_untrusted_cmd(payload)
        if guard is not None:
            return guard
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

        rebuild_info: dict[str, Any] | None = None
        wants_rebuild = bool(payload.get("auto_rebuild", self.rebuild_argv is not None))
        if wants_rebuild and self.rebuild_argv is not None:
            rb_code, rb_rep = self._execute_hook(
                kind="rebuild",
                trigger=f"patch:{rep.get('revision_id', '')}",
                async_mode=bool(payload.get("async_rebuild", False)),
            )
            rebuild_info = {"status": rb_code, **{k: v for k, v in rb_rep.items() if k != "state"}}

        return 200, {
            **rep,
            "blueprint_updated": bool(bp_rep and bp_rep.get("ok")),
            "blueprint_rel": "blueprints/blueprint.svg" if (bp_rep and bp_rep.get("ok")) else None,
            "rebuild": rebuild_info,
            "state": self.get_state(),
        }

    def rewind(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        guard = self._check_no_untrusted_cmd(payload)
        if guard is not None:
            return guard
        with self._lock:
            rev_id = str(payload.get("revision_id", "")).strip()
            if not rev_id:
                return 400, {"ok": False, "errors": [{"code": "MISSING_REVISION_ID", "message": "revision_id is required"}]}
            rep = orchestrator_state.rewind_revision(self.ledger_path, revision_id=rev_id)
            if not rep.get("ok"):
                return 404, rep
            bp_rep = self.regenerate_blueprint() if self.auto_blueprint else None

        rebuild_info: dict[str, Any] | None = None
        wants_rebuild = bool(payload.get("auto_rebuild", self.rebuild_argv is not None))
        if wants_rebuild and self.rebuild_argv is not None:
            rb_code, rb_rep = self._execute_hook(
                kind="rebuild",
                trigger=f"rewind:{rev_id}",
                async_mode=bool(payload.get("async_rebuild", False)),
            )
            rebuild_info = {"status": rb_code, **{k: v for k, v in rb_rep.items() if k != "state"}}

        return 200, {
            **rep,
            "blueprint_updated": bool(bp_rep and bp_rep.get("ok")),
            "blueprint_rel": "blueprints/blueprint.svg" if (bp_rep and bp_rep.get("ok")) else None,
            "rebuild": rebuild_info,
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


class WorkbenchHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], handler_cls: type[BaseHTTPRequestHandler], ctx: WorkbenchContext) -> None:
        self.ctx = ctx
        super().__init__(server_address, handler_cls)

    def shutdown(self) -> None:
        self.ctx.shutdown_event.set()
        super().shutdown()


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

            if path.startswith(("/styles/", "/js/")):
                raw_rel = urllib.parse.unquote(path.lstrip("/"))
                if ".." in raw_rel.replace("\\", "/").split("/"):
                    self._send_json(403, {"ok": False, "errors": [{"code": "PATH_TRAVERSAL_BLOCKED", "message": "Path traversal forbidden"}]})
                    return
                viewer_root = ctx.viewer_html.parent.resolve()
                target = (viewer_root / raw_rel).resolve()
                try:
                    target.relative_to(viewer_root)
                except ValueError:
                    self._send_json(403, {"ok": False, "errors": [{"code": "PATH_TRAVERSAL_BLOCKED", "message": "Path escapes workbench root"}]})
                    return
                if not target.is_file():
                    self._send_json(404, {"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "path": raw_rel}]})
                    return
                ext = target.suffix.lower()
                if ext == ".css":
                    ctype = "text/css; charset=utf-8"
                elif ext in {".js", ".mjs"}:
                    ctype = "application/javascript; charset=utf-8"
                elif ext == ".json":
                    ctype = "application/json; charset=utf-8"
                else:
                    ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                self._send_bytes(200, target.read_bytes(), ctype)
                return

            if path == "/api/state":
                self._send_json(200, ctx.get_state())
                return

            if path == "/api/events":
                once = qs.get("once", ["0"])[0] == "1"
                since_raw = qs.get("since", [None])[0] or self.headers.get("Last-Event-ID")
                try:
                    start_idx = max(0, int(since_raw)) if since_raw is not None else 0
                except ValueError:
                    start_idx = 0

                lines = ctx.read_events_lines()
                if once:
                    chunks = [f"id: {i + 1}\ndata: {ln}\n\n" for i, ln in enumerate(lines) if i >= start_idx]
                    body = "".join(chunks).encode("utf-8")
                    self._send_bytes(200, body, "text/event-stream; charset=utf-8")
                    return

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                # When connecting fresh without Last-Event-ID, tail from current end so reconnects don't replay stale history
                sent = start_idx if since_raw is not None else len(lines)
                last_ping = time.monotonic()
                try:
                    self.wfile.write(f"retry: 2000\n: connected last_id={sent}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while not ctx.shutdown_event.is_set():
                        cur = ctx.read_events_lines()
                        if sent < len(cur):
                            while sent < len(cur):
                                self.wfile.write(f"id: {sent + 1}\ndata: {cur[sent]}\n\n".encode("utf-8"))
                                sent += 1
                            self.wfile.flush()
                            last_ping = time.monotonic()
                        elif time.monotonic() - last_ping >= 10.0:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                            last_ping = time.monotonic()
                        ctx.shutdown_event.wait(0.35)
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
            elif path == "/api/rebuild":
                code, rep = ctx.trigger_rebuild(body)
                self._send_json(code, rep)
            elif path == "/api/simulate":
                code, rep = ctx.trigger_simulate(body)
                self._send_json(code, rep)
            elif path == "/api/lookdev":
                code, rep = ctx.update_lookdev(body)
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
    rebuild_cmd: str | list[str] | None = None,
    simulate_cmd: str | list[str] | None = None,
    hook_timeout_seconds: int = 180,
) -> tuple[WorkbenchHTTPServer, WorkbenchContext]:
    """Create a loopback-only (127.0.0.1) WB-2/3 HTTP server ready for serve_forever()."""
    ctx = WorkbenchContext(
        project_dir=project_dir,
        ledger_path=ledger_path,
        viewer_html=viewer_html,
        auto_blueprint=auto_blueprint,
        rebuild_cmd=rebuild_cmd,
        simulate_cmd=simulate_cmd,
        hook_timeout_seconds=hook_timeout_seconds,
    )
    server = WorkbenchHTTPServer(("127.0.0.1", int(port)), make_handler(ctx), ctx)
    return server, ctx


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start local 127.0.0.1 WB-2/3 Real-Time Engineering Workbench Bridge.")
    parser.add_argument("--project-dir", type=Path, required=True, help="Project directory containing parts.json")
    parser.add_argument("--ledger", type=Path, default=None, help="Optional orchestrator ledger path")
    parser.add_argument("--viewer-html", type=Path, default=None, help="Optional viewer index.html path")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port (default 8765; 0 for ephemeral)")
    parser.add_argument("--no-auto-blueprint", action="store_true")
    parser.add_argument(
        "--rebuild-cmd",
        type=str,
        default=None,
        help="Optional server-whitelisted command run on /api/rebuild and auto-rebuild after patch/rewind "
        "(supports {project_dir}, {parts_json}, {revision_id}).",
    )
    parser.add_argument(
        "--simulate-cmd",
        type=str,
        default=None,
        help="Optional server-whitelisted physics/FEA simulation command run on /api/simulate "
        "(supports {project_dir}, {parts_json}, {revision_id}).",
    )
    parser.add_argument("--hook-timeout", type=int, default=180, help="Hard timeout in seconds for rebuild/simulate hooks")
    args = parser.parse_args(argv)

    server, ctx = create_workbench_server(
        project_dir=args.project_dir,
        ledger_path=args.ledger,
        viewer_html=args.viewer_html,
        port=args.port,
        auto_blueprint=not args.no_auto_blueprint,
        rebuild_cmd=args.rebuild_cmd,
        simulate_cmd=args.simulate_cmd,
        hook_timeout_seconds=args.hook_timeout,
    )
    host, actual_port = server.server_address
    print(
        json.dumps(
            {
                "ok": True,
                "url": f"http://{host}:{actual_port}/?bridge=1",
                "project_dir": str(ctx.project_dir),
                "ledger_path": str(ctx.ledger_path),
                "capabilities": {
                    "can_rebuild": ctx.rebuild_argv is not None,
                    "can_simulate": ctx.simulate_argv is not None,
                    "hook_timeout_seconds": ctx.hook_timeout_seconds,
                },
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
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
