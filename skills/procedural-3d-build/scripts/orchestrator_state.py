"""Deterministic multi-agent orchestrator state machine, circuit breaker, write fence,
and role context-envelope builder for SpecBuilder-3D-Agent (Skill 1).

Enforces AGENTS.md Axioms 3 & 4 mechanically instead of relying on LLM self-discipline:
  1. Run Ledger & Hard Circuit Breaker: tracks every subagent call & blind review round
     against `parts.json -> quality_gates` (`max_subagent_calls`, `max_blind_rounds`).
  2. DAG Build Waves: computes deterministic parallel execution waves across sections.
  3. Builder Write Fence: SHA256-snapshots the project before a Builder runs and rejects
     any out-of-scope file edits outside the Builder's assigned `section.script_file`.
  4. Context Envelope Isolation: copies only role-permitted inputs into a clean directory
     (e.g. Blind Judges never receive `.py` build scripts or answer keys).
  5. Anti-Oscillation & Stagnation Detector: flags repeated opposite edits on the same
     `part_id` or two consecutive non-improving blind review rounds.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_ROLES = {"lead", "parts_inspector", "drawing_auditor", "builder", "blind_judge", "reviewer"}
VALID_STAGES = (
    "STAGE0",
    "L1_CONTRACT",
    "DRAWING_AUDIT",
    "BUILD_WAVE",
    "L2_GATE",
    "L2_5_RENDER_QA",
    "L3_BLIND",
    "SIMULATION",
    "LOOKDEV",
    "PACK",
    "DONE",
    "HALTED",
)
VALID_LOOP_IDS = (
    "L0_VISUAL_LOCK",
    "L1_BLUEPRINT",
    "L2_MODEL_DRAWING",
    "L3_SIM_REVISE",
    "L4_LOOKDEV_RENDER",
)
VALID_GATE_MODES = {"manual_gate", "auto_until_pass", "skip"}
DEFAULT_LOOP_CONFIG: dict[str, dict[str, Any]] = {
    "L0_VISUAL_LOCK": {"gate_mode": "manual_gate", "max_rounds": 3, "approved": False, "rounds_completed": 0, "status": "pending"},
    "L1_BLUEPRINT": {"gate_mode": "manual_gate", "max_rounds": 3, "approved": False, "rounds_completed": 0, "status": "pending"},
    "L2_MODEL_DRAWING": {"gate_mode": "auto_until_pass", "max_rounds": 3, "approved": False, "rounds_completed": 0, "status": "pending"},
    "L3_SIM_REVISE": {"gate_mode": "skip", "max_rounds": 3, "approved": False, "rounds_completed": 0, "status": "pending"},
    "L4_LOOKDEV_RENDER": {"gate_mode": "manual_gate", "max_rounds": 3, "approved": False, "rounds_completed": 0, "status": "pending"},
}
DEFAULT_REVIEWERS = [
    "concept_art",
    "cross_view",
    "blueprint_cad",
    "geometry",
    "contour",
    "physics",
    "material",
    "lighting",
    "stress_fea",
    "render_pipeline",
]
SNAPSHOT_SKIP_DIRS = {
    "__pycache__",
    ".git",
    ".run_state",
    ".pytest_cache",
    "renders",
    "previews",
    "review",
    "blueprints",
    "concepts",
    "views",
    "refs",
    "tmp",
    "out",
    "dist",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append_event(ledger_path: Path, event_type: str, payload: dict[str, Any]) -> None:
    """Append a structured JSON line to sibling events.jsonl for audit & live workbench SSE."""
    events_path = ledger_path.parent / "events.jsonl"
    events_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": _utc_now(), "event": event_type, **payload}
    with events_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _load_sibling_script(module_name: str, filename: str) -> Any:
    import importlib.util

    script_path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(module_name, str(script_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load sibling script: {script_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_project_files(project_dir: Path) -> dict[str, str]:
    """Return a deterministic relative-posix-path -> sha256 map of tracked project files."""
    project_dir = project_dir.resolve()
    snap: dict[str, str] = {}
    for p in sorted(project_dir.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(project_dir).parts
        if any(part in SNAPSHOT_SKIP_DIRS or part.startswith(".") for part in rel_parts):
            continue
        snap[p.relative_to(project_dir).as_posix()] = _sha256_file(p)
    return snap


def compute_section_build_waves(parts_data: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """Group sections into deterministic parallel topological build waves from part depends_on."""
    part_to_sec: dict[str, str] = {}
    sec_info: dict[str, dict[str, Any]] = {}
    for sec in parts_data.get("sections", []):
        sid = sec["id"]
        sec_info[sid] = {
            "section_id": sid,
            "script_file": sec.get("script_file", ""),
            "part_ids": [p["id"] for p in sec.get("parts", [])],
        }
        for p in sec.get("parts", []):
            part_to_sec[p["id"]] = sid

    sec_deps: dict[str, set[str]] = {sid: set() for sid in sec_info}
    sec_rev: dict[str, set[str]] = {sid: set() for sid in sec_info}
    for sec in parts_data.get("sections", []):
        sid = sec["id"]
        for p in sec.get("parts", []):
            for dep in p.get("depends_on", []):
                dep_sec = part_to_sec.get(dep)
                if dep_sec and dep_sec != sid:
                    sec_deps[sid].add(dep_sec)
                    sec_rev[dep_sec].add(sid)

    indeg = {sid: len(deps) for sid, deps in sec_deps.items()}
    waves: list[list[dict[str, Any]]] = []
    remaining = set(sec_info.keys())

    while remaining:
        ready = sorted(sid for sid in remaining if indeg[sid] == 0)
        if not ready:
            # Fallback if a section-level cross-cycle exists (part DAG is still acyclic)
            ready = [sorted(remaining)[0]]
        waves.append([sec_info[sid] for sid in ready])
        for sid in ready:
            remaining.remove(sid)
            for nxt in sec_rev[sid]:
                indeg[nxt] = max(0, indeg[nxt] - 1)
    return waves


def compute_parallel_build_wave(parts_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute contract-isolated parallel build slots (all sections with distinct script_files).

    Unlike physical load-path `depends_on` (used by topological `build_waves`), once `parts.json`
    and `interfaces` are frozen, sections with disjoint `script_file` ownership can execute
    concurrently under multi-slot write fences.
    """
    seen_scripts: set[str] = set()
    slots: list[dict[str, Any]] = []
    for sec in parts_data.get("sections", []):
        sfile = Path(sec.get("script_file", "")).as_posix()
        slots.append(
            {
                "section_id": sec["id"],
                "script_file": sfile,
                "part_ids": [p["id"] for p in sec.get("parts", [])],
                "parallel_safe": bool(sfile) and sfile not in seen_scripts,
            }
        )
        if sfile:
            seen_scripts.add(sfile)
    return slots


