"""Deterministic DAG impact analyzer for SpecBuilder-3D-Agent parts.json.

Computes the minimal impacted subgraph (parts & sections) when one or more
parts, shared interfaces, or global coordinate/bound fields change, and
determines whether a full assembly collision recheck is required.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any


def _index_parts(data: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    sections_map: dict[str, dict[str, Any]] = {}
    parts_map: dict[str, dict[str, Any]] = {}
    interfaces_map: dict[str, dict[str, Any]] = {
        iface["id"]: iface for iface in data.get("interfaces", []) if isinstance(iface, dict) and "id" in iface
    }
    for sec in data.get("sections", []):
        sid = sec["id"]
        sections_map[sid] = sec
        for part in sec.get("parts", []):
            pid = part["id"]
            parts_map[pid] = {
                "part": part,
                "section_id": sid,
                "script_file": sec.get("script_file", ""),
            }
    return parts_map, sections_map, interfaces_map


def diff_parts_specs(old_data: dict[str, Any], new_data: dict[str, Any]) -> dict[str, Any]:
    """Compare two parts.json specs and detect changed parts, interfaces, and global fields."""
    global_fields = ("units", "coordinate_system", "global_bounds")
    global_changed = any(old_data.get(f) != new_data.get(f) for f in global_fields)

    old_parts, old_secs, old_ifaces = _index_parts(old_data)
    new_parts, new_secs, new_ifaces = _index_parts(new_data)

    changed_interfaces: set[str] = set()
    for iid in set(old_ifaces) | set(new_ifaces):
        if old_ifaces.get(iid) != new_ifaces.get(iid):
            changed_interfaces.add(iid)

    changed_parts: set[str] = set()
    removed_parts: set[str] = set()
    for pid, pinfo in new_parts.items():
        if pid not in old_parts or old_parts[pid]["part"] != pinfo["part"] or old_parts[pid]["section_id"] != pinfo["section_id"]:
            changed_parts.add(pid)
    for pid in old_parts:
        if pid not in new_parts:
            removed_parts.add(pid)

    # Section envelope changes also impact all parts in that section
    for sid, sdata in new_secs.items():
        if sid not in old_secs or old_secs[sid].get("envelope") != sdata.get("envelope"):
            for part in sdata.get("parts", []):
                changed_parts.add(part["id"])

    return {
        "changed_parts": sorted(changed_parts),
        "removed_parts": sorted(removed_parts),
        "changed_interfaces": sorted(changed_interfaces),
        "global_changed": global_changed,
    }


def analyze_impact(
    data: dict[str, Any],
    *,
    changed_parts: list[str] | None = None,
    changed_interfaces: list[str] | None = None,
    changed_sections: list[str] | None = None,
    global_changed: bool = False,
) -> dict[str, Any]:
    """Compute minimal impacted parts, sections, topological rebuild order, and collision scope."""
    parts_map, sections_map, interfaces_map = _index_parts(data)

    errors: list[dict[str, str]] = []
    seed_parts: set[str] = set()
    seed_interfaces: set[str] = set()

    for pid in changed_parts or []:
        if pid not in parts_map:
            errors.append({"code": "UNKNOWN_PART_ID", "target": pid, "message": f"Part '{pid}' not found in parts.json"})
        else:
            seed_parts.add(pid)

    for iid in changed_interfaces or []:
        if iid not in interfaces_map:
            errors.append({"code": "UNKNOWN_INTERFACE_ID", "target": iid, "message": f"Interface '{iid}' not found in parts.json"})
        else:
            seed_interfaces.add(iid)

    for sid in changed_sections or []:
        if sid not in sections_map:
            errors.append({"code": "UNKNOWN_SECTION_ID", "target": sid, "message": f"Section '{sid}' not found in parts.json"})
        else:
            for part in sections_map[sid].get("parts", []):
                seed_parts.add(part["id"])

    if errors:
        return {
            "ok": False,
            "errors": errors,
            "changed_inputs": {
                "parts": sorted(seed_parts),
                "interfaces": sorted(seed_interfaces),
                "global_changed": global_changed,
            },
            "impacted_parts": [],
            "impacted_sections": [],
            "rebuild_order": [],
            "full_collision_recheck_required": False,
        }

    # Build reverse dependency adjacency: dep -> [downstream parts]
    dependents: dict[str, list[str]] = {pid: [] for pid in parts_map}
    iface_consumers: dict[str, list[str]] = {iid: [] for iid in interfaces_map}
    part_deps: dict[str, list[str]] = {}

    for pid, pinfo in parts_map.items():
        part = pinfo["part"]
        deps = [d for d in part.get("depends_on", []) if d in parts_map]
        part_deps[pid] = deps
        for d in deps:
            dependents[d].append(pid)
        for d in part.get("depends_on", []):
            if d in iface_consumers:
                iface_consumers[d].append(pid)
        for iref in part.get("interface_refs", []):
            if iref in iface_consumers and pid not in iface_consumers[iref]:
                iface_consumers[iref].append(pid)

    impacted: set[str] = set()
    queue: deque[str] = deque()

    if global_changed:
        impacted.update(parts_map.keys())
    else:
        for pid in sorted(seed_parts):
            if pid not in impacted:
                impacted.add(pid)
                queue.append(pid)
        for iid in sorted(seed_interfaces):
            for consumer in sorted(iface_consumers.get(iid, [])):
                if consumer not in impacted:
                    impacted.add(consumer)
                    queue.append(consumer)

        while queue:
            cur = queue.popleft()
            for nxt in sorted(dependents.get(cur, [])):
                if nxt not in impacted:
                    impacted.add(nxt)
                    queue.append(nxt)

    # Topological sort restricted to impacted subgraph (Kahn's algorithm, deterministic order)
    indegree: dict[str, int] = {pid: 0 for pid in impacted}
    sub_adj: dict[str, list[str]] = {pid: [] for pid in impacted}
    for pid in sorted(impacted):
        for dep in part_deps.get(pid, []):
            if dep in impacted:
                sub_adj[dep].append(pid)
                indegree[pid] += 1

    ready = sorted(pid for pid, deg in indegree.items() if deg == 0)
    rebuild_order: list[str] = []
    while ready:
        node = ready.pop(0)
        rebuild_order.append(node)
        for nxt in sorted(sub_adj[node]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
                ready.sort()

    if len(rebuild_order) != len(impacted):
        return {
            "ok": False,
            "errors": [{"code": "DAG_CYCLE", "target": "$.sections", "message": "Cycle detected in impacted subgraph"}],
            "changed_inputs": {
                "parts": sorted(seed_parts),
                "interfaces": sorted(seed_interfaces),
                "global_changed": global_changed,
            },
            "impacted_parts": sorted(impacted),
            "impacted_sections": [],
            "rebuild_order": [],
            "full_collision_recheck_required": True,
        }

    # Impacted sections in build order (sorted by section id)
    impacted_sec_ids = sorted({parts_map[pid]["section_id"] for pid in impacted})
    impacted_sections = [
        {
            "section_id": sid,
            "script_file": sections_map[sid].get("script_file", ""),
            "impacted_parts": [pid for pid in rebuild_order if parts_map[pid]["section_id"] == sid],
        }
        for sid in impacted_sec_ids
    ]

    # Full collision recheck required only if global coordinates/bounds/units OR shared interfaces changed
    full_collision_recheck = bool(global_changed or len(seed_interfaces) > 0)
    reasons: list[str] = []
    if global_changed:
        reasons.append("global coordinate_system, units, or global_bounds changed")
    if seed_interfaces:
        reasons.append(f"shared interfaces changed: {', '.join(sorted(seed_interfaces))}")
    if not reasons:
        reasons.append("localized part change within existing interfaces; incremental subgraph rebuild suffices")

    return {
        "ok": True,
        "errors": [],
        "project_id": data.get("project_id", ""),
        "changed_inputs": {
            "parts": sorted(seed_parts),
            "interfaces": sorted(seed_interfaces),
            "global_changed": global_changed,
        },
        "impacted_parts": rebuild_order,
        "impacted_sections": impacted_sections,
        "rebuild_order": rebuild_order,
        "full_collision_recheck_required": full_collision_recheck,
        "recheck_rationale": "; ".join(reasons),
        "stats": {
            "total_parts": len(parts_map),
            "impacted_part_count": len(rebuild_order),
            "total_sections": len(sections_map),
            "impacted_section_count": len(impacted_sections),
        },
    }


def _parse_csv(value: str) -> list[str]:
    return [tok.strip() for tok in value.split(",") if tok.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute minimal DAG rebuild subgraph for parts.json changes.")
    parser.add_argument("parts_file", type=Path, help="Path to current parts.json")
    parser.add_argument("--old-parts", type=Path, default=None, help="Optional previous parts.json to auto-diff changes")
    parser.add_argument("--changed-parts", type=str, default="", help="Comma-separated changed part IDs")
    parser.add_argument("--changed-interfaces", type=str, default="", help="Comma-separated changed interface IDs")
    parser.add_argument("--changed-sections", type=str, default="", help="Comma-separated changed section IDs")
    parser.add_argument("--global-changed", action="store_true", help="Flag global coordinate_system/units/bounds change")
    args = parser.parse_args(argv)

    if not args.parts_file.is_file():
        print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "target": str(args.parts_file), "message": "parts_file not found"}]}, indent=2))
        return 1

    new_data = json.loads(args.parts_file.read_text(encoding="utf-8"))
    c_parts = _parse_csv(args.changed_parts)
    c_ifaces = _parse_csv(args.changed_interfaces)
    c_secs = _parse_csv(args.changed_sections)
    g_changed = args.global_changed

    if args.old_parts is not None:
        if not args.old_parts.is_file():
            print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "target": str(args.old_parts), "message": "old_parts not found"}]}, indent=2))
            return 1
        old_data = json.loads(args.old_parts.read_text(encoding="utf-8"))
        diff = diff_parts_specs(old_data, new_data)
        c_parts = sorted(set(c_parts) | set(diff["changed_parts"]))
        c_ifaces = sorted(set(c_ifaces) | set(diff["changed_interfaces"]))
        g_changed = g_changed or diff["global_changed"] or bool(diff["removed_parts"])

    report = analyze_impact(
        new_data,
        changed_parts=c_parts,
        changed_interfaces=c_ifaces,
        changed_sections=c_secs,
        global_changed=g_changed,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
