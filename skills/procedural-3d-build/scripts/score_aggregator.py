"""Deterministic multi-reviewer score aggregator, veto arbiter & patch conflict detector.

Consumes 1..N single-domain `engineering-review.json` reports, enforces:
  1. Hard Veto precedence (`HARD_VETO` overrides any numeric average).
  2. Cross-reviewer disagreement detection (`max - min > disagreement_threshold`, default 1.5) -> `ARBITRATION_REQUIRED`.
  3. Cross-reviewer parameter patch conflict detection (competing values / opposite directions on
     the same `target_param`, or touching `locked` / out-of-bounds parameters in `parts.json`).
  4. Weighted overall score and minimum-single-domain floor (`min_avg=8.5`, `min_single=7.5`).
  5. Deduplicated 3D `spatial_overlays[]` merging for real-time workbench visualization.

Outputs a schema-valid `engineering-review.json` (`domain: "aggregated"`).
Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

EPS = 1e-6


def find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_engineering_review.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators/validate_engineering_review.py; pass --contracts-dir explicitly.")


def _load_review_validator(contracts_dir: Path | None = None) -> Any:
    cdir = find_contracts_dir(contracts_dir)
    fpath = cdir / "validators" / "validate_engineering_review.py"
    spec = importlib.util.spec_from_file_location("specbuilder_agg_val_er", str(fpath))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load validator: {fpath}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["specbuilder_agg_val_er"] = mod
    spec.loader.exec_module(mod)
    return mod


def _patch_effect_signature(patch: dict[str, Any], current_val: Any) -> tuple[str, Any]:
    op = patch.get("operation")
    if op == "set":
        nv = patch.get("new_value")
        if isinstance(nv, (int, float)) and isinstance(current_val, (int, float)) and not isinstance(nv, bool):
            direction = "up" if nv > current_val + EPS else ("down" if nv < current_val - EPS else "same")
            return direction, round(float(nv), 6)
        return "set", nv
    if op == "delta":
        d = float(patch.get("delta", 0.0))
        direction = "up" if d > EPS else ("down" if d < -EPS else "same")
        target = round(float(current_val) + d, 6) if isinstance(current_val, (int, float)) and not isinstance(current_val, bool) else d
        return direction, target
    if op == "scale":
        f = float(patch.get("new_value", 1.0))
        direction = "up" if f > 1.0 + EPS else ("down" if f < 1.0 - EPS else "same")
        target = round(float(current_val) * f, 6) if isinstance(current_val, (int, float)) and not isinstance(current_val, bool) else f
        return direction, target
    return str(op), patch.get("new_value")


def aggregate_reviews(
    reviews: list[dict[str, Any]],
    *,
    parts_data: dict[str, Any] | None = None,
    weights: dict[str, float] | None = None,
    min_avg: float = 8.5,
    min_single: float = 7.5,
    disagreement_threshold: float = 1.5,
    review_id: str | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Aggregate 1..N engineering-review objects into a validated summary review."""
    if not reviews:
        return {"ok": False, "errors": [{"code": "NO_REVIEWS", "message": "At least one engineering-review input is required"}]}

    val_mod = _load_review_validator(contracts_dir)
    validation_errors: list[dict[str, Any]] = []
    for idx, rev in enumerate(reviews):
        issues, _ = val_mod.validate_engineering_review_data(rev, parts_data=parts_data)
        if issues:
            for iss in issues:
                validation_errors.append(
                    {
                        "code": iss.code,
                        "review_index": idx,
                        "reviewer_id": rev.get("reviewer_id", f"review_{idx}") if isinstance(rev, dict) else f"review_{idx}",
                        "path": iss.path,
                        "message": iss.message,
                    }
                )
    if validation_errors:
        return {"ok": False, "stage": "input_review_validation", "errors": validation_errors}

    project_ids = {r["project_id"] for r in reviews}
    if len(project_ids) > 1:
        return {
            "ok": False,
            "errors": [{"code": "MIXED_PROJECT_IDS", "message": f"Cannot aggregate reviews across multiple projects: {sorted(project_ids)}"}],
        }
    project_id = next(iter(project_ids))
    stage = reviews[0]["stage"]
    max_round = max(int(r["round"]) for r in reviews)
    weight_map = weights or {}

    param_map: dict[str, dict[str, Any]] = {}
    if isinstance(parts_data, dict):
        for p in parts_data.get("parameters", []):
            if isinstance(p, dict) and "id" in p:
                param_map[p["id"]] = p

    source_reviews: list[dict[str, Any]] = []
    criteria_scores: dict[str, float] = {}
    all_vetoes: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []
    all_patches: list[dict[str, Any]] = []
    all_overlays: list[dict[str, Any]] = []
    all_evidence: list[str] = []

    weighted_sum = 0.0
    total_weight = 0.0
    scores_list: list[tuple[str, str, float]] = []

    for r in reviews:
        rid = r["reviewer_id"]
        dom = r["domain"]
        sc = float(r["overall_score"])
        w = float(weight_map.get(dom, weight_map.get(rid, 1.0)))
        if w <= 0.0:
            w = 1.0
        weighted_sum += sc * w
        total_weight += w
        scores_list.append((rid, dom, sc))
        source_reviews.append(
            {
                "reviewer_id": rid,
                "domain": dom,
                "overall_score": round(sc, 3),
                "verdict": r["verdict"],
                "weight": round(w, 4),
            }
        )
        ckey = dom if dom not in criteria_scores else f"{dom}__{rid}"
        criteria_scores[ckey] = round(sc, 3)

        for v in r.get("hard_vetoes", []):
            all_vetoes.append(dict(v))
        if r["verdict"] == "HARD_VETO" and not r.get("hard_vetoes"):
            all_vetoes.append(
                {
                    "code": "REVIEWER_HARD_VETO",
                    "severity": "blocking",
                    "message": f"Reviewer '{rid}' ({dom}) returned HARD_VETO verdict",
                }
            )
        for f in r.get("spatial_findings", []):
            all_findings.append(dict(f))
        for p in r.get("design_patches", []):
            pcopy = dict(p)
            pcopy.setdefault("source_reviewer", rid)
            all_patches.append(pcopy)
        for ov in r.get("spatial_overlays", []):
            ovcopy = dict(ov)
            ovcopy.setdefault("source_reviewer", rid)
            all_overlays.append(ovcopy)
        for ef in r.get("evidence_files", []):
            if ef not in all_evidence:
                all_evidence.append(ef)

    overall_score = round(weighted_sum / max(total_weight, EPS), 3)
    min_score = min(s[2] for s in scores_list)
    max_score = max(s[2] for s in scores_list)
    spread = round(max_score - min_score, 3)

    # Disagreement check
    disagreements: list[dict[str, Any]] = []
    if len(scores_list) >= 2 and spread > disagreement_threshold + EPS:
        lo_item = min(scores_list, key=lambda x: x[2])
        hi_item = max(scores_list, key=lambda x: x[2])
        disagreements.append(
            {
                "code": "SCORE_DISAGREEMENT",
                "spread": spread,
                "threshold": disagreement_threshold,
                "lowest": {"reviewer_id": lo_item[0], "domain": lo_item[1], "score": lo_item[2]},
                "highest": {"reviewer_id": hi_item[0], "domain": hi_item[1], "score": hi_item[2]},
                "message": f"Reviewer score spread ({spread}) exceeds arbitration threshold ({disagreement_threshold})",
            }
        )

    # Cross-reviewer parameter patch conflict detection
    param_conflicts: list[dict[str, Any]] = []
    by_param: dict[str, list[dict[str, Any]]] = {}
    for p in all_patches:
        tp = p.get("target_param")
        if not tp:
            continue
        by_param.setdefault(tp, []).append(p)
        if tp in param_map:
            pmeta = param_map[tp]
            if pmeta.get("locked", False):
                param_conflicts.append(
                    {
                        "code": "LOCKED_PARAM_PATCH_CONFLICT",
                        "target_param": tp,
                        "patch_id": p.get("patch_id"),
                        "source_reviewer": p.get("source_reviewer"),
                        "message": f"Patch '{p.get('patch_id')}' attempts to modify locked parameter '{tp}'",
                    }
                )
            _, eff_val = _patch_effect_signature(p, pmeta.get("value"))
            if isinstance(eff_val, (int, float)) and not isinstance(eff_val, bool):
                if pmeta.get("min") is not None and float(eff_val) < float(pmeta["min"]) - EPS:
                    param_conflicts.append(
                        {
                            "code": "OUT_OF_BOUNDS_PATCH",
                            "target_param": tp,
                            "patch_id": p.get("patch_id"),
                            "proposed_value": eff_val,
                            "min": pmeta["min"],
                            "message": f"Patch '{p.get('patch_id')}' pushes '{tp}' below min ({eff_val} < {pmeta['min']})",
                        }
                    )
                if pmeta.get("max") is not None and float(eff_val) > float(pmeta["max"]) + EPS:
                    param_conflicts.append(
                        {
                            "code": "OUT_OF_BOUNDS_PATCH",
                            "target_param": tp,
                            "patch_id": p.get("patch_id"),
                            "proposed_value": eff_val,
                            "max": pmeta["max"],
                            "message": f"Patch '{p.get('patch_id')}' pushes '{tp}' above max ({eff_val} > {pmeta['max']})",
                        }
                    )

    for tp, plist in sorted(by_param.items()):
        if len(plist) < 2:
            continue
        cur_val = param_map[tp]["value"] if tp in param_map else None
        sigs = [_patch_effect_signature(p, cur_val) for p in plist]
        vals = {s[1] for s in sigs}
        dirs = {s[0] for s in sigs if s[0] in {"up", "down"}}
        if len(vals) > 1 or len(dirs) > 1:
            param_conflicts.append(
                {
                    "code": "PARAMETER_CONFLICT",
                    "target_param": tp,
                    "competing_patches": [
                        {
                            "patch_id": p.get("patch_id"),
                            "source_reviewer": p.get("source_reviewer"),
                            "operation": p.get("operation"),
                            "new_value": p.get("new_value"),
                            "delta": p.get("delta"),
                        }
                        for p in plist
                    ],
                    "message": f"Multiple reviewers proposed conflicting edits to parameter '{tp}'",
                }
            )

    # Deduplicate spatial overlays by (kind, part_id, rounded xyz, label)
    dedup_overlays: list[dict[str, Any]] = []
    seen_ov: set[tuple[Any, ...]] = set()
    for ov in all_overlays:
        xyz = ov.get("world_xyz", [0.0, 0.0, 0.0])
        key = (
            ov.get("kind"),
            ov.get("part_id"),
            tuple(round(float(c), 4) for c in xyz),
            ov.get("label"),
        )
        if key not in seen_ov:
            seen_ov.add(key)
            dedup_overlays.append(ov)

    # Ensure unique patch_ids across merged reviewers
    seen_pids: set[str] = set()
    merged_patches: list[dict[str, Any]] = []
    for idx, p in enumerate(all_patches):
        pcopy = dict(p)
        pid = pcopy.get("patch_id", f"patch_{idx}")
        if pid in seen_pids:
            pid = f"{pid}_{pcopy.get('source_reviewer', idx)}"
            pcopy["patch_id"] = pid
        seen_pids.add(pid)
        merged_patches.append(pcopy)

    # Determine final verdict with strict precedence
    if all_vetoes:
        verdict = "HARD_VETO"
    elif disagreements or param_conflicts:
        verdict = "ARBITRATION_REQUIRED"
    elif overall_score >= min_avg - EPS and min_score >= min_single - EPS:
        verdict = "PASS"
    else:
        verdict = "REVISE"

    agg_id = review_id or f"agg_{stage}_r{max_round}"
    aggregated: dict[str, Any] = {
        "schema_version": "1.0.0",
        "review_id": agg_id,
        "project_id": project_id,
        "stage": stage,
        "round": max_round,
        "reviewer_id": "score_aggregator",
        "domain": "aggregated",
        "verdict": verdict,
        "overall_score": overall_score,
        "criteria_scores": criteria_scores,
        "hard_vetoes": all_vetoes,
        "spatial_findings": all_findings,
        "design_patches": merged_patches,
        "spatial_overlays": dedup_overlays,
        "evidence_files": all_evidence,
        "source_reviews": source_reviews,
        "disagreements": disagreements,
        "parameter_conflicts": param_conflicts,
        "notes": (
            f"Aggregated {len(reviews)} reviewer(s); weighted_avg={overall_score}, "
            f"min_single={min_score}, spread={spread}, thresholds=(avg>={min_avg}, single>={min_single})."
        ),
    }

    agg_issues, agg_stats = val_mod.validate_engineering_review_data(aggregated, parts_data=parts_data)
    if agg_issues:
        return {
            "ok": False,
            "stage": "aggregated_validation",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in agg_issues],
        }

    return {
        "ok": True,
        "verdict": verdict,
        "overall_score": overall_score,
        "min_single_score": min_score,
        "score_spread": spread,
        "hard_veto_count": len(all_vetoes),
        "disagreement_count": len(disagreements),
        "parameter_conflict_count": len(param_conflicts),
        "aggregated_review": aggregated,
        "stats": agg_stats,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate 1..N decoupled engineering-review.json reports.")
    parser.add_argument("--reviews", nargs="+", type=Path, required=True, help="Paths to single-domain review JSON files")
    parser.add_argument("--parts", type=Path, default=None, help="Optional parts.json for parameter lock/bound & part checks")
    parser.add_argument("--weights-json", type=str, default=None, help="Optional JSON object mapping domain/reviewer_id -> weight")
    parser.add_argument("--min-avg", type=float, default=8.5)
    parser.add_argument("--min-single", type=float, default=7.5)
    parser.add_argument("--disagreement-threshold", type=float, default=1.5)
    parser.add_argument("--review-id", type=str, default=None)
    parser.add_argument("--output", type=Path, default=None, help="Optional path to write aggregated engineering-review.json")
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    reviews_loaded: list[dict[str, Any]] = []
    for rf in args.reviews:
        if not rf.is_file():
            print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing review: {rf}"}]}, indent=2))
            return 1
        reviews_loaded.append(json.loads(rf.read_text(encoding="utf-8")))

    parts_data = None
    if args.parts is not None:
        if not args.parts.is_file():
            print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing parts: {args.parts}"}]}, indent=2))
            return 1
        parts_data = json.loads(args.parts.read_text(encoding="utf-8"))

    weights = json.loads(args.weights_json) if args.weights_json else None
    rep = aggregate_reviews(
        reviews_loaded,
        parts_data=parts_data,
        weights=weights,
        min_avg=args.min_avg,
        min_single=args.min_single,
        disagreement_threshold=args.disagreement_threshold,
        review_id=args.review_id,
        contracts_dir=args.contracts_dir,
    )

    if rep["ok"] and args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(rep["aggregated_review"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