def init_ledger(
    parts_file: Path,
    ledger_path: Path,
    *,
    stage: str = "L1_CONTRACT",
    loops_override: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Initialize a deterministic orchestration ledger from parts.json quality_gates."""
    parts_file = parts_file.resolve()
    if not parts_file.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_FILE_NOT_FOUND", "message": f"Missing {parts_file}"}]}

    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    qg = parts_data.get("quality_gates", {})
    max_rounds = int(qg.get("max_blind_rounds", 3))
    max_calls = int(qg.get("max_subagent_calls", 24))

    waves = compute_section_build_waves(parts_data)
    parallel_wave = compute_parallel_build_wave(parts_data)

    loops: dict[str, dict[str, Any]] = {}
    for lid in VALID_LOOP_IDS:
        cfg = dict(DEFAULT_LOOP_CONFIG[lid])
        cfg["max_rounds"] = max_rounds
        if loops_override and lid in loops_override:
            cfg.update(loops_override[lid])
        loops[lid] = cfg

    locked_params = sorted(
        p["id"] for p in parts_data.get("parameters", []) if isinstance(p, dict) and p.get("locked", False)
    )

    # Save initial rev_0000 baseline snapshot for deterministic rewind
    rev_dir = ledger_path.parent / "revisions" / "rev_0000"
    rev_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(parts_file, rev_dir / "parts.json")

    ledger: dict[str, Any] = {
        "schema_version": "1.1.0",
        "project_id": parts_data.get("project_id", ""),
        "parts_file": str(parts_file),
        "created_at": _utc_now(),
        "stage": stage if stage in VALID_STAGES else "L1_CONTRACT",
        "halted": False,
        "halt_reason": None,
        "limits": {
            "max_blind_rounds": max_rounds,
            "max_subagent_calls": max_calls,
        },
        "counters": {
            "subagent_calls": 0,
            "blind_rounds_completed": 0,
            "calls_by_role": {r: 0 for r in sorted(VALID_ROLES)},
        },
        "loops": loops,
        "enabled_reviewers": {r: True for r in DEFAULT_REVIEWERS},
        "locked_params": locked_params,
        "current_revision": "rev_0000",
        "revisions": [
            {
                "revision_id": "rev_0000",
                "timestamp": _utc_now(),
                "reason": "initial_parts_contract",
                "parts_snapshot": "revisions/rev_0000/parts.json",
                "changed_params": [],
                "impacted_sections": [],
            }
        ],
        "build_waves": waves,
        "parallel_build_wave": parallel_wave,
        "fences": {},
        "call_history": [],
        "blind_reviews": [],
        "part_edit_history": {},
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _append_event(ledger_path, "ledger_init", {"project_id": ledger["project_id"], "stage": ledger["stage"], "revision": "rev_0000"})
    return {"ok": True, "ledger_path": str(ledger_path), "ledger": ledger, "errors": []}


def _load_ledger(ledger_path: Path) -> dict[str, Any]:
    return json.loads(ledger_path.read_text(encoding="utf-8"))


def _save_ledger(ledger_path: Path, ledger: dict[str, Any]) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def record_subagent_call(
    ledger_path: Path,
    *,
    role: str,
    target: str = "",
    note: str = "",
    blind_round: int | None = None,
) -> dict[str, Any]:
    """Atomically check & increment subagent quota. Halts run if circuit breaker trips."""
    if role not in VALID_ROLES:
        return {"ok": False, "errors": [{"code": "INVALID_ROLE", "message": f"Role must be one of {sorted(VALID_ROLES)}"}]}
    if not ledger_path.is_file():
        return {"ok": False, "errors": [{"code": "LEDGER_NOT_FOUND", "message": f"Missing ledger: {ledger_path}"}]}

    ledger = _load_ledger(ledger_path)
    if ledger.get("halted"):
        return {
            "ok": False,
            "errors": [
                {
                    "code": "RUN_ALREADY_HALTED",
                    "message": f"Orchestrator run is halted: {ledger.get('halt_reason')}",
                }
            ],
        }

    limits = ledger["limits"]
    counters = ledger["counters"]

    if counters["subagent_calls"] + 1 > limits["max_subagent_calls"]:
        ledger["halted"] = True
        ledger["stage"] = "HALTED"
        ledger["halt_reason"] = f"max_subagent_calls ({limits['max_subagent_calls']}) exceeded"
        _save_ledger(ledger_path, ledger)
        return {
            "ok": False,
            "circuit_breaker_tripped": True,
            "errors": [
                {
                    "code": "CIRCUIT_BREAKER_TRIPPED",
                    "limit": "max_subagent_calls",
                    "max_allowed": limits["max_subagent_calls"],
                    "current": counters["subagent_calls"],
                    "message": f"Subagent call budget exhausted ({counters['subagent_calls']}/{limits['max_subagent_calls']}). Escalate to human.",
                }
            ],
        }

    if role == "blind_judge" and blind_round is not None and blind_round > limits["max_blind_rounds"]:
        ledger["halted"] = True
        ledger["stage"] = "HALTED"
        ledger["halt_reason"] = f"max_blind_rounds ({limits['max_blind_rounds']}) exceeded at round {blind_round}"
        _save_ledger(ledger_path, ledger)
        return {
            "ok": False,
            "circuit_breaker_tripped": True,
            "errors": [
                {
                    "code": "CIRCUIT_BREAKER_TRIPPED",
                    "limit": "max_blind_rounds",
                    "max_allowed": limits["max_blind_rounds"],
                    "requested_round": blind_round,
                    "message": f"Blind review round {blind_round} exceeds max_blind_rounds ({limits['max_blind_rounds']}). Escalate to human.",
                }
            ],
        }

    counters["subagent_calls"] += 1
    counters["calls_by_role"][role] = counters["calls_by_role"].get(role, 0) + 1
    entry = {
        "call_index": counters["subagent_calls"],
        "timestamp": _utc_now(),
        "role": role,
        "target": target,
        "blind_round": blind_round,
        "note": note,
    }
    ledger["call_history"].append(entry)
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "subagent_call", {"role": role, "target": target, "call_index": entry["call_index"]})
    return {
        "ok": True,
        "circuit_breaker_tripped": False,
        "entry": entry,
        "remaining_calls": limits["max_subagent_calls"] - counters["subagent_calls"],
        "errors": [],
    }


def open_builder_fence(
    ledger_path: Path,
    *,
    project_dir: Path,
    section_id: str,
    allowed_script_file: str,
) -> dict[str, Any]:
    """Record a pre-build SHA256 snapshot for a Builder write fence (supports multi-slot concurrency)."""
    ledger = _load_ledger(ledger_path)
    norm_allowed = Path(allowed_script_file).as_posix()
    snap = snapshot_project_files(project_dir)
    ledger["fences"][section_id] = {
        "section_id": section_id,
        "allowed_script_file": norm_allowed,
        "status": "open",
        "opened_at": _utc_now(),
        "snapshot": snap,
    }
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "fence_opened", {"section_id": section_id, "allowed_script_file": norm_allowed})
    return {
        "ok": True,
        "section_id": section_id,
        "allowed_script_file": norm_allowed,
        "files_snapshotted": len(snap),
        "active_open_fences": sorted(
            sid for sid, f in ledger["fences"].items() if f.get("status", "open") == "open"
        ),
        "errors": [],
    }


def close_builder_fence(
    ledger_path: Path,
    *,
    section_id: str,
) -> dict[str, Any]:
    """Mark an open Builder write fence as closed after verification completes."""
    ledger = _load_ledger(ledger_path)
    fence = ledger.get("fences", {}).get(section_id)
    if fence is None:
        return {"ok": False, "errors": [{"code": "FENCE_NOT_OPENED", "message": f"No fence for section '{section_id}'"}]}
    fence["status"] = "closed"
    fence["closed_at"] = _utc_now()
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "fence_closed", {"section_id": section_id})
    return {"ok": True, "section_id": section_id, "status": "closed", "errors": []}


def verify_builder_fence(
    ledger_path: Path,
    *,
    project_dir: Path,
    section_id: str,
    close_on_pass: bool = False,
) -> dict[str, Any]:
    """Verify that a Builder modified ONLY its assigned section script_file.

    In concurrent multi-slot builds, scripts owned by OTHER currently open sibling fences are
    recognized as sibling slots rather than false positives, while shared files (parts.json,
    kit.py, build.py) and non-open section scripts always trigger BUILDER_SCOPE_VIOLATION.
    """
    ledger = _load_ledger(ledger_path)
    fence = ledger.get("fences", {}).get(section_id)
    if fence is None:
        return {"ok": False, "errors": [{"code": "FENCE_NOT_OPENED", "message": f"No open fence for section '{section_id}'"}]}

    before: dict[str, str] = fence["snapshot"]
    after = snapshot_project_files(project_dir)
    allowed = fence["allowed_script_file"]

    concurrent_sibling_files = {
        other["allowed_script_file"]
        for other_sid, other in ledger.get("fences", {}).items()
        if other_sid != section_id and other.get("status", "open") == "open"
    }

    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    modified = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    changed_all = sorted(set(added) | set(removed) | set(modified))

    sibling_changes = [p for p in changed_all if p in concurrent_sibling_files and p != allowed]
    violations = [p for p in changed_all if p != allowed and p not in concurrent_sibling_files]
    if violations:
        _append_event(ledger_path, "fence_violation", {"section_id": section_id, "violations": violations})
        return {
            "ok": False,
            "section_id": section_id,
            "allowed_script_file": allowed,
            "changed_files": changed_all,
            "concurrent_sibling_changes": sibling_changes,
            "violations": violations,
            "errors": [
                {
                    "code": "BUILDER_SCOPE_VIOLATION",
                    "section_id": section_id,
                    "allowed_file": allowed,
                    "violating_files": violations,
                    "message": f"Builder for '{section_id}' touched forbidden file(s): {', '.join(violations)}",
                }
            ],
        }

    if close_on_pass:
        fence["status"] = "closed"
        fence["closed_at"] = _utc_now()
        _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "fence_verified", {"section_id": section_id, "changed_files": changed_all})

    return {
        "ok": True,
        "section_id": section_id,
        "allowed_script_file": allowed,
        "changed_files": changed_all,
        "concurrent_sibling_changes": sibling_changes,
        "violations": [],
        "errors": [],
    }


def record_blind_review(
    ledger_path: Path,
    *,
    round_num: int,
    overall_score: float,
    verdict: str,
    defects: list[dict[str, Any]],
) -> dict[str, Any]:
    """Record a blind review round and detect score stagnation or part-level oscillation."""
    ledger = _load_ledger(ledger_path)
    review_entry = {
        "round": round_num,
        "timestamp": _utc_now(),
        "overall_score": float(overall_score),
        "verdict": verdict,
        "defects": defects,
    }
    ledger["blind_reviews"].append(review_entry)
    ledger["counters"]["blind_rounds_completed"] = max(ledger["counters"]["blind_rounds_completed"], round_num)

    warnings: list[dict[str, Any]] = []

    # 1. Detect two consecutive non-improving rounds (score stagnation)
    reviews = ledger["blind_reviews"]
    if len(reviews) >= 2:
        prev_score = reviews[-2]["overall_score"]
        if float(overall_score) <= prev_score + 1e-6 and verdict != "PASS":
            warnings.append(
                {
                    "code": "SCORE_STAGNATION",
                    "previous_score": prev_score,
                    "current_score": float(overall_score),
                    "message": "Blind review score did not improve over previous round; inspect camera framing/lighting before tweaking micro-parameters.",
                }
            )

    # 2. Detect part-level oscillation (same part flagged in opposite directions across consecutive rounds)
    opposites = {
        "increase": "decrease",
        "decrease": "increase",
        "thicken": "thin",
        "thin": "thicken",
        "sharpen": "soften",
        "soften": "sharpen",
        "enlarge": "shrink",
        "shrink": "enlarge",
    }
    hist: dict[str, list[dict[str, Any]]] = ledger["part_edit_history"]
    for d in defects:
        pid = d.get("part_id")
        if not pid:
            continue
        direction = str(d.get("direction", "")).strip().lower()
        part_log = hist.setdefault(pid, [])
        if part_log and direction and opposites.get(direction) == part_log[-1].get("direction"):
            warnings.append(
                {
                    "code": "OSCILLATION_DETECTED",
                    "part_id": pid,
                    "previous_direction": part_log[-1].get("direction"),
                    "current_direction": direction,
                    "message": f"Part '{pid}' is oscillating ({part_log[-1].get('direction')} -> {direction}); halt micro-tweaks and escalate.",
                }
            )
        part_log.append({"round": round_num, "direction": direction, "observation": d.get("observation", "")})

    if round_num >= ledger["limits"]["max_blind_rounds"] and verdict != "PASS":
        ledger["halted"] = True
        ledger["stage"] = "HALTED"
        ledger["halt_reason"] = f"Reached max_blind_rounds ({ledger['limits']['max_blind_rounds']}) without PASS"

    _save_ledger(ledger_path, ledger)
    _append_event(
        ledger_path,
        "review_recorded",
        {"round": round_num, "overall_score": float(overall_score), "verdict": verdict, "warnings": [w["code"] for w in warnings]},
    )
    return {
        "ok": True,
        "round": round_num,
        "halted": ledger["halted"],
        "halt_reason": ledger["halt_reason"],
        "warnings": warnings,
        "errors": [],
    }


def approve_gate(
    ledger_path: Path,
    *,
    loop_id: str,
    approved: bool = True,
    note: str = "",
) -> dict[str, Any]:
    """Approve or reopen a user-controllable Loop gate (L0..L4)."""
    if loop_id not in VALID_LOOP_IDS:
        return {"ok": False, "errors": [{"code": "INVALID_LOOP_ID", "message": f"loop_id must be one of {VALID_LOOP_IDS}"}]}
    ledger = _load_ledger(ledger_path)
    loops = ledger.setdefault("loops", {lid: dict(DEFAULT_LOOP_CONFIG[lid]) for lid in VALID_LOOP_IDS})
    loop = loops.setdefault(loop_id, dict(DEFAULT_LOOP_CONFIG[loop_id]))
    loop["approved"] = bool(approved)
    loop["status"] = "approved" if approved else "reopened"
    loop["approved_at"] = _utc_now() if approved else None
    if note:
        loop["note"] = note
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "gate_approved", {"loop_id": loop_id, "approved": approved, "note": note})
    return {"ok": True, "loop_id": loop_id, "loop": loop, "errors": []}


def set_loop_mode(
    ledger_path: Path,
    *,
    loop_id: str,
    gate_mode: str,
    max_rounds: int | None = None,
) -> dict[str, Any]:
    """Configure a Loop's execution mode (`manual_gate`, `auto_until_pass`, `skip`) and round cap."""
    if loop_id not in VALID_LOOP_IDS:
        return {"ok": False, "errors": [{"code": "INVALID_LOOP_ID", "message": f"loop_id must be one of {VALID_LOOP_IDS}"}]}
    if gate_mode not in VALID_GATE_MODES:
        return {"ok": False, "errors": [{"code": "INVALID_GATE_MODE", "message": f"gate_mode must be one of {sorted(VALID_GATE_MODES)}"}]}
    ledger = _load_ledger(ledger_path)
    loops = ledger.setdefault("loops", {lid: dict(DEFAULT_LOOP_CONFIG[lid]) for lid in VALID_LOOP_IDS})
    loop = loops.setdefault(loop_id, dict(DEFAULT_LOOP_CONFIG[loop_id]))
    loop["gate_mode"] = gate_mode
    if max_rounds is not None:
        if max_rounds < 1 or max_rounds > 10:
            return {"ok": False, "errors": [{"code": "OUT_OF_RANGE", "message": "max_rounds must be in [1, 10]"}]}
        loop["max_rounds"] = int(max_rounds)
    if gate_mode == "skip":
        loop["status"] = "skipped"
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "loop_mode_updated", {"loop_id": loop_id, "gate_mode": gate_mode, "max_rounds": loop["max_rounds"]})
    return {"ok": True, "loop_id": loop_id, "loop": loop, "errors": []}


