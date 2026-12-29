"""Sandboxed AST parameter & datum resolver and design-patch applier (pure Python stdlib).

Evaluates `parts.json` v1.2+ `parameters` and `datums` safely without `eval()` or
arbitrary code execution, applies `design_patches` with strict `locked` and `[min, max]`
enforcement, and outputs deterministic `resolved_parameters` / `resolved_datums`.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import math
import operator
import sys
from pathlib import Path
from typing import Any

EPS = 1e-9


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(float(lo), min(float(hi), float(val)))


def _lerp(a: float, b: float, t: float) -> float:
    return float(a) + (float(b) - float(a)) * float(t)


def _piecewise(x: float, pts: list[list[float]] | tuple[tuple[float, float], ...]) -> float:
    if not pts or len(pts) < 2:
        raise ValueError("piecewise requires at least 2 [x, y] points")
    xf = float(x)
    sorted_pts = sorted(((float(p[0]), float(p[1])) for p in pts), key=lambda p: p[0])
    if xf <= sorted_pts[0][0]:
        return sorted_pts[0][1]
    if xf >= sorted_pts[-1][0]:
        return sorted_pts[-1][1]
    for i in range(len(sorted_pts) - 1):
        x0, y0 = sorted_pts[i]
        x1, y1 = sorted_pts[i + 1]
        if x0 <= xf <= x1:
            if abs(x1 - x0) <= EPS:
                return y1
            t = (xf - x0) / (x1 - x0)
            return y0 + (y1 - y0) * t
    return sorted_pts[-1][1]


SAFE_FUNCS: dict[str, Any] = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "sqrt": math.sqrt,
    "pow": pow,
    "radians": math.radians,
    "degrees": math.degrees,
    "floor": math.floor,
    "ceil": math.ceil,
    "clamp": _clamp,
    "lerp": _lerp,
    "piecewise": _piecewise,
}

SAFE_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}

BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}

CMP_OPS: dict[type[ast.cmpop], Any] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def extract_expression_names(expr: str) -> set[str]:
    """Return identifier names referenced inside a safe expression (excluding whitelisted functions/constants)."""
    tree = ast.parse(expr, mode="eval")
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id not in SAFE_FUNCS and node.id not in SAFE_CONSTANTS:
                names.add(node.id)
    return names


def safe_eval_expr(expr: str, env: dict[str, Any]) -> Any:
    """Safely evaluate a mathematical expression AST against env without Python eval()."""
    tree = ast.parse(expr, mode="eval")

    def _eval(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float, bool, str)):
                return node.value
            raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")
        if isinstance(node, ast.Name):
            if node.id.startswith("__"):
                raise ValueError(f"Disallowed identifier: {node.id}")
            if node.id in env:
                return env[node.id]
            if node.id in SAFE_CONSTANTS:
                return SAFE_CONSTANTS[node.id]
            raise KeyError(f"Unknown variable '{node.id}'")
        if isinstance(node, ast.BinOp):
            op_fn = BIN_OPS.get(type(node.op))
            if op_fn is None:
                raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
            return op_fn(_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp):
            op_fn = UNARY_OPS.get(type(node.op))
            if op_fn is None:
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            return op_fn(_eval(node.operand))
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                res: Any = True
                for val in node.values:
                    res = _eval(val)
                    if not res:
                        return res
                return res
            if isinstance(node.op, ast.Or):
                res = False
                for val in node.values:
                    res = _eval(val)
                    if res:
                        return res
                return res
            raise ValueError(f"Unsupported bool operator: {type(node.op).__name__}")
        if isinstance(node, ast.Compare):
            left = _eval(node.left)
            for op, comp in zip(node.ops, node.comparators):
                op_fn = CMP_OPS.get(type(op))
                if op_fn is None:
                    raise ValueError(f"Unsupported comparison: {type(op).__name__}")
                right = _eval(comp)
                if not op_fn(left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return _eval(node.body) if _eval(node.test) else _eval(node.orelse)
        if isinstance(node, ast.Tuple):
            return tuple(_eval(e) for e in node.elts)
        if isinstance(node, ast.List):
            return [_eval(e) for e in node.elts]
        if isinstance(node, ast.Subscript):
            container = _eval(node.value)
            idx = _eval(node.slice)
            return container[idx]
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in SAFE_FUNCS:
                fname = getattr(node.func, "id", type(node.func).__name__)
                raise ValueError(f"Disallowed function call: '{fname}'")
            if node.keywords:
                raise ValueError("Keyword arguments are not allowed in datum expressions")
            fn = SAFE_FUNCS[node.func.id]
            args = [_eval(a) for a in node.args]
            return fn(*args)
        raise ValueError(f"Disallowed AST node: {type(node).__name__}")

    return _eval(tree)


def _extract_patch_list(raw_patch_obj: Any) -> list[dict[str, Any]]:
    if isinstance(raw_patch_obj, list):
        return [p for p in raw_patch_obj if isinstance(p, dict)]
    if isinstance(raw_patch_obj, dict):
        if isinstance(raw_patch_obj.get("design_patches"), list):
            return [p for p in raw_patch_obj["design_patches"] if isinstance(p, dict)]
        if isinstance(raw_patch_obj.get("patches"), list):
            return [p for p in raw_patch_obj["patches"] if isinstance(p, dict)]
        if "operation" in raw_patch_obj:
            return [raw_patch_obj]
    return []


def apply_patches_to_parts(
    parts_data: dict[str, Any],
    patches_input: Any,
    *,
    allow_locked_override: bool = False,
) -> dict[str, Any]:
    """Apply parametric design patches to a copy of parts_data with lock & bound checks."""
    updated = copy.deepcopy(parts_data)
    patches = _extract_patch_list(patches_input)
    param_map = {p["id"]: p for p in updated.get("parameters", []) if isinstance(p, dict) and "id" in p}
    datum_map = {d["id"]: d for d in updated.get("datums", []) if isinstance(d, dict) and "id" in d}

    errors: list[dict[str, Any]] = []
    applied: list[dict[str, Any]] = []
    manual_actions: list[dict[str, Any]] = []
    changed_params: list[str] = []
    changed_datums: list[str] = []

    for p in patches:
        patch_id = str(p.get("patch_id", "unnamed_patch"))
        op = p.get("operation")
        tparam = p.get("target_param")

        if op == "script_fix":
            manual_actions.append(
                {
                    "patch_id": patch_id,
                    "target_part_id": p.get("target_part_id"),
                    "rationale": p.get("rationale", ""),
                }
            )
            continue

        if op == "replace_datum":
            did = tparam or p.get("target_datum")
            if not did or did not in datum_map:
                errors.append({"code": "UNKNOWN_DATUM", "patch_id": patch_id, "target": did, "message": f"Unknown datum '{did}'"})
                continue
            datum_obj = datum_map[did]
            new_val = p.get("new_value")
            if isinstance(new_val, str):
                try:
                    safe_eval_expr(new_val, {"x": 0.0, "r": 0.0, "z": 0.0, **{k: v["value"] for k, v in param_map.items()}})
                except KeyError:
                    # Expression may reference another variable name; AST safety still checked via parse
                    pass
                except Exception as exc:
                    errors.append({"code": "UNSAFE_DATUM_EXPRESSION", "patch_id": patch_id, "target": did, "message": str(exc)})
                    continue
                old_val = datum_obj.get("expression")
                datum_obj["expression"] = new_val
            elif isinstance(new_val, list):
                old_val = datum_obj.get("breakpoints")
                datum_obj["breakpoints"] = new_val
            else:
                errors.append({"code": "INVALID_PATCH_VALUE", "patch_id": patch_id, "target": did, "message": "replace_datum expects expression string or breakpoints list"})
                continue
            changed_datums.append(did)
            applied.append({"patch_id": patch_id, "target_datum": did, "operation": op, "old_value": old_val, "new_value": new_val})
            continue

        if not tparam or tparam not in param_map:
            errors.append({"code": "UNKNOWN_PARAM", "patch_id": patch_id, "target": tparam, "message": f"Unknown parameter '{tparam}'"})
            continue

        param = param_map[tparam]
        if param.get("locked", False) and not allow_locked_override:
            errors.append(
                {
                    "code": "PARAM_LOCKED",
                    "patch_id": patch_id,
                    "target_param": tparam,
                    "message": f"Parameter '{tparam}' is locked and cannot be modified by patch '{patch_id}'",
                }
            )
            continue

        old_val = param["value"]
        ptype = param.get("type", "float")
        if op == "set":
            if "new_value" not in p:
                errors.append({"code": "MISSING_PATCH_VALUE", "patch_id": patch_id, "target_param": tparam, "message": "set requires new_value"})
                continue
            new_val = p["new_value"]
        elif op == "delta":
            if not isinstance(old_val, (int, float)) or isinstance(old_val, bool):
                errors.append({"code": "PARAM_TYPE_MISMATCH", "patch_id": patch_id, "target_param": tparam, "message": "delta requires numeric parameter"})
                continue
            delta = p.get("delta")
            if not isinstance(delta, (int, float)) or isinstance(delta, bool):
                errors.append({"code": "MISSING_PATCH_VALUE", "patch_id": patch_id, "target_param": tparam, "message": "delta requires numeric delta"})
                continue
            new_val = old_val + delta
        elif op == "scale":
            if not isinstance(old_val, (int, float)) or isinstance(old_val, bool):
                errors.append({"code": "PARAM_TYPE_MISMATCH", "patch_id": patch_id, "target_param": tparam, "message": "scale requires numeric parameter"})
                continue
            factor = p.get("new_value")
            if not isinstance(factor, (int, float)) or isinstance(factor, bool):
                errors.append({"code": "MISSING_PATCH_VALUE", "patch_id": patch_id, "target_param": tparam, "message": "scale requires numeric factor in new_value"})
                continue
            new_val = old_val * factor
        else:
            errors.append({"code": "UNSUPPORTED_PATCH_OP", "patch_id": patch_id, "operation": op, "message": f"Unsupported patch op '{op}'"})
            continue

        if ptype == "int":
            if isinstance(new_val, bool) or not isinstance(new_val, (int, float)):
                errors.append({"code": "PARAM_TYPE_MISMATCH", "patch_id": patch_id, "target_param": tparam, "message": "int parameter expects numeric value"})
                continue
            new_val = int(round(float(new_val)))
        elif ptype == "float":
            if isinstance(new_val, bool) or not isinstance(new_val, (int, float)):
                errors.append({"code": "PARAM_TYPE_MISMATCH", "patch_id": patch_id, "target_param": tparam, "message": "float parameter expects numeric value"})
                continue
            new_val = round(float(new_val), 9)
        elif ptype == "bool":
            if not isinstance(new_val, bool):
                errors.append({"code": "PARAM_TYPE_MISMATCH", "patch_id": patch_id, "target_param": tparam, "message": "bool parameter expects boolean value"})
                continue

        if isinstance(new_val, (int, float)) and not isinstance(new_val, bool):
            pmin = param.get("min")
            pmax = param.get("max")
            if pmin is not None and float(new_val) < float(pmin) - EPS:
                errors.append(
                    {
                        "code": "PARAM_OUT_OF_RANGE",
                        "patch_id": patch_id,
                        "target_param": tparam,
                        "value": new_val,
                        "min": pmin,
                        "message": f"Patched value {new_val} for '{tparam}' is below min {pmin}",
                    }
                )
                continue
            if pmax is not None and float(new_val) > float(pmax) + EPS:
                errors.append(
                    {
                        "code": "PARAM_OUT_OF_RANGE",
                        "patch_id": patch_id,
                        "target_param": tparam,
                        "value": new_val,
                        "max": pmax,
                        "message": f"Patched value {new_val} for '{tparam}' exceeds max {pmax}",
                    }
                )
                continue

        if "choices" in param and new_val not in param["choices"]:
            errors.append(
                {
                    "code": "PARAM_OUT_OF_RANGE",
                    "patch_id": patch_id,
                    "target_param": tparam,
                    "value": new_val,
                    "choices": param["choices"],
                    "message": f"Patched value {new_val!r} for '{tparam}' not in choices",
                }
            )
            continue

        param["value"] = new_val
        if tparam not in changed_params:
            changed_params.append(tparam)
        applied.append(
            {
                "patch_id": patch_id,
                "target_param": tparam,
                "operation": op,
                "old_value": old_val,
                "new_value": new_val,
            }
        )

    return {
        "ok": len(errors) == 0,
        "parts_data": updated if len(errors) == 0 else parts_data,
        "applied_patches": applied,
        "manual_script_actions": manual_actions,
        "changed_params": sorted(changed_params),
        "changed_datums": sorted(changed_datums),
        "errors": errors,
    }


def resolve_parts_parameters(
    parts_data: dict[str, Any],
    *,
    patches_input: Any | None = None,
    allow_locked_override: bool = False,
) -> dict[str, Any]:
    """Resolve parameters & datums (optionally applying design patches first)."""
    patch_report: dict[str, Any] | None = None
    active_parts = parts_data
    if patches_input is not None:
        patch_report = apply_patches_to_parts(
            parts_data,
            patches_input,
            allow_locked_override=allow_locked_override,
        )
        if not patch_report["ok"]:
            return {
                "ok": False,
                "project_id": parts_data.get("project_id", ""),
                "resolved_parameters": {},
                "resolved_datums": {},
                "patch_report": {k: v for k, v in patch_report.items() if k != "parts_data"},
                "errors": patch_report["errors"],
            }
        active_parts = patch_report["parts_data"]

    resolved_params: dict[str, Any] = {}
    for param in active_parts.get("parameters", []):
        if isinstance(param, dict) and "id" in param:
            resolved_params[param["id"]] = param["value"]

    errors: list[dict[str, Any]] = []
    resolved_datums: dict[str, Any] = {}
    env = dict(resolved_params)

    for datum in active_parts.get("datums", []):
        if not isinstance(datum, dict) or "id" not in datum:
            continue
        did = datum["id"]
        kind = datum.get("kind")
        entry: dict[str, Any] = {"id": did, "kind": kind}

        if "breakpoints" in datum:
            bps = datum["breakpoints"]
            entry["breakpoints"] = bps
            entry["range_x"] = [bps[0][0], bps[-1][0]]
            # Provide 5 evenly-spaced preview samples for deterministic verification
            x0, x1 = float(bps[0][0]), float(bps[-1][0])
            entry["samples"] = [
                [round(x0 + (x1 - x0) * i / 4.0, 6), round(_piecewise(x0 + (x1 - x0) * i / 4.0, bps), 6)]
                for i in range(5)
            ]

        if "expression" in datum:
            expr = datum["expression"]
            entry["expression"] = expr
            ref_names = extract_expression_names(expr)
            free_vars = sorted(n for n in ref_names if n not in env)
            entry["referenced_params"] = sorted(n for n in ref_names if n in env)
            entry["free_variables"] = free_vars
            if not free_vars:
                try:
                    val = safe_eval_expr(expr, env)
                    entry["evaluated_value"] = round(float(val), 9) if isinstance(val, float) else val
                    env[did] = entry["evaluated_value"]
                except Exception as exc:
                    errors.append({"code": "DATUM_EVAL_ERROR", "datum_id": did, "message": str(exc)})
            elif len(free_vars) == 1:
                var = free_vars[0]
                probe_env = dict(env)
                probe_env[var] = 0.0
                try:
                    probe_val = safe_eval_expr(expr, probe_env)
                    entry["sample_at_zero"] = round(float(probe_val), 9) if isinstance(probe_val, float) else probe_val
                except Exception as exc:
                    errors.append({"code": "DATUM_EVAL_ERROR", "datum_id": did, "message": str(exc)})
            else:
                errors.append(
                    {
                        "code": "UNRESOLVED_DATUM_VARIABLES",
                        "datum_id": did,
                        "variables": free_vars,
                        "message": f"Datum '{did}' has multiple unresolved variables: {free_vars}",
                    }
                )

        if kind == "radial_pattern":
            cnt = int(datum.get("count", 1))
            off = float(datum.get("offset_deg", 0.0))
            step = 360.0 / max(1, cnt)
            entry["angles_deg"] = [round((off + i * step) % 360.0, 6) for i in range(cnt)]
        elif kind == "plane":
            entry["axis"] = datum.get("axis", "Z")
            entry["offset"] = float(datum.get("offset", 0.0))
        elif kind in {"axis", "point"}:
            if "origin" in datum:
                entry["origin"] = datum["origin"]
            if "direction" in datum:
                entry["direction"] = datum["direction"]

        resolved_datums[did] = entry

    return {
        "ok": len(errors) == 0,
        "project_id": active_parts.get("project_id", ""),
        "resolved_parameters": resolved_params,
        "resolved_datums": resolved_datums,
        "updated_parts_data": active_parts,
        "patch_report": ({k: v for k, v in patch_report.items() if k != "parts_data"} if patch_report else None),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resolve parts.json v1.2 parameters & datums safely and apply design patches.")
    parser.add_argument("parts_file", type=Path, help="Path to parts.json")
    parser.add_argument("--patch", type=Path, default=None, help="Optional design-patch or engineering-review JSON file")
    parser.add_argument("--allow-locked-override", action="store_true", help="Explicitly override locked parameters")
    parser.add_argument("--write-parts", type=Path, default=None, help="Optional destination to write patched parts.json")
    parser.add_argument("--output", type=Path, default=None, help="Optional destination to write resolved parameters/datums JSON")
    args = parser.parse_args(argv)

    if not args.parts_file.is_file():
        print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing {args.parts_file}"}]}, indent=2))
        return 1

    parts_data = json.loads(args.parts_file.read_text(encoding="utf-8"))
    patch_obj = None
    if args.patch is not None:
        if not args.patch.is_file():
            print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "message": f"Missing {args.patch}"}]}, indent=2))
            return 1
        patch_obj = json.loads(args.patch.read_text(encoding="utf-8"))

    res = resolve_parts_parameters(
        parts_data,
        patches_input=patch_obj,
        allow_locked_override=args.allow_locked_override,
    )

    if res["ok"] and args.write_parts is not None:
        args.write_parts.parent.mkdir(parents=True, exist_ok=True)
        args.write_parts.write_text(json.dumps(res["updated_parts_data"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    public_rep = {k: v for k, v in res.items() if k != "updated_parts_data"}
    if args.output is not None and res["ok"]:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(public_rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(public_rep, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