def lock_parameter(
    ledger_path: Path,
    *,
    param_id: str,
    locked: bool = True,
) -> dict[str, Any]:
    """Lock or unlock a named parameter inside parts.json and reflect it in the ledger."""
    ledger = _load_ledger(ledger_path)
    parts_file = Path(ledger["parts_file"])
    if not parts_file.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_FILE_NOT_FOUND", "message": f"Missing {parts_file}"}]}
    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    target = next((p for p in parts_data.get("parameters", []) if isinstance(p, dict) and p.get("id") == param_id), None)
    if target is None:
        return {"ok": False, "errors": [{"code": "UNKNOWN_PARAM", "message": f"Parameter '{param_id}' not found in parts.json"}]}

    target["locked"] = bool(locked)
    parts_file.write_text(json.dumps(parts_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    locked_set = set(ledger.get("locked_params", []))
    if locked:
        locked_set.add(param_id)
    else:
        locked_set.discard(param_id)
    ledger["locked_params"] = sorted(locked_set)
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "param_lock_changed", {"param_id": param_id, "locked": locked})
    return {"ok": True, "param_id": param_id, "locked": locked, "locked_params": ledger["locked_params"], "errors": []}


def toggle_reviewer(
    ledger_path: Path,
    *,
    reviewer_id: str,
    enabled: bool = True,
) -> dict[str, Any]:
    """Enable or disable a domain reviewer plugin in the active orchestration ledger."""
    ledger = _load_ledger(ledger_path)
    revs = ledger.setdefault("enabled_reviewers", {r: True for r in DEFAULT_REVIEWERS})
    revs[reviewer_id] = bool(enabled)
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "reviewer_toggled", {"reviewer_id": reviewer_id, "enabled": enabled})
    return {"ok": True, "reviewer_id": reviewer_id, "enabled": enabled, "enabled_reviewers": revs, "errors": []}


def apply_design_patch(
    ledger_path: Path,
    *,
    patches_input: Any,
    reason: str = "design_patch",
    allow_locked_override: bool = False,
) -> dict[str, Any]:
    """Apply a parametric design patch to parts.json, snapshot a new rev_NNNN, and compute DAG impact."""
    ledger = _load_ledger(ledger_path)
    parts_file = Path(ledger["parts_file"])
    if not parts_file.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_FILE_NOT_FOUND", "message": f"Missing {parts_file}"}]}

    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    resolve_mod = _load_sibling_script("specbuilder_orch_resolve_params", "resolve_params.py")
    dag_mod = _load_sibling_script("specbuilder_orch_dag_impact", "dag_impact.py")

    patch_res = resolve_mod.apply_patches_to_parts(
        parts_data,
        patches_input,
        allow_locked_override=allow_locked_override,
    )
    if not patch_res["ok"]:
        _append_event(ledger_path, "patch_rejected", {"errors": patch_res["errors"]})
        return {"ok": False, "errors": patch_res["errors"], "applied_patches": []}

    updated_parts = patch_res["parts_data"]
    revs = ledger.setdefault("revisions", [])
    next_idx = len(revs)
    rev_id = f"rev_{next_idx:04d}"
    rev_rel = f"revisions/{rev_id}/parts.json"
    rev_abs = ledger_path.parent / rev_rel
    rev_abs.parent.mkdir(parents=True, exist_ok=True)
    updated_text = json.dumps(updated_parts, ensure_ascii=False, indent=2) + "\n"
    rev_abs.write_text(updated_text, encoding="utf-8")
    parts_file.write_text(updated_text, encoding="utf-8")

    impact = dag_mod.analyze_impact(
        updated_parts,
        changed_params=patch_res["changed_params"],
        changed_datums=patch_res["changed_datums"],
    )
    impacted_secs = [s["section_id"] for s in impact.get("impacted_sections", [])]

    rev_entry = {
        "revision_id": rev_id,
        "timestamp": _utc_now(),
        "reason": reason,
        "parts_snapshot": rev_rel,
        "changed_params": patch_res["changed_params"],
        "changed_datums": patch_res["changed_datums"],
        "applied_patches": patch_res["applied_patches"],
        "impacted_sections": impacted_secs,
        "impacted_drawing_sheets": impact.get("impacted_drawing_sheets", []),
    }
    revs.append(rev_entry)
    ledger["current_revision"] = rev_id
    _save_ledger(ledger_path, ledger)
    _append_event(
        ledger_path,
        "patch_applied",
        {"revision_id": rev_id, "changed_params": patch_res["changed_params"], "impacted_sections": impacted_secs},
    )
    return {
        "ok": True,
        "revision_id": rev_id,
        "applied_patches": patch_res["applied_patches"],
        "manual_script_actions": patch_res["manual_script_actions"],
        "changed_params": patch_res["changed_params"],
        "changed_datums": patch_res["changed_datums"],
        "dag_impact": impact,
        "errors": [],
    }


def rewind_revision(
    ledger_path: Path,
    *,
    revision_id: str,
) -> dict[str, Any]:
    """Restore parts.json to a previously snapshotted rev_NNNN revision and compute impacted DAG."""
    ledger = _load_ledger(ledger_path)
    parts_file = Path(ledger["parts_file"])
    revs = ledger.get("revisions", [])
    target_rev = next((r for r in revs if r.get("revision_id") == revision_id), None)
    if target_rev is None:
        return {"ok": False, "errors": [{"code": "UNKNOWN_REVISION", "message": f"Revision '{revision_id}' not found in ledger"}]}

    snap_file = ledger_path.parent / target_rev["parts_snapshot"]
    if not snap_file.is_file():
        return {"ok": False, "errors": [{"code": "SNAPSHOT_NOT_FOUND", "message": f"Missing snapshot file: {snap_file}"}]}

    old_data = json.loads(parts_file.read_text(encoding="utf-8")) if parts_file.is_file() else {}
    restored_data = json.loads(snap_file.read_text(encoding="utf-8"))
    shutil.copy2(snap_file, parts_file)

    dag_mod = _load_sibling_script("specbuilder_orch_dag_impact", "dag_impact.py")
    diff = dag_mod.diff_parts_specs(old_data, restored_data) if old_data else {"changed_parts": [], "changed_interfaces": [], "changed_params": [], "changed_datums": [], "global_changed": True}
    impact = dag_mod.analyze_impact(
        restored_data,
        changed_parts=diff["changed_parts"],
        changed_interfaces=diff["changed_interfaces"],
        changed_params=diff.get("changed_params", []),
        changed_datums=diff.get("changed_datums", []),
        global_changed=diff["global_changed"],
    )

    ledger["current_revision"] = revision_id
    ledger["locked_params"] = sorted(
        p["id"] for p in restored_data.get("parameters", []) if isinstance(p, dict) and p.get("locked", False)
    )
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "revision_rewound", {"revision_id": revision_id, "impacted_sections": [s["section_id"] for s in impact.get("impacted_sections", [])]})
    return {
        "ok": True,
        "revision_id": revision_id,
        "restored_parts_file": str(parts_file),
        "dag_impact": impact,
        "errors": [],
    }


def open_hero_bakeoff(
    ledger_path: Path,
    *,
    project_dir: Path,
    section_id: str,
    candidate_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Create isolated dual-Builder bake-off candidate sandboxes for a Hero Section."""
    ledger = _load_ledger(ledger_path)
    parts_file = Path(ledger["parts_file"])
    if not parts_file.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_FILE_NOT_FOUND", "message": f"Missing {parts_file}"}]}
    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    sec = next((s for s in parts_data.get("sections", []) if s["id"] == section_id), None)
    if sec is None:
        return {"ok": False, "errors": [{"code": "UNKNOWN_SECTION_ID", "message": f"Section '{section_id}' not found"}]}

    cands = candidate_ids or ["cand_a", "cand_b"]
    if len(cands) < 2:
        return {"ok": False, "errors": [{"code": "INVALID_CANDIDATES", "message": "Hero bake-off requires at least 2 candidate IDs"}]}

    script_rel = Path(sec["script_file"]).as_posix()
    orig_script = project_dir.resolve() / script_rel
    bakeoff_root = ledger_path.parent / "bakeoff" / section_id
    cand_records: dict[str, dict[str, Any]] = {}

    for cid in cands:
        cdir = bakeoff_root / cid
        cdir.mkdir(parents=True, exist_ok=True)
        cscript = cdir / Path(script_rel).name
        if orig_script.is_file():
            shutil.copy2(orig_script, cscript)
        else:
            cscript.write_text(f"# Hero bake-off candidate {cid} for {section_id}\n", encoding="utf-8")
        cand_records[cid] = {
            "candidate_id": cid,
            "sandbox_dir": str(cdir),
            "script_path": str(cscript),
            "status": "open",
        }

    bakeoffs = ledger.setdefault("bakeoffs", {})
    bakeoffs[section_id] = {
        "section_id": section_id,
        "target_script_file": script_rel,
        "opened_at": _utc_now(),
        "status": "open",
        "winner": None,
        "candidates": cand_records,
    }
    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "hero_bakeoff_opened", {"section_id": section_id, "candidates": list(cand_records.keys())})
    return {
        "ok": True,
        "section_id": section_id,
        "target_script_file": script_rel,
        "candidates": cand_records,
        "errors": [],
    }


def select_hero_winner(
    ledger_path: Path,
    *,
    project_dir: Path,
    section_id: str,
    winner_id: str,
    rationale: str = "",
) -> dict[str, Any]:
    """Promote the blind-review winning Hero candidate script into the live project section."""
    ledger = _load_ledger(ledger_path)
    bo = ledger.get("bakeoffs", {}).get(section_id)
    if bo is None:
        return {"ok": False, "errors": [{"code": "BAKEOFF_NOT_FOUND", "message": f"No open bake-off for section '{section_id}'"}]}
    cand = bo.get("candidates", {}).get(winner_id)
    if cand is None:
        return {"ok": False, "errors": [{"code": "UNKNOWN_CANDIDATE", "message": f"Unknown candidate '{winner_id}'"}]}

    src_script = Path(cand["script_path"])
    if not src_script.is_file():
        return {"ok": False, "errors": [{"code": "CANDIDATE_SCRIPT_MISSING", "message": f"Missing candidate script: {src_script}"}]}

    dst_script = project_dir.resolve() / bo["target_script_file"]
    dst_script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_script, dst_script)
    win_sha = _sha256_file(dst_script)

    bo["status"] = "resolved"
    bo["winner"] = winner_id
    bo["winner_sha256"] = win_sha
    bo["rationale"] = rationale
    bo["resolved_at"] = _utc_now()
    for cid, cinfo in bo["candidates"].items():
        cinfo["status"] = "winner" if cid == winner_id else "discarded"

    _save_ledger(ledger_path, ledger)
    _append_event(ledger_path, "hero_bakeoff_resolved", {"section_id": section_id, "winner": winner_id, "sha256": win_sha})
    return {
        "ok": True,
        "section_id": section_id,
        "winner": winner_id,
        "promoted_script": str(dst_script),
        "winner_sha256": win_sha,
        "errors": [],
    }


def load_reviewer_registry(registry_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load extensible decoupled reviewer plugin definitions from reviewers/registry.json."""
    reg_file = registry_path or (Path(__file__).resolve().parents[1] / "reviewers" / "registry.json")
    if not reg_file.is_file():
        return {}
    raw = json.loads(reg_file.read_text(encoding="utf-8"))
    return {r["id"]: r for r in raw.get("reviewers", []) if isinstance(r, dict) and "id" in r}


def build_context_envelope(
    *,
    role: str,
    parts_file: Path,
    out_dir: Path,
    section_id: str | None = None,
    reviewer_id: str | None = None,
    blind_sheets_dir: Path | None = None,
    score_file: Path | None = None,
    blueprint_svg: Path | None = None,
    drawing_svg: Path | None = None,
    simulation_result: Path | None = None,
    reference_files: list[Path] | None = None,
    extra_input_files: list[Path] | None = None,
) -> dict[str, Any]:
    """Create a physically isolated input directory containing ONLY role-permitted artifacts."""
    if role not in VALID_ROLES:
        return {"ok": False, "errors": [{"code": "INVALID_ROLE", "message": f"Unknown role: {role}"}]}

    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    out_dir = out_dir.resolve()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    copied: list[str] = []

    if role == "reviewer":
        if not reviewer_id:
            return {"ok": False, "errors": [{"code": "MISSING_REVIEWER_ID", "message": "reviewer_id is required when role='reviewer'"}]}
        reg = load_reviewer_registry()
        rspec = reg.get(reviewer_id)
        if rspec is None:
            return {"ok": False, "errors": [{"code": "UNKNOWN_REVIEWER_ID", "message": f"Reviewer '{reviewer_id}' not found in reviewers/registry.json"}]}
        req_inputs = set(rspec.get("required_inputs", []))
        forb_inputs = set(rspec.get("forbidden_inputs", []))

        # Copy reviewer plugin prompt & metadata manifest
        reviewers_dir = Path(__file__).resolve().parents[1] / "reviewers"
        prompt_src = reviewers_dir / rspec["prompt_file"]
        if prompt_src.is_file():
            shutil.copy2(prompt_src, out_dir / "REVIEWER_PROMPT.md")
            copied.append("REVIEWER_PROMPT.md")
        (out_dir / "reviewer_spec.json").write_text(json.dumps(rspec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        copied.append("reviewer_spec.json")

        # Provide part_catalog when requested (never leaks .py build code)
        if "part_catalog" in req_inputs:
            part_catalog = [
                {"section_id": s["id"], "part_id": p["id"], "name": p["name"], "material_id": p.get("material_id")}
                for s in parts_data.get("sections", [])
                for p in s.get("parts", [])
            ]
            (out_dir / "part_catalog.json").write_text(json.dumps(part_catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            copied.append("part_catalog.json")

        # Provide parts.json ONLY when explicitly required and not forbidden
        if "parts_json" in req_inputs and "parts_json_internals" not in forb_inputs:
            shutil.copy2(parts_file, out_dir / "parts.json")
            copied.append("parts.json")

        if score_file and score_file.is_file() and "score_rubric" in req_inputs:
            shutil.copy2(score_file, out_dir / "SCORE.md")
            copied.append("SCORE.md")

        if blueprint_svg and blueprint_svg.is_file() and "blueprint_svg" in req_inputs:
            shutil.copy2(blueprint_svg, out_dir / blueprint_svg.name)
            copied.append(blueprint_svg.name)

        if drawing_svg and drawing_svg.is_file() and "drawing_2d_svg" in req_inputs:
            shutil.copy2(drawing_svg, out_dir / drawing_svg.name)
            copied.append(drawing_svg.name)

        if simulation_result and simulation_result.is_file() and "simulation_result" in req_inputs:
            shutil.copy2(simulation_result, out_dir / simulation_result.name)
            copied.append(simulation_result.name)

        if blind_sheets_dir and blind_sheets_dir.is_dir():
            for img in sorted(blind_sheets_dir.glob("*.png")):
                # Enforce forbidden_inputs: never leak answer keys or .py files
                if "answer_keys" in forb_inputs and "key" in img.name.lower():
                    continue
                shutil.copy2(img, out_dir / img.name)
                copied.append(img.name)

        for rf in reference_files or []:
            if rf.is_file() and rf.suffix.lower() != ".py":
                dst = out_dir / "references" / rf.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(rf, dst)
                copied.append(f"references/{rf.name}")

        for ef in extra_input_files or []:
            if not ef.is_file():
                continue
            # Hard constitutional guard: never leak .py build scripts or answer key json into a reviewer envelope
            if "build_scripts" in forb_inputs and ef.suffix.lower() == ".py":
                continue
            if "answer_keys" in forb_inputs and "key" in ef.name.lower():
                continue
            dst = out_dir / "inputs" / ef.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ef, dst)
            copied.append(f"inputs/{ef.name}")

        return {
            "ok": True,
            "role": role,
            "reviewer_id": reviewer_id,
            "domain": rspec["domain"],
            "out_dir": str(out_dir),
            "files": copied,
            "errors": [],
        }

    if role == "builder":
        if not section_id:
            return {"ok": False, "errors": [{"code": "MISSING_SECTION_ID", "message": "section_id is required for builder envelope"}]}
        sec = next((s for s in parts_data.get("sections", []) if s["id"] == section_id), None)
        if sec is None:
            return {"ok": False, "errors": [{"code": "UNKNOWN_SECTION_ID", "message": f"Section '{section_id}' not found"}]}
        used_ifaces = {r for p in sec.get("parts", []) for r in p.get("interface_refs", [])}
        used_mats = {p.get("material_id") for p in sec.get("parts", [])}
        scoped = {
            "project_id": parts_data.get("project_id"),
            "units": parts_data.get("units"),
            "coordinate_system": parts_data.get("coordinate_system"),
            "global_bounds": parts_data.get("global_bounds"),
            "section": sec,
            "interfaces": [i for i in parts_data.get("interfaces", []) if i["id"] in used_ifaces],
            "materials": [m for m in parts_data.get("materials", []) if m["id"] in used_mats],
        }
        brief_path = out_dir / "section_contract.json"
        brief_path.write_text(json.dumps(scoped, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        copied.append(brief_path.name)

    elif role in {"parts_inspector", "drawing_auditor"}:
        dst_parts = out_dir / "parts.json"
        shutil.copy2(parts_file, dst_parts)
        copied.append("parts.json")
        if blueprint_svg and blueprint_svg.is_file():
            shutil.copy2(blueprint_svg, out_dir / blueprint_svg.name)
            copied.append(blueprint_svg.name)
        for rf in reference_files or []:
            if rf.is_file():
                dst = out_dir / "references" / rf.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(rf, dst)
                copied.append(f"references/{rf.name}")

    elif role == "blind_judge":
        # Zero source code, zero build paths, zero answer keys!
        part_catalog = [
            {
                "section_id": s["id"],
                "part_id": p["id"],
                "name": p["name"],
            }
            for s in parts_data.get("sections", [])
            for p in s.get("parts", [])
        ]
        (out_dir / "part_catalog.json").write_text(json.dumps(part_catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        copied.append("part_catalog.json")
        if score_file and score_file.is_file():
            shutil.copy2(score_file, out_dir / "SCORE.md")
            copied.append("SCORE.md")
        if blind_sheets_dir and blind_sheets_dir.is_dir():
            for img in sorted(blind_sheets_dir.glob("*.png")):
                shutil.copy2(img, out_dir / img.name)
                copied.append(img.name)

    else:  # lead
        shutil.copy2(parts_file, out_dir / "parts.json")
        copied.append("parts.json")

    return {
        "ok": True,
        "role": role,
        "out_dir": str(out_dir),
        "files": copied,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic orchestrator state machine, circuit breaker & write fence.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize run ledger from parts.json")
    p_init.add_argument("--parts", type=Path, required=True)
    p_init.add_argument("--ledger", type=Path, required=True)
    p_init.add_argument("--stage", type=str, default="L1_CONTRACT")

    p_call = sub.add_parser("record-call", help="Record a subagent invocation and enforce hard quotas")
    p_call.add_argument("--ledger", type=Path, required=True)
    p_call.add_argument("--role", type=str, required=True)
    p_call.add_argument("--target", type=str, default="")
    p_call.add_argument("--note", type=str, default="")
    p_call.add_argument("--blind-round", type=int, default=None)

    p_open = sub.add_parser("open-fence", help="Open SHA256 write fence before dispatching a Builder")
    p_open.add_argument("--ledger", type=Path, required=True)
    p_open.add_argument("--project-dir", type=Path, required=True)
    p_open.add_argument("--section-id", type=str, required=True)
    p_open.add_argument("--allowed-script", type=str, required=True)

    p_ver = sub.add_parser("verify-fence", help="Verify Builder modified only its assigned script")
    p_ver.add_argument("--ledger", type=Path, required=True)
    p_ver.add_argument("--project-dir", type=Path, required=True)
    p_ver.add_argument("--section-id", type=str, required=True)
    p_ver.add_argument("--close", action="store_true", help="Close fence after passing verification")

    p_close = sub.add_parser("close-fence", help="Close an open Builder write fence")
    p_close.add_argument("--ledger", type=Path, required=True)
    p_close.add_argument("--section-id", type=str, required=True)

    p_rev = sub.add_parser("record-review", help="Record a blind or aggregated engineering review round")
    p_rev.add_argument("--ledger", type=Path, required=True)
    p_rev.add_argument("--review-file", type=Path, default=None, help="Optional engineering-review.json file")
    p_rev.add_argument("--round", dest="round_num", type=int, default=None)
    p_rev.add_argument("--score", type=float, default=None)
    p_rev.add_argument("--verdict", type=str, default=None)
    p_rev.add_argument("--defects-json", type=str, default="[]")

    p_app = sub.add_parser("approve-gate", help="Approve or reopen a Loop gate (L0..L4)")
    p_app.add_argument("--ledger", type=Path, required=True)
    p_app.add_argument("--loop", type=str, required=True, choices=list(VALID_LOOP_IDS))
    p_app.add_argument("--reopen", action="store_true", help="Reopen gate instead of approving")
    p_app.add_argument("--note", type=str, default="")

    p_mode = sub.add_parser("set-loop-mode", help="Configure a Loop gate_mode and optional max_rounds")
    p_mode.add_argument("--ledger", type=Path, required=True)
    p_mode.add_argument("--loop", type=str, required=True, choices=list(VALID_LOOP_IDS))
    p_mode.add_argument("--mode", type=str, required=True, choices=sorted(VALID_GATE_MODES))
    p_mode.add_argument("--max-rounds", type=int, default=None)

    p_patch = sub.add_parser("apply-patch", help="Apply a parametric design patch file and create rev_NNNN")
    p_patch.add_argument("--ledger", type=Path, required=True)
    p_patch.add_argument("--patch-file", type=Path, required=True)
    p_patch.add_argument("--reason", type=str, default="design_patch")
    p_patch.add_argument("--allow-locked-override", action="store_true")

    p_rw = sub.add_parser("rewind", help="Rewind parts.json to a snapshotted rev_NNNN")
    p_rw.add_argument("--ledger", type=Path, required=True)
    p_rw.add_argument("--revision", type=str, required=True)

    p_lock = sub.add_parser("lock-param", help="Lock or unlock a named parameter in parts.json")
    p_lock.add_argument("--ledger", type=Path, required=True)
    p_lock.add_argument("--param", type=str, required=True)
    p_lock.add_argument("--unlock", action="store_true")

    p_tog = sub.add_parser("toggle-reviewer", help="Enable or disable a domain reviewer plugin")
    p_tog.add_argument("--ledger", type=Path, required=True)
    p_tog.add_argument("--reviewer", type=str, required=True)
    p_tog.add_argument("--disable", action="store_true")

    p_bo = sub.add_parser("open-bakeoff", help="Open Hero dual-Builder bake-off sandboxes for a section")
    p_bo.add_argument("--ledger", type=Path, required=True)
    p_bo.add_argument("--project-dir", type=Path, required=True)
    p_bo.add_argument("--section-id", type=str, required=True)
    p_bo.add_argument("--candidates", type=str, default="cand_a,cand_b")

    p_win = sub.add_parser("select-winner", help="Promote winning Hero bake-off candidate into the section script")
    p_win.add_argument("--ledger", type=Path, required=True)
    p_win.add_argument("--project-dir", type=Path, required=True)
    p_win.add_argument("--section-id", type=str, required=True)
    p_win.add_argument("--winner", type=str, required=True)
    p_win.add_argument("--rationale", type=str, default="")

    p_env = sub.add_parser("pack-envelope", help="Create isolated role context envelope directory")
    p_env.add_argument("--role", type=str, required=True)
    p_env.add_argument("--parts", type=Path, required=True)
    p_env.add_argument("--out-dir", type=Path, required=True)
    p_env.add_argument("--section-id", type=str, default=None)
    p_env.add_argument("--reviewer", dest="reviewer_id", type=str, default=None, help="Reviewer plugin ID from reviewers/registry.json")
    p_env.add_argument("--blind-sheets-dir", type=Path, default=None)
    p_env.add_argument("--score-file", type=Path, default=None)
    p_env.add_argument("--blueprint-svg", type=Path, default=None)
    p_env.add_argument("--drawing-svg", type=Path, default=None)
    p_env.add_argument("--simulation-result", type=Path, default=None)
    p_env.add_argument("--extra-inputs", nargs="*", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "init":
        rep = init_ledger(args.parts, args.ledger, stage=args.stage)
    elif args.cmd == "record-call":
        rep = record_subagent_call(
            args.ledger,
            role=args.role,
            target=args.target,
            note=args.note,
            blind_round=args.blind_round,
        )
    elif args.cmd == "open-fence":
        rep = open_builder_fence(
            args.ledger,
            project_dir=args.project_dir,
            section_id=args.section_id,
            allowed_script_file=args.allowed_script,
        )
    elif args.cmd == "verify-fence":
        rep = verify_builder_fence(
            args.ledger,
            project_dir=args.project_dir,
            section_id=args.section_id,
            close_on_pass=args.close,
        )
    elif args.cmd == "close-fence":
        rep = close_builder_fence(args.ledger, section_id=args.section_id)
    elif args.cmd == "record-review":
        if args.review_file is not None:
            if not args.review_file.is_file():
                rep = {"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing {args.review_file}"}]}
            else:
                rdata = json.loads(args.review_file.read_text(encoding="utf-8"))
                defects = [
                    {
                        "part_id": f.get("part_id"),
                        "direction": f.get("direction", ""),
                        "observation": f.get("observation", ""),
                    }
                    for f in rdata.get("spatial_findings", [])
                ]
                rep = record_blind_review(
                    args.ledger,
                    round_num=int(rdata.get("round", args.round_num or 1)),
                    overall_score=float(rdata.get("overall_score", args.score or 0.0)),
                    verdict=str(rdata.get("verdict", args.verdict or "REVISE")),
                    defects=defects,
                )
        else:
            if args.round_num is None or args.score is None or not args.verdict:
                rep = {"ok": False, "errors": [{"code": "MISSING_ARGS", "message": "Provide --review-file OR (--round, --score, --verdict)"}]}
            else:
                rep = record_blind_review(
                    args.ledger,
                    round_num=args.round_num,
                    overall_score=args.score,
                    verdict=args.verdict,
                    defects=json.loads(args.defects_json),
                )
    elif args.cmd == "approve-gate":
        rep = approve_gate(args.ledger, loop_id=args.loop, approved=not args.reopen, note=args.note)
    elif args.cmd == "set-loop-mode":
        rep = set_loop_mode(args.ledger, loop_id=args.loop, gate_mode=args.mode, max_rounds=args.max_rounds)
    elif args.cmd == "apply-patch":
        if not args.patch_file.is_file():
            rep = {"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing {args.patch_file}"}]}
        else:
            rep = apply_design_patch(
                args.ledger,
                patches_input=json.loads(args.patch_file.read_text(encoding="utf-8")),
                reason=args.reason,
                allow_locked_override=args.allow_locked_override,
            )
    elif args.cmd == "rewind":
        rep = rewind_revision(args.ledger, revision_id=args.revision)
    elif args.cmd == "lock-param":
        rep = lock_parameter(args.ledger, param_id=args.param, locked=not args.unlock)
    elif args.cmd == "toggle-reviewer":
        rep = toggle_reviewer(args.ledger, reviewer_id=args.reviewer, enabled=not args.disable)
    elif args.cmd == "open-bakeoff":
        cands = [c.strip() for c in args.candidates.split(",") if c.strip()]
        rep = open_hero_bakeoff(args.ledger, project_dir=args.project_dir, section_id=args.section_id, candidate_ids=cands)
    elif args.cmd == "select-winner":
        rep = select_hero_winner(
            args.ledger,
            project_dir=args.project_dir,
            section_id=args.section_id,
            winner_id=args.winner,
            rationale=args.rationale,
        )
    else:
        rep = build_context_envelope(
            role=args.role,
            parts_file=args.parts,
            out_dir=args.out_dir,
            section_id=args.section_id,
            reviewer_id=args.reviewer_id,
            blind_sheets_dir=args.blind_sheets_dir,
            score_file=args.score_file,
            blueprint_svg=args.blueprint_svg,
            drawing_svg=args.drawing_svg,
            simulation_result=args.simulation_result,
            extra_input_files=args.extra_inputs,
        )

    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
