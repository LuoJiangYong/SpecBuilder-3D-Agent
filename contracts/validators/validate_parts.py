"""L1 deterministic validator for contracts/schemas/parts.schema.json.

Checks:
1. Schema structure, types, enums, and hard-surface asset_class scope guard.
2. Referential integrity (materials, interfaces, depends_on, allowed_overlaps).
3. Geometric validity: global bounds, section envelope containment, part containment.
4. Pairwise static collision & minimum clearance (AABB and exact coaxial/parallel cylinder).
5. Dependency DAG cycle detection (including self-dependency).
6. Triangle budget roll-up sanity.
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common import (  # type: ignore
        HEX_COLOR_RE,
        ID_RE,
        IFACE_ID_RE,
        PY_REL_PATH_RE,
        SECTION_ID_RE,
        SHORT_ID_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_number,
        load_json_file,
    )
else:
    from .common import (
        HEX_COLOR_RE,
        ID_RE,
        IFACE_ID_RE,
        PY_REL_PATH_RE,
        SECTION_ID_RE,
        SHORT_ID_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_number,
        load_json_file,
    )

EPS = 1e-9
ALLOWED_SCHEMA_VERSIONS = {"1.0.0", "1.1.0", "1.2.0"}
PARAM_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")
ALLOWED_PARAM_TYPES = {"float", "int", "bool", "enum"}
ALLOWED_UI_WIDGETS = {"slider", "number", "toggle", "select", "hidden"}
ALLOWED_DATUM_KINDS = {"curve_1d", "plane", "axis", "radial_pattern", "point"}
ALLOWED_OVERLAP_REASONS = {"concentric_hollow", "angular_interleave", "nested_cavity", "flange_abutment"}
ALLOWED_MATE_TYPES = {"coaxial", "planar_mate", "bolt_circle", "revolute", "prismatic", "gear_mesh", "fixed_mount"}
ALLOWED_DRAWING_PROFILES = {"revolve_rz", "extrude_xy", "extrude_xz", "box", "cylinder", "custom"}
ALLOWED_SECTION_PLANES = {"XZ", "YZ", "XY", "none"}
SAFE_EXPR_FUNCS = {
    "abs", "min", "max", "round", "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "sqrt", "pow", "radians", "degrees", "floor", "ceil", "clamp", "lerp", "piecewise",
}
SAFE_EXPR_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Tuple,
    ast.List,
    ast.Subscript,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.UAdd,
    ast.USub,
    ast.Not,
    ast.And,
    ast.Or,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
)
ALLOWED_ASSET_CLASSES = {
    "hard_surface_parametric",
    "mechanical_assembly",
    "architectural",
    "industrial_product",
}
ALLOWED_DOMAIN_PROFILES = {
    "mechanical_assembly",
    "consumer_electronics",
    "computing_hardware",
    "heavy_machinery",
    "architectural_shell",
}
ALLOWED_INTERFACE_TYPES = {
    "flange",
    "flush_seam",
    "hinge_axis",
    "port_cutout",
    "fastener_array",
    "structural_mount",
}
ALLOWED_STRUCTURAL_ROLES = {
    "ground_base",
    "frame",
    "actuator",
    "linkage",
    "enclosure",
    "cosmetic",
    "optics",
    "fastener",
}
AXIS_TO_INDEX = {"X": 0, "Y": 1, "Z": 2}


def _validate_safe_expression_ast(expr: str, path: str, issues: list[ValidationIssue]) -> None:
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        issues.append(ValidationIssue("INVALID_DATUM_EXPRESSION", path, f"Expression syntax error: {exc.msg}"))
        return
    for node in ast.walk(tree):
        if not isinstance(node, SAFE_EXPR_AST_NODES):
            issues.append(
                ValidationIssue(
                    "UNSAFE_DATUM_EXPRESSION",
                    path,
                    f"Disallowed AST construct '{type(node).__name__}' in datum expression",
                )
            )
            return
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in SAFE_EXPR_FUNCS:
                fname = getattr(node.func, "id", type(node.func).__name__)
                issues.append(
                    ValidationIssue(
                        "UNSAFE_DATUM_EXPRESSION",
                        path,
                        f"Disallowed function call '{fname}' in datum expression",
                    )
                )
                return
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            issues.append(
                ValidationIssue(
                    "UNSAFE_DATUM_EXPRESSION",
                    path,
                    f"Disallowed dunder identifier '{node.id}' in datum expression",
                )
            )
            return


def _validate_vec3(value: Any, path: str, issues: list[ValidationIssue]) -> list[float] | None:
    if not isinstance(value, list) or len(value) != 3 or not all(is_number(v) for v in value):
        issues.append(ValidationIssue("INVALID_VEC3", path, "Expected 3-element numeric vector"))
        return None
    return [float(v) for v in value]


def _validate_bounds(bounds: Any, path: str, issues: list[ValidationIssue], require_aabb: bool = False) -> dict[str, Any] | None:
    if not isinstance(bounds, dict):
        issues.append(ValidationIssue("INVALID_BOUNDS", path, "Bounds must be an object"))
        return None
    shape = bounds.get("shape")
    if require_aabb and shape != "aabb":
        issues.append(ValidationIssue("INVALID_BOUNDS_SHAPE", f"{path}.shape", "Expected shape 'aabb'"))
        return None

    if shape == "aabb":
        check_allowed_keys(bounds, {"shape", "min", "max"}, {"shape", "min", "max"}, path, issues)
        bmin = _validate_vec3(bounds.get("min"), f"{path}.min", issues)
        bmax = _validate_vec3(bounds.get("max"), f"{path}.max", issues)
        if bmin is None or bmax is None:
            return None
        for idx, axis in enumerate(("X", "Y", "Z")):
            if bmin[idx] >= bmax[idx]:
                issues.append(
                    ValidationIssue(
                        "DEGENERATE_BOUNDS",
                        path,
                        f"AABB min[{axis}]={bmin[idx]} must be strictly less than max[{axis}]={bmax[idx]}",
                    )
                )
                return None
        return {"shape": "aabb", "min": bmin, "max": bmax}

    if shape == "cylinder":
        check_allowed_keys(
            bounds,
            {"shape", "axis", "center", "radius", "length"},
            {"shape", "axis", "center", "radius", "length"},
            path,
            issues,
        )
        axis = bounds.get("axis")
        center = _validate_vec3(bounds.get("center"), f"{path}.center", issues)
        radius = bounds.get("radius")
        length = bounds.get("length")
        ok = True
        if axis not in AXIS_TO_INDEX:
            issues.append(ValidationIssue("INVALID_ENUM", f"{path}.axis", "Cylinder axis must be X, Y, or Z"))
            ok = False
        if not is_number(radius) or float(radius) <= 0:
            issues.append(ValidationIssue("INVALID_NUMBER", f"{path}.radius", "Cylinder radius must be > 0"))
            ok = False
        if not is_number(length) or float(length) <= 0:
            issues.append(ValidationIssue("INVALID_NUMBER", f"{path}.length", "Cylinder length must be > 0"))
            ok = False
        if not ok or center is None:
            return None
        return {
            "shape": "cylinder",
            "axis": axis,
            "center": center,
            "radius": float(radius),
            "length": float(length),
        }

    if shape == "obb":
        check_allowed_keys(
            bounds,
            {"shape", "center", "half_extents", "rotation_euler_deg"},
            {"shape", "center", "half_extents", "rotation_euler_deg"},
            path,
            issues,
        )
        center = _validate_vec3(bounds.get("center"), f"{path}.center", issues)
        he = _validate_vec3(bounds.get("half_extents"), f"{path}.half_extents", issues)
        rot = _validate_vec3(bounds.get("rotation_euler_deg"), f"{path}.rotation_euler_deg", issues)
        if he is not None and any(v <= 0.0 for v in he):
            issues.append(ValidationIssue("INVALID_NUMBER", f"{path}.half_extents", "OBB half_extents must all be > 0"))
            return None
        if center is None or he is None or rot is None:
            return None
        return {
            "shape": "obb",
            "center": center,
            "half_extents": he,
            "rotation_euler_deg": rot,
        }

    issues.append(ValidationIssue("INVALID_BOUNDS_SHAPE", f"{path}.shape", "Bounds shape must be 'aabb', 'cylinder', or 'obb'"))
    return None


def _obb_rotation_matrix(rot_deg: list[float]) -> list[list[float]]:
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # Intrinsic XYZ / standard Euler Z*Y*X matrix
    return [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]


def _to_aabb(bounds: dict[str, Any]) -> tuple[list[float], list[float]]:
    if bounds["shape"] == "aabb":
        return bounds["min"], bounds["max"]
    if bounds["shape"] == "obb":
        c = bounds["center"]
        he = bounds["half_extents"]
        rm = _obb_rotation_matrix(bounds["rotation_euler_deg"])
        ext = [
            abs(rm[i][0]) * he[0] + abs(rm[i][1]) * he[1] + abs(rm[i][2]) * he[2]
            for i in range(3)
        ]
        return [c[i] - ext[i] for i in range(3)], [c[i] + ext[i] for i in range(3)]
    axis_idx = AXIS_TO_INDEX[bounds["axis"]]
    c = bounds["center"]
    r = bounds["radius"]
    half_len = bounds["length"] / 2.0
    bmin = [c[i] - (half_len if i == axis_idx else r) for i in range(3)]
    bmax = [c[i] + (half_len if i == axis_idx else r) for i in range(3)]
    return bmin, bmax


def _aabb_contains(outer_min: list[float], outer_max: list[float], inner_min: list[float], inner_max: list[float]) -> list[str]:
    violations: list[str] = []
    for idx, axis in enumerate(("X", "Y", "Z")):
        if inner_min[idx] < outer_min[idx] - EPS:
            violations.append(f"{axis}-min ({inner_min[idx]} < {outer_min[idx]})")
        if inner_max[idx] > outer_max[idx] + EPS:
            violations.append(f"{axis}-max ({inner_max[idx]} > {outer_max[idx]})")
    return violations


def _bounds_separation(b1: dict[str, Any], b2: dict[str, Any]) -> float:
    """Return signed separation distance (>0 separated, 0 touching, <0 penetrating)."""
    if b1["shape"] == "cylinder" and b2["shape"] == "cylinder" and b1["axis"] == b2["axis"]:
        a = AXIS_TO_INDEX[b1["axis"]]
        other = [i for i in range(3) if i != a]
        axial_gap = abs(b1["center"][a] - b2["center"][a]) - (b1["length"] + b2["length"]) / 2.0
        radial_dist = math.hypot(
            b1["center"][other[0]] - b2["center"][other[0]],
            b1["center"][other[1]] - b2["center"][other[1]],
        )
        radial_gap = radial_dist - (b1["radius"] + b2["radius"])
        if axial_gap > 0 and radial_gap > 0:
            return math.hypot(axial_gap, radial_gap)
        return max(axial_gap, radial_gap)

    min1, max1 = _to_aabb(b1)
    min2, max2 = _to_aabb(b2)
    gaps = [max(min1[i] - max2[i], min2[i] - max1[i]) for i in range(3)]
    pos_gaps = [g for g in gaps if g > 0]
    if pos_gaps:
        return math.sqrt(sum(g * g for g in pos_gaps))
    return max(gaps)


def _detect_cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    stack: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt not in graph:
                continue
            nxt_state = state.get(nxt, 0)
            if nxt_state == 1:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
            elif nxt_state == 0:
                dfs(nxt)
        stack.pop()
        state[node] = 2

    for node in sorted(graph.keys()):
        if state.get(node, 0) == 0:
            dfs(node)
    return cycles


def validate_parts_data(data: Any) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root document must be a JSON object")], {}

    top_required = {
        "schema_version",
        "project_id",
        "asset_class",
        "units",
        "coordinate_system",
        "global_bounds",
        "materials",
        "sections",
        "quality_gates",
    }
    top_allowed = top_required | {
        "domain_profile",
        "parameters",
        "datums",
        "assumptions",
        "conflict_resolutions",
        "interfaces",
        "tolerance_chains",
        "articulations",
    }
    check_allowed_keys(data, top_allowed, top_required, "$", issues)

    if data.get("schema_version") not in ALLOWED_SCHEMA_VERSIONS:
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", f"Expected schema_version in {sorted(ALLOWED_SCHEMA_VERSIONS)}"))

    project_id = data.get("project_id")
    if not isinstance(project_id, str) or not ID_RE.match(project_id):
        issues.append(ValidationIssue("INVALID_ID", "$.project_id", "project_id must match ^[a-z0-9][a-z0-9_-]{1,63}$"))

    asset_class = data.get("asset_class")
    if asset_class not in ALLOWED_ASSET_CLASSES:
        issues.append(
            ValidationIssue(
                "OUT_OF_SCOPE_ASSET_CLASS",
                "$.asset_class",
                f"asset_class '{asset_class}' is unsupported; SpecBuilder only supports hard-surface parametric classes: {sorted(ALLOWED_ASSET_CLASSES)}",
            )
        )

    if "domain_profile" in data and data["domain_profile"] not in ALLOWED_DOMAIN_PROFILES:
        issues.append(
            ValidationIssue(
                "INVALID_ENUM",
                "$.domain_profile",
                f"domain_profile must be one of {sorted(ALLOWED_DOMAIN_PROFILES)}",
            )
        )

    if data.get("units") not in {"meters", "millimeters"}:
        issues.append(ValidationIssue("INVALID_ENUM", "$.units", "units must be 'meters' or 'millimeters'"))

    coord = data.get("coordinate_system")
    if isinstance(coord, dict):
        check_allowed_keys(coord, {"up_axis", "forward_axis", "handedness"}, {"up_axis", "forward_axis", "handedness"}, "$.coordinate_system", issues)
        if coord.get("up_axis") not in {"+Z", "+Y"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.coordinate_system.up_axis", "up_axis must be '+Z' or '+Y'"))
        if coord.get("forward_axis") not in {"+X", "-X", "+Y", "-Y"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.coordinate_system.forward_axis", "Invalid forward_axis"))
        if coord.get("handedness") not in {"right", "left"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.coordinate_system.handedness", "handedness must be 'right' or 'left'"))
        if coord.get("up_axis") in {"+Z", "+Y"} and coord.get("forward_axis") in {"+Y", "-Y"} and coord.get("up_axis")[1] == coord.get("forward_axis")[1]:
            issues.append(ValidationIssue("COLLINEAR_AXES", "$.coordinate_system", "up_axis and forward_axis cannot be collinear"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.coordinate_system", "coordinate_system must be an object"))

    global_bounds = _validate_bounds(data.get("global_bounds"), "$.global_bounds", issues, require_aabb=True)

    # Parameters (v1.2+)
    param_ids: set[str] = set()
    param_part_refs: list[tuple[str, str]] = []
    parameters = data.get("parameters", [])
    if not isinstance(parameters, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.parameters", "parameters must be an array"))
    else:
        for idx, param in enumerate(parameters):
            ppath = f"$.parameters[{idx}]"
            if not isinstance(param, dict):
                issues.append(ValidationIssue("INVALID_TYPE", ppath, "Parameter entry must be an object"))
                continue
            check_allowed_keys(
                param,
                {
                    "id",
                    "value",
                    "type",
                    "unit",
                    "min",
                    "max",
                    "step",
                    "choices",
                    "group",
                    "label",
                    "locked",
                    "description",
                    "affects_parts",
                    "ui_widget",
                },
                {"id", "value", "type"},
                ppath,
                issues,
            )
            if "label" in param and (not isinstance(param["label"], str) or not param["label"].strip()):
                issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.label", "Parameter label must be a non-empty string"))
            pid_param = param.get("id")
            if not isinstance(pid_param, str) or not PARAM_ID_RE.match(pid_param):
                issues.append(ValidationIssue("INVALID_ID", f"{ppath}.id", "Invalid parameter id"))
            elif pid_param in param_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{ppath}.id", f"Duplicate parameter id '{pid_param}'"))
            else:
                param_ids.add(pid_param)

            ptype = param.get("type")
            pval = param.get("value")
            if ptype not in ALLOWED_PARAM_TYPES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.type", f"Parameter type must be one of {sorted(ALLOWED_PARAM_TYPES)}"))
            else:
                if ptype == "float" and not is_number(pval):
                    issues.append(ValidationIssue("PARAM_TYPE_MISMATCH", f"{ppath}.value", "Expected numeric value for float parameter"))
                elif ptype == "int" and not is_int(pval):
                    issues.append(ValidationIssue("PARAM_TYPE_MISMATCH", f"{ppath}.value", "Expected integer value for int parameter"))
                elif ptype == "bool" and not isinstance(pval, bool):
                    issues.append(ValidationIssue("PARAM_TYPE_MISMATCH", f"{ppath}.value", "Expected boolean value for bool parameter"))
                elif ptype == "enum" and not (isinstance(pval, str) or is_number(pval)):
                    issues.append(ValidationIssue("PARAM_TYPE_MISMATCH", f"{ppath}.value", "Expected string or number for enum parameter"))

            pmin = param.get("min")
            pmax = param.get("max")
            if pmin is not None and not is_number(pmin):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.min", "Parameter min must be numeric"))
                pmin = None
            if pmax is not None and not is_number(pmax):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.max", "Parameter max must be numeric"))
                pmax = None
            if pmin is not None and pmax is not None and float(pmin) > float(pmax):
                issues.append(ValidationIssue("INVALID_RANGE", ppath, f"Parameter min ({pmin}) > max ({pmax})"))
            if is_number(pval):
                if pmin is not None and float(pval) < float(pmin) - EPS:
                    issues.append(ValidationIssue("PARAM_OUT_OF_RANGE", f"{ppath}.value", f"Parameter value {pval} < min {pmin}"))
                if pmax is not None and float(pval) > float(pmax) + EPS:
                    issues.append(ValidationIssue("PARAM_OUT_OF_RANGE", f"{ppath}.value", f"Parameter value {pval} > max {pmax}"))
            if "step" in param and (not is_number(param["step"]) or float(param["step"]) <= 0.0):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.step", "Parameter step must be > 0"))
            if "choices" in param:
                ch = param["choices"]
                if not isinstance(ch, list) or len(ch) == 0:
                    issues.append(ValidationIssue("INVALID_LIST", f"{ppath}.choices", "choices must be a non-empty array"))
                elif pval not in ch:
                    issues.append(ValidationIssue("PARAM_OUT_OF_RANGE", f"{ppath}.value", f"Parameter value {pval!r} not in choices {ch!r}"))
            if "locked" in param and not isinstance(param["locked"], bool):
                issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.locked", "locked must be a boolean"))
            if "ui_widget" in param and param["ui_widget"] not in ALLOWED_UI_WIDGETS:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.ui_widget", f"ui_widget must be one of {sorted(ALLOWED_UI_WIDGETS)}"))
            aparts = param.get("affects_parts", [])
            if not isinstance(aparts, list) or not all(isinstance(x, str) for x in aparts):
                issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.affects_parts", "affects_parts must be an array of part IDs"))
            else:
                for aidx, apid in enumerate(aparts):
                    param_part_refs.append((f"{ppath}.affects_parts[{aidx}]", apid))

    # Datums (v1.2+)
    datum_ids: set[str] = set()
    datum_part_refs: list[tuple[str, str]] = []
    datums = data.get("datums", [])
    if not isinstance(datums, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.datums", "datums must be an array"))
    else:
        for idx, dm in enumerate(datums):
            dpath = f"$.datums[{idx}]"
            if not isinstance(dm, dict):
                issues.append(ValidationIssue("INVALID_TYPE", dpath, "Datum entry must be an object"))
                continue
            check_allowed_keys(
                dm,
                {"id", "kind", "expression", "breakpoints", "axis", "offset", "count", "offset_deg", "origin", "direction", "affects_parts", "label", "description"},
                {"id", "kind"},
                dpath,
                issues,
            )
            if "label" in dm and (not isinstance(dm["label"], str) or not dm["label"].strip()):
                issues.append(ValidationIssue("INVALID_TYPE", f"{dpath}.label", "Datum label must be a non-empty string"))
            did = dm.get("id")
            if not isinstance(did, str) or not PARAM_ID_RE.match(did):
                issues.append(ValidationIssue("INVALID_ID", f"{dpath}.id", "Invalid datum id"))
            elif did in datum_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{dpath}.id", f"Duplicate datum id '{did}'"))
            else:
                datum_ids.add(did)
            if dm.get("kind") not in ALLOWED_DATUM_KINDS:
                issues.append(ValidationIssue("INVALID_ENUM", f"{dpath}.kind", f"Datum kind must be one of {sorted(ALLOWED_DATUM_KINDS)}"))
            if "expression" in dm:
                if not isinstance(dm["expression"], str) or not dm["expression"].strip():
                    issues.append(ValidationIssue("INVALID_TYPE", f"{dpath}.expression", "expression must be a non-empty string"))
                else:
                    _validate_safe_expression_ast(dm["expression"], f"{dpath}.expression", issues)
            if "breakpoints" in dm:
                bps = dm["breakpoints"]
                if not isinstance(bps, list) or len(bps) < 2:
                    issues.append(ValidationIssue("INVALID_DATUM_BREAKPOINTS", f"{dpath}.breakpoints", "breakpoints must have >= 2 [x, y] pairs"))
                else:
                    prev_x: float | None = None
                    for bidx, pt in enumerate(bps):
                        if not isinstance(pt, list) or len(pt) != 2 or not all(is_number(v) for v in pt):
                            issues.append(ValidationIssue("INVALID_DATUM_BREAKPOINTS", f"{dpath}.breakpoints[{bidx}]", "Each breakpoint must be [x, y]"))
                            break
                        if prev_x is not None and float(pt[0]) <= prev_x + EPS:
                            issues.append(ValidationIssue("INVALID_DATUM_BREAKPOINTS", f"{dpath}.breakpoints[{bidx}]", "Breakpoint x coordinates must be strictly increasing"))
                            break
                        prev_x = float(pt[0])
            if "axis" in dm and dm["axis"] not in AXIS_TO_INDEX:
                issues.append(ValidationIssue("INVALID_ENUM", f"{dpath}.axis", "Datum axis must be X, Y, or Z"))
            if "offset" in dm and not is_number(dm["offset"]):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{dpath}.offset", "Datum offset must be numeric"))
            if "count" in dm and (not is_int(dm["count"]) or not (1 <= dm["count"] <= 10000)):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{dpath}.count", "Datum count must be in [1, 10000]"))
            if "offset_deg" in dm and not is_number(dm["offset_deg"]):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{dpath}.offset_deg", "Datum offset_deg must be numeric"))
            if "origin" in dm:
                _validate_vec3(dm["origin"], f"{dpath}.origin", issues)
            if "direction" in dm:
                ddir = _validate_vec3(dm["direction"], f"{dpath}.direction", issues)
                if ddir is not None and math.sqrt(sum(v * v for v in ddir)) <= EPS:
                    issues.append(ValidationIssue("ZERO_NORMAL", f"{dpath}.direction", "Datum direction cannot be zero"))
            daparts = dm.get("affects_parts", [])
            if not isinstance(daparts, list) or not all(isinstance(x, str) for x in daparts):
                issues.append(ValidationIssue("INVALID_TYPE", f"{dpath}.affects_parts", "affects_parts must be an array of part IDs"))
            else:
                for aidx, apid in enumerate(daparts):
                    datum_part_refs.append((f"{dpath}.affects_parts[{aidx}]", apid))

    # Materials
    material_ids: set[str] = set()
    materials = data.get("materials")
    if not isinstance(materials, list) or len(materials) == 0:
        issues.append(ValidationIssue("INVALID_LIST", "$.materials", "materials must be a non-empty array"))
    else:
        for idx, mat in enumerate(materials):
            mpath = f"$.materials[{idx}]"
            if not isinstance(mat, dict):
                issues.append(ValidationIssue("INVALID_TYPE", mpath, "Material entry must be an object"))
                continue
            check_allowed_keys(
                mat,
                {
                    "id",
                    "name",
                    "finish",
                    "base_color_hex",
                    "metallic",
                    "roughness",
                    "transmission",
                    "ior",
                    "coat_weight",
                    "emission_color_hex",
                    "emission_strength",
                    "decal_slot",
                    "density_kg_m3",
                    "youngs_modulus_gpa",
                    "poisson_ratio",
                    "yield_strength_mpa",
                    "thermal_conductivity_w_mk",
                },
                {"id", "name", "finish"},
                mpath,
                issues,
            )
            mid = mat.get("id")
            if not isinstance(mid, str) or not SHORT_ID_RE.match(mid):
                issues.append(ValidationIssue("INVALID_ID", f"{mpath}.id", "Invalid material id"))
            elif mid in material_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{mpath}.id", f"Duplicate material id '{mid}'"))
            else:
                material_ids.add(mid)
            for hfield in ("base_color_hex", "emission_color_hex"):
                if hfield in mat and (not isinstance(mat[hfield], str) or not HEX_COLOR_RE.match(mat[hfield])):
                    issues.append(ValidationIssue("INVALID_HEX_COLOR", f"{mpath}.{hfield}", f"Invalid hex color for {hfield}"))
            for pfield in ("metallic", "roughness", "transmission", "coat_weight"):
                if pfield in mat and (not is_number(mat[pfield]) or not (0.0 <= float(mat[pfield]) <= 1.0)):
                    issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.{pfield}", f"{pfield} must be in [0, 1]"))
            if "ior" in mat and (not is_number(mat["ior"]) or not (1.0 <= float(mat["ior"]) <= 3.0)):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.ior", "ior must be in [1.0, 3.0]"))
            if "emission_strength" in mat and (not is_number(mat["emission_strength"]) or float(mat["emission_strength"]) < 0.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.emission_strength", "emission_strength must be >= 0"))
            if "decal_slot" in mat and (not isinstance(mat["decal_slot"], str) or not mat["decal_slot"].strip()):
                issues.append(ValidationIssue("INVALID_TYPE", f"{mpath}.decal_slot", "decal_slot must be a non-empty string"))
            for pos_phys in ("density_kg_m3", "youngs_modulus_gpa", "yield_strength_mpa"):
                if pos_phys in mat and (not is_number(mat[pos_phys]) or float(mat[pos_phys]) <= 0.0):
                    issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.{pos_phys}", f"{pos_phys} must be > 0"))
            if "poisson_ratio" in mat and (not is_number(mat["poisson_ratio"]) or not (0.0 <= float(mat["poisson_ratio"]) < 0.5)):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.poisson_ratio", "poisson_ratio must be in [0, 0.5)"))
            if "thermal_conductivity_w_mk" in mat and (not is_number(mat["thermal_conductivity_w_mk"]) or float(mat["thermal_conductivity_w_mk"]) < 0.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{mpath}.thermal_conductivity_w_mk", "thermal_conductivity_w_mk must be >= 0"))

    # Interfaces
    interface_ids: set[str] = set()
    interface_tolerances: dict[str, float] = {}
    interface_part_refs: list[tuple[str, str]] = []
    interfaces = data.get("interfaces", [])
    if not isinstance(interfaces, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.interfaces", "interfaces must be an array"))
    else:
        for idx, iface in enumerate(interfaces):
            ipath = f"$.interfaces[{idx}]"
            if not isinstance(iface, dict):
                issues.append(ValidationIssue("INVALID_TYPE", ipath, "Interface entry must be an object"))
                continue
            check_allowed_keys(
                iface,
                {"id", "position", "normal", "tolerance", "interface_type", "mate_type", "owner_part_id", "mating_part_id", "description"},
                {"id", "position", "normal", "tolerance"},
                ipath,
                issues,
            )
            iid = iface.get("id")
            if not isinstance(iid, str) or not IFACE_ID_RE.match(iid):
                issues.append(ValidationIssue("INVALID_ID", f"{ipath}.id", "Interface id must start with 'iface_'"))
            elif iid in interface_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{ipath}.id", f"Duplicate interface id '{iid}'"))
            else:
                interface_ids.add(iid)
            _validate_vec3(iface.get("position"), f"{ipath}.position", issues)
            normal = _validate_vec3(iface.get("normal"), f"{ipath}.normal", issues)
            if normal is not None and math.sqrt(sum(v * v for v in normal)) <= EPS:
                issues.append(ValidationIssue("ZERO_NORMAL", f"{ipath}.normal", "Interface normal vector cannot be zero"))
            tol = iface.get("tolerance")
            if not is_number(tol) or float(tol) < 0:
                issues.append(ValidationIssue("INVALID_NUMBER", f"{ipath}.tolerance", "tolerance must be >= 0"))
            elif isinstance(iid, str) and iid in interface_ids:
                interface_tolerances[iid] = float(tol)
            if "interface_type" in iface and iface["interface_type"] not in ALLOWED_INTERFACE_TYPES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ipath}.interface_type", f"interface_type must be one of {sorted(ALLOWED_INTERFACE_TYPES)}"))
            if "mate_type" in iface and iface["mate_type"] not in ALLOWED_MATE_TYPES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ipath}.mate_type", f"mate_type must be one of {sorted(ALLOWED_MATE_TYPES)}"))
            for pkey in ("owner_part_id", "mating_part_id"):
                if pkey in iface:
                    if not isinstance(iface[pkey], str) or not ID_RE.match(iface[pkey]):
                        issues.append(ValidationIssue("INVALID_ID", f"{ipath}.{pkey}", f"Invalid {pkey}"))
                    else:
                        interface_part_refs.append((f"{ipath}.{pkey}", iface[pkey]))

    # Quality gates
    total_tri_budget: int | None = None
    qg = data.get("quality_gates")
    if isinstance(qg, dict):
        check_allowed_keys(
            qg,
            {"max_blind_rounds", "max_subagent_calls", "total_triangle_budget", "hero_triangle_budget"},
            {"max_blind_rounds", "max_subagent_calls", "total_triangle_budget"},
            "$.quality_gates",
            issues,
        )
        mbr = qg.get("max_blind_rounds")
        if not is_int(mbr) or not (1 <= mbr <= 5):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.quality_gates.max_blind_rounds", "max_blind_rounds must be an integer in [1, 5]"))
        msc = qg.get("max_subagent_calls")
        if not is_int(msc) or not (1 <= msc <= 500):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.quality_gates.max_subagent_calls", "max_subagent_calls must be an integer in [1, 500]"))
        ttb = qg.get("total_triangle_budget")
        if not is_int(ttb) or ttb < 100:
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.quality_gates.total_triangle_budget", "total_triangle_budget must be an integer >= 100"))
        else:
            total_tri_budget = ttb
        if "hero_triangle_budget" in qg and (not is_int(qg["hero_triangle_budget"]) or qg["hero_triangle_budget"] < 100):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.quality_gates.hero_triangle_budget", "hero_triangle_budget must be an integer >= 100"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.quality_gates", "quality_gates must be an object"))

    # Sections and parts
    section_ids: set[str] = set()
    parts_map: dict[str, dict[str, Any]] = {}
    sections = data.get("sections")
    if not isinstance(sections, list) or len(sections) == 0:
        issues.append(ValidationIssue("INVALID_LIST", "$.sections", "sections must be a non-empty array"))
    else:
        for sidx, sec in enumerate(sections):
            spath = f"$.sections[{sidx}]"
            if not isinstance(sec, dict):
                issues.append(ValidationIssue("INVALID_TYPE", spath, "Section must be an object"))
                continue
            check_allowed_keys(sec, {"id", "name", "script_file", "envelope", "parts"}, {"id", "name", "script_file", "envelope", "parts"}, spath, issues)
            sid = sec.get("id")
            if not isinstance(sid, str) or not SECTION_ID_RE.match(sid):
                issues.append(ValidationIssue("INVALID_ID", f"{spath}.id", "Section id must match ^[0-9]{2}_[a-z0-9_]{1,60}$"))
            elif sid in section_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{spath}.id", f"Duplicate section id '{sid}'"))
            else:
                section_ids.add(sid)

            sfile = sec.get("script_file")
            if not isinstance(sfile, str) or not PY_REL_PATH_RE.match(sfile) or ".." in sfile.split("/"):
                issues.append(ValidationIssue("INVALID_SCRIPT_PATH", f"{spath}.script_file", "script_file must be a relative .py path"))

            env = _validate_bounds(sec.get("envelope"), f"{spath}.envelope", issues)
            if env is not None and global_bounds is not None:
                emin, emax = _to_aabb(env)
                gmin, gmax = _to_aabb(global_bounds)
                viols = _aabb_contains(gmin, gmax, emin, emax)
                if viols:
                    issues.append(
                        ValidationIssue(
                            "ENVELOPE_OUT_OF_GLOBAL_BOUNDS",
                            f"{spath}.envelope",
                            f"Section '{sid}' envelope exceeds global_bounds on: {', '.join(viols)}",
                        )
                    )

            sec_parts = sec.get("parts")
            if not isinstance(sec_parts, list) or len(sec_parts) == 0:
                issues.append(ValidationIssue("INVALID_LIST", f"{spath}.parts", "Section parts must be a non-empty array"))
                continue

            for pidx, part in enumerate(sec_parts):
                ppath = f"{spath}.parts[{pidx}]"
                if not isinstance(part, dict):
                    issues.append(ValidationIssue("INVALID_TYPE", ppath, "Part must be an object"))
                    continue
                check_allowed_keys(
                    part,
                    {
                        "id",
                        "name",
                        "bounds",
                        "material_id",
                        "material_slots",
                        "depends_on",
                        "interface_refs",
                        "allowed_overlaps",
                        "clearance_min",
                        "triangle_budget",
                        "hero_triangle_budget",
                        "pivot",
                        "array_pattern",
                        "structural_role",
                        "param_refs",
                        "drawing_hints",
                    },
                    {"id", "name", "bounds", "material_id", "depends_on"},
                    ppath,
                    issues,
                )
                pid = part.get("id")
                if not isinstance(pid, str) or not ID_RE.match(pid):
                    issues.append(ValidationIssue("INVALID_ID", f"{ppath}.id", "Invalid part id"))
                    continue
                if pid in parts_map:
                    issues.append(ValidationIssue("DUPLICATE_ID", f"{ppath}.id", f"Duplicate part id '{pid}'"))
                    continue

                pbounds = _validate_bounds(part.get("bounds"), f"{ppath}.bounds", issues)
                if pbounds is not None and env is not None:
                    pmin, pmax = _to_aabb(pbounds)
                    emin, emax = _to_aabb(env)
                    viols = _aabb_contains(emin, emax, pmin, pmax)
                    if viols:
                        issues.append(
                            ValidationIssue(
                                "PART_OUT_OF_ENVELOPE",
                                f"{ppath}.bounds",
                                f"Part '{pid}' exceeds section '{sid}' envelope on: {', '.join(viols)}",
                            )
                        )

                mat_id = part.get("material_id")
                if mat_id not in material_ids:
                    issues.append(ValidationIssue("UNKNOWN_MATERIAL_REF", f"{ppath}.material_id", f"Unknown material_id '{mat_id}'"))

                mslots = part.get("material_slots", [])
                if not isinstance(mslots, list) or not all(isinstance(m, str) for m in mslots):
                    issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.material_slots", "material_slots must be an array of material IDs"))
                else:
                    for midx, mref in enumerate(mslots):
                        if mref not in material_ids:
                            issues.append(ValidationIssue("UNKNOWN_MATERIAL_REF", f"{ppath}.material_slots[{midx}]", f"Unknown material_slot '{mref}'"))

                if "pivot" in part:
                    _validate_vec3(part["pivot"], f"{ppath}.pivot", issues)

                if "hero_triangle_budget" in part and (not is_int(part["hero_triangle_budget"]) or part["hero_triangle_budget"] < 4):
                    issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.hero_triangle_budget", "hero_triangle_budget must be integer >= 4"))

                if "structural_role" in part and part["structural_role"] not in ALLOWED_STRUCTURAL_ROLES:
                    issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.structural_role", f"structural_role must be one of {sorted(ALLOWED_STRUCTURAL_ROLES)}"))

                if "param_refs" in part:
                    prefs = part["param_refs"]
                    if not isinstance(prefs, list) or not all(isinstance(r, str) for r in prefs):
                        issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.param_refs", "param_refs must be an array of parameter IDs"))
                    else:
                        for pr_idx, pref in enumerate(prefs):
                            if pref not in param_ids:
                                issues.append(ValidationIssue("UNKNOWN_PARAM_REF", f"{ppath}.param_refs[{pr_idx}]", f"Unknown parameter ref '{pref}'"))

                if "drawing_hints" in part:
                    dh = part["drawing_hints"]
                    if not isinstance(dh, dict):
                        issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.drawing_hints", "drawing_hints must be an object"))
                    else:
                        check_allowed_keys(
                            dh,
                            {"profile_2d", "radial_symmetry", "cutaway_hatch", "elevation_datums", "section_plane"},
                            set(),
                            f"{ppath}.drawing_hints",
                            issues,
                        )
                        if "profile_2d" in dh and dh["profile_2d"] not in ALLOWED_DRAWING_PROFILES:
                            issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.drawing_hints.profile_2d", f"profile_2d must be one of {sorted(ALLOWED_DRAWING_PROFILES)}"))
                        if "radial_symmetry" in dh and (not is_int(dh["radial_symmetry"]) or not (1 <= dh["radial_symmetry"] <= 360)):
                            issues.append(ValidationIssue("OUT_OF_RANGE", f"{ppath}.drawing_hints.radial_symmetry", "radial_symmetry must be in [1, 360]"))
                        if "cutaway_hatch" in dh and not isinstance(dh["cutaway_hatch"], bool):
                            issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.drawing_hints.cutaway_hatch", "cutaway_hatch must be boolean"))
                        if "elevation_datums" in dh:
                            ed = dh["elevation_datums"]
                            if not isinstance(ed, list) or not all(is_number(x) for x in ed):
                                issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.drawing_hints.elevation_datums", "elevation_datums must be a numeric array"))
                        if "section_plane" in dh and dh["section_plane"] not in ALLOWED_SECTION_PLANES:
                            issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.drawing_hints.section_plane", f"section_plane must be one of {sorted(ALLOWED_SECTION_PLANES)}"))

                if "array_pattern" in part:
                    ap = part["array_pattern"]
                    if not isinstance(ap, dict):
                        issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.array_pattern", "array_pattern must be an object"))
                    else:
                        check_allowed_keys(ap, {"type", "count", "spacing", "axis", "radius"}, {"type", "count"}, f"{ppath}.array_pattern", issues)
                        if ap.get("type") not in {"linear", "grid", "circular", "mirror"}:
                            issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.array_pattern.type", "Invalid array_pattern type"))
                        if not is_int(ap.get("count")) or not (1 <= ap["count"] <= 10000):
                            issues.append(ValidationIssue("OUT_OF_RANGE", f"{ppath}.array_pattern.count", "array_pattern.count must be in [1, 10000]"))
                        if "spacing" in ap:
                            _validate_vec3(ap["spacing"], f"{ppath}.array_pattern.spacing", issues)
                        if "axis" in ap and ap["axis"] not in AXIS_TO_INDEX:
                            issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.array_pattern.axis", "array_pattern.axis must be X, Y, or Z"))
                        if "radius" in ap and (not is_number(ap["radius"]) or float(ap["radius"]) < 0):
                            issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.array_pattern.radius", "array_pattern.radius must be >= 0"))

                deps = part.get("depends_on")
                if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
                    issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.depends_on", "depends_on must be an array of strings"))
                    deps = []

                irefs = part.get("interface_refs", [])
                if not isinstance(irefs, list) or not all(isinstance(r, str) for r in irefs):
                    issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.interface_refs", "interface_refs must be an array of strings"))
                    irefs = []
                else:
                    for r in irefs:
                        if r not in interface_ids:
                            issues.append(ValidationIssue("UNKNOWN_INTERFACE_REF", f"{ppath}.interface_refs", f"Unknown interface_ref '{r}'"))

                overlaps_raw = part.get("allowed_overlaps", [])
                overlap_ids: set[str] = set()
                typed_overlaps: dict[str, dict[str, Any]] = {}
                untyped_overlap_count_part = 0
                if not isinstance(overlaps_raw, list):
                    issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.allowed_overlaps", "allowed_overlaps must be an array"))
                else:
                    for oidx, item in enumerate(overlaps_raw):
                        opath = f"{ppath}.allowed_overlaps[{oidx}]"
                        if isinstance(item, str) and item.strip():
                            overlap_ids.add(item)
                            untyped_overlap_count_part += 1
                        elif isinstance(item, dict):
                            check_allowed_keys(
                                item,
                                {"part_id", "reason", "r_in", "r_out", "phase_pitch_deg", "phase_offset_deg", "z_range", "note"},
                                {"part_id", "reason"},
                                opath,
                                issues,
                            )
                            opid = item.get("part_id")
                            oreason = item.get("reason")
                            if not isinstance(opid, str) or not ID_RE.match(opid):
                                issues.append(ValidationIssue("INVALID_ID", f"{opath}.part_id", "Invalid overlap exemption part_id"))
                            else:
                                overlap_ids.add(opid)
                                typed_overlaps[opid] = item
                            if oreason not in ALLOWED_OVERLAP_REASONS:
                                issues.append(
                                    ValidationIssue(
                                        "INVALID_ENUM",
                                        f"{opath}.reason",
                                        f"Overlap exemption reason must be one of {sorted(ALLOWED_OVERLAP_REASONS)}",
                                    )
                                )
                            r_in = item.get("r_in")
                            r_out = item.get("r_out")
                            if r_in is not None and (not is_number(r_in) or float(r_in) < 0.0):
                                issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", f"{opath}.r_in", "r_in must be >= 0"))
                            if r_out is not None and (not is_number(r_out) or float(r_out) <= 0.0):
                                issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", f"{opath}.r_out", "r_out must be > 0"))
                            if is_number(r_in) and is_number(r_out) and float(r_in) >= float(r_out) - EPS:
                                issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", opath, f"concentric r_in ({r_in}) must be < r_out ({r_out})"))
                            if "phase_pitch_deg" in item and (not is_number(item["phase_pitch_deg"]) or float(item["phase_pitch_deg"]) <= 0.0):
                                issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", f"{opath}.phase_pitch_deg", "phase_pitch_deg must be > 0"))
                            if "phase_offset_deg" in item and not is_number(item["phase_offset_deg"]):
                                issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", f"{opath}.phase_offset_deg", "phase_offset_deg must be numeric"))
                            if "z_range" in item:
                                zr = item["z_range"]
                                if not isinstance(zr, list) or len(zr) != 2 or not all(is_number(v) for v in zr) or float(zr[0]) >= float(zr[1]) - EPS:
                                    issues.append(ValidationIssue("INVALID_OVERLAP_EXEMPTION", f"{opath}.z_range", "z_range must be [z_min, z_max] with z_min < z_max"))
                        else:
                            issues.append(ValidationIssue("INVALID_TYPE", opath, "allowed_overlaps item must be a part_id string or typed exemption object"))

                cmin = part.get("clearance_min", 0.0)
                if not is_number(cmin) or float(cmin) < 0:
                    issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.clearance_min", "clearance_min must be >= 0"))
                    cmin = 0.0

                tbudget = part.get("triangle_budget")
                if tbudget is not None and (not is_int(tbudget) or tbudget < 4):
                    issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.triangle_budget", "triangle_budget must be integer >= 4"))
                    tbudget = None

                parts_map[pid] = {
                    "id": pid,
                    "section_id": sid,
                    "path": ppath,
                    "bounds": pbounds,
                    "depends_on": deps,
                    "interface_refs": irefs,
                    "allowed_overlaps": overlap_ids,
                    "typed_overlaps": typed_overlaps,
                    "untyped_overlap_count": untyped_overlap_count_part,
                    "clearance_min": float(cmin),
                    "triangle_budget": tbudget,
                    "structural_role": part.get("structural_role"),
                }

    # Cross-check parameter/datum/interface part references
    for ref_path, ref_pid in param_part_refs + datum_part_refs + interface_part_refs:
        if ref_pid not in parts_map:
            issues.append(ValidationIssue("UNKNOWN_PART_REF", ref_path, f"References unknown part '{ref_pid}'"))

    # Validate articulations (kinematic joints & check states)
    articulations = data.get("articulations", [])
    if not isinstance(articulations, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.articulations", "articulations must be an array"))
    else:
        art_ids: set[str] = set()
        for aidx, art in enumerate(articulations):
            apath = f"$.articulations[{aidx}]"
            if not isinstance(art, dict):
                issues.append(ValidationIssue("INVALID_TYPE", apath, "Articulation must be an object"))
                continue
            check_allowed_keys(
                art,
                {"id", "part_id", "joint_type", "axis", "pivot", "min_value", "max_value", "check_states"},
                {"id", "part_id", "joint_type", "axis", "pivot", "min_value", "max_value", "check_states"},
                apath,
                issues,
            )
            aid = art.get("id")
            if not isinstance(aid, str) or not ID_RE.match(aid):
                issues.append(ValidationIssue("INVALID_ID", f"{apath}.id", "Invalid articulation id"))
            elif aid in art_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{apath}.id", f"Duplicate articulation id '{aid}'"))
            else:
                art_ids.add(aid)
            apid = art.get("part_id")
            if apid not in parts_map:
                issues.append(ValidationIssue("UNKNOWN_PART_REF", f"{apath}.part_id", f"Articulation references unknown part '{apid}'"))
            if art.get("joint_type") not in {"revolute", "prismatic"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{apath}.joint_type", "joint_type must be 'revolute' or 'prismatic'"))
            ax = _validate_vec3(art.get("axis"), f"{apath}.axis", issues)
            if ax is not None and math.sqrt(sum(v * v for v in ax)) <= EPS:
                issues.append(ValidationIssue("ZERO_NORMAL", f"{apath}.axis", "Articulation axis cannot be zero"))
            _validate_vec3(art.get("pivot"), f"{apath}.pivot", issues)
            min_v, max_v = art.get("min_value"), art.get("max_value")
            if not is_number(min_v) or not is_number(max_v) or float(min_v) > float(max_v):
                issues.append(ValidationIssue("INVALID_RANGE", apath, "articulation min_value must be <= max_value"))
            else:
                states = art.get("check_states")
                if not isinstance(states, list) or len(states) == 0 or not all(is_number(s) for s in states):
                    issues.append(ValidationIssue("INVALID_LIST", f"{apath}.check_states", "check_states must be a non-empty numeric array"))
                else:
                    for sidx, sv in enumerate(states):
                        if not (float(min_v) - EPS <= float(sv) <= float(max_v) + EPS):
                            issues.append(
                                ValidationIssue(
                                    "ARTICULATION_STATE_OUT_OF_RANGE",
                                    f"{apath}.check_states[{sidx}]",
                                    f"Check state {sv} outside [{min_v}, {max_v}]",
                                )
                            )

    # Referential checks for depends_on & allowed_overlaps + DAG cycle check
    dag_graph: dict[str, list[str]] = {pid: [] for pid in parts_map}
    for pid, pinfo in parts_map.items():
        for dep in pinfo["depends_on"]:
            if dep in parts_map:
                dag_graph[pid].append(dep)
            elif dep in interface_ids:
                continue
            else:
                issues.append(ValidationIssue("UNKNOWN_DEPENDENCY_REF", f"{pinfo['path']}.depends_on", f"Part '{pid}' depends_on unknown target '{dep}'"))
        for ov in pinfo["allowed_overlaps"]:
            if ov not in parts_map or ov == pid:
                issues.append(ValidationIssue("INVALID_OVERLAP_REF", f"{pinfo['path']}.allowed_overlaps", f"Invalid allowed_overlaps ref '{ov}' on part '{pid}'"))

    for cycle in _detect_cycles(dag_graph):
        issues.append(ValidationIssue("DAG_CYCLE", "$.sections", f"Dependency cycle detected: {' -> '.join(cycle)}"))

    # Heavy machinery load-path connectivity check (all structural parts must connect to a ground_base)
    if data.get("domain_profile") == "heavy_machinery":
        ground_bases = [pid for pid, pinfo in parts_map.items() if pinfo.get("structural_role") == "ground_base"]
        if ground_bases:
            adj: dict[str, set[str]] = {pid: set() for pid in parts_map}
            iface_members: dict[str, list[str]] = {}
            for pid, pinfo in parts_map.items():
                for dep in pinfo["depends_on"]:
                    if dep in parts_map:
                        adj[pid].add(dep)
                        adj[dep].add(pid)
                for iref in pinfo.get("interface_refs", []):
                    iface_members.setdefault(iref, []).append(pid)
            for members in iface_members.values():
                for i_m, ma in enumerate(members):
                    for mb in members[i_m + 1 :]:
                        adj[ma].add(mb)
                        adj[mb].add(ma)
            visited: set[str] = set(ground_bases)
            stack = list(ground_bases)
            while stack:
                cur = stack.pop()
                for nxt in adj[cur]:
                    if nxt not in visited:
                        visited.add(nxt)
                        stack.append(nxt)
            for pid, pinfo in sorted(parts_map.items()):
                if pinfo.get("structural_role") == "cosmetic":
                    continue
                if pid not in visited:
                    issues.append(
                        ValidationIssue(
                            "LOAD_PATH_DISCONNECTED",
                            pinfo["path"],
                            f"Heavy-machinery part '{pid}' has no dependency/interface structural load path to any ground_base",
                        )
                    )

    # Pairwise static collision & clearance checks + typed overlap exemption verification
    part_ids = sorted(parts_map.keys())
    pair_checks = 0
    for i in range(len(part_ids)):
        p1 = parts_map[part_ids[i]]
        if p1["bounds"] is None:
            continue
        for j in range(i + 1, len(part_ids)):
            p2 = parts_map[part_ids[j]]
            if p2["bounds"] is None:
                continue
            ov_12 = p1["typed_overlaps"].get(p2["id"])
            ov_21 = p2["typed_overlaps"].get(p1["id"])
            if p2["id"] in p1["allowed_overlaps"] or p1["id"] in p2["allowed_overlaps"]:
                # Verify typed overlap exemptions mathematically so exemptions cannot mask real same-phase/cavity collisions
                if ov_12 and ov_21:
                    if ov_12.get("reason") == "angular_interleave" and ov_21.get("reason") == "angular_interleave":
                        pitch1 = ov_12.get("phase_pitch_deg")
                        pitch2 = ov_21.get("phase_pitch_deg")
                        off1 = ov_12.get("phase_offset_deg", 0.0)
                        off2 = ov_21.get("phase_offset_deg", 0.0)
                        if is_number(pitch1) and is_number(pitch2) and abs(float(pitch1) - float(pitch2)) <= 1e-6:
                            pitch = float(pitch1)
                            phase_diff = abs((float(off1) - float(off2)) % pitch)
                            phase_dist = min(phase_diff, pitch - phase_diff)
                            zr1 = ov_12.get("z_range")
                            zr2 = ov_21.get("z_range")
                            z_overlaps = True
                            if isinstance(zr1, list) and len(zr1) == 2 and isinstance(zr2, list) and len(zr2) == 2:
                                z_overlaps = max(float(zr1[0]), float(zr2[0])) < min(float(zr1[1]), float(zr2[1])) - EPS
                            if phase_dist <= 1e-3 and z_overlaps:
                                issues.append(
                                    ValidationIssue(
                                        "INVALID_OVERLAP_EXEMPTION",
                                        f"{p1['path']}<->{p2['path']}",
                                        f"angular_interleave exemption between '{p1['id']}' and '{p2['id']}' has identical phase ({off1} vs {off2} deg, pitch={pitch}) in overlapping Z range",
                                    )
                                )
                    if ov_12.get("reason") == "concentric_hollow" and ov_21.get("reason") == "concentric_hollow":
                        r1_in, r1_out = ov_12.get("r_in"), ov_12.get("r_out")
                        r2_in, r2_out = ov_21.get("r_in"), ov_21.get("r_out")
                        if all(is_number(v) for v in (r1_in, r1_out, r2_in, r2_out)):
                            rad_overlap = max(float(r1_in), float(r2_in)) < min(float(r1_out), float(r2_out)) - EPS
                            zr1 = ov_12.get("z_range")
                            zr2 = ov_21.get("z_range")
                            z_overlaps = True
                            if isinstance(zr1, list) and len(zr1) == 2 and isinstance(zr2, list) and len(zr2) == 2:
                                z_overlaps = max(float(zr1[0]), float(zr2[0])) < min(float(zr1[1]), float(zr2[1])) - EPS
                            if rad_overlap and z_overlaps:
                                issues.append(
                                    ValidationIssue(
                                        "INVALID_OVERLAP_EXEMPTION",
                                        f"{p1['path']}<->{p2['path']}",
                                        f"concentric_hollow exemptions between '{p1['id']}' and '{p2['id']}' have overlapping radial shells [{r1_in},{r1_out}] vs [{r2_in},{r2_out}]",
                                    )
                                )
                for ov in (ov_12, ov_21):
                    if ov and ov.get("reason") == "concentric_hollow" and is_number(ov.get("r_in")):
                        b1, b2 = p1["bounds"], p2["bounds"]
                        if b1["shape"] == "cylinder" and b2["shape"] == "cylinder" and b1["axis"] == b2["axis"]:
                            a = AXIS_TO_INDEX[b1["axis"]]
                            axial_gap = abs(b1["center"][a] - b2["center"][a]) - (b1["length"] + b2["length"]) / 2.0
                            if axial_gap < -EPS and min(b1["radius"], b2["radius"]) > float(ov["r_in"]) + EPS:
                                issues.append(
                                    ValidationIssue(
                                        "INVALID_OVERLAP_EXEMPTION",
                                        f"{p1['path']}<->{p2['path']}",
                                        f"concentric_hollow cavity r_in={ov['r_in']} breached by inner cylinder radius {min(b1['radius'], b2['radius'])}",
                                    )
                                )
                                break
                continue
            pair_checks += 1
            sep = _bounds_separation(p1["bounds"], p2["bounds"])
            req_clearance = max(p1["clearance_min"], p2["clearance_min"])
            if sep < -EPS:
                issues.append(
                    ValidationIssue(
                        "PART_COLLISION",
                        f"{p1['path']}<->{p2['path']}",
                        f"Static collision between '{p1['id']}' and '{p2['id']}' (penetration={-sep:.6f})",
                    )
                )
            elif req_clearance > EPS and sep < req_clearance - EPS:
                issues.append(
                    ValidationIssue(
                        "CLEARANCE_VIOLATION",
                        f"{p1['path']}<->{p2['path']}",
                        f"Clearance between '{p1['id']}' and '{p2['id']}' is {sep:.6f}, below required {req_clearance:.6f}",
                    )
                )

    # Tolerance stack-up chains (worst-case & RSS GD&T verification)
    tol_chains = data.get("tolerance_chains", [])
    tol_chains_checked = 0
    if not isinstance(tol_chains, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.tolerance_chains", "tolerance_chains must be an array"))
    else:
        seen_tc: set[str] = set()
        for tidx, tc in enumerate(tol_chains):
            tpath = f"$.tolerance_chains[{tidx}]"
            if not isinstance(tc, dict):
                issues.append(ValidationIssue("INVALID_TYPE", tpath, "tolerance_chain must be an object"))
                continue
            check_allowed_keys(tc, {"id", "interface_ids", "nominal_gap", "stackup_mode", "description"}, {"id", "interface_ids", "nominal_gap"}, tpath, issues)
            tcid = tc.get("id")
            if not isinstance(tcid, str) or not ID_RE.match(tcid):
                issues.append(ValidationIssue("INVALID_ID", f"{tpath}.id", "Invalid tolerance_chain id"))
            elif tcid in seen_tc:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{tpath}.id", f"Duplicate tolerance_chain id '{tcid}'"))
            else:
                seen_tc.add(tcid)
            mode = tc.get("stackup_mode", "worst_case")
            if mode not in {"worst_case", "rss"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{tpath}.stackup_mode", "stackup_mode must be 'worst_case' or 'rss'"))
            ngap = tc.get("nominal_gap")
            if not is_number(ngap) or float(ngap) < 0.0:
                issues.append(ValidationIssue("INVALID_NUMBER", f"{tpath}.nominal_gap", "nominal_gap must be >= 0"))
                ngap = None
            iids = tc.get("interface_ids")
            if not isinstance(iids, list) or len(iids) == 0 or not all(isinstance(x, str) for x in iids):
                issues.append(ValidationIssue("INVALID_LIST", f"{tpath}.interface_ids", "interface_ids must be a non-empty array of interface IDs"))
            else:
                tols: list[float] = []
                all_found = True
                for jidx, iid in enumerate(iids):
                    if iid not in interface_ids:
                        issues.append(ValidationIssue("UNKNOWN_INTERFACE_REF", f"{tpath}.interface_ids[{jidx}]", f"Unknown interface '{iid}'"))
                        all_found = False
                    else:
                        tols.append(interface_tolerances.get(iid, 0.0))
                if all_found and ngap is not None:
                    tol_chains_checked += 1
                    stackup = sum(tols) if mode == "worst_case" else math.sqrt(sum(t * t for t in tols))
                    if stackup > float(ngap) + EPS:
                        issues.append(
                            ValidationIssue(
                                "TOLERANCE_STACKUP_OVERFLOW",
                                tpath,
                                f"Tolerance chain '{tcid}' ({mode}) stackup {stackup:.6f} exceeds nominal_gap {float(ngap):.6f}",
                            )
                        )

    # Triangle budget roll-up
    allocated_tris = sum(p["triangle_budget"] for p in parts_map.values() if p["triangle_budget"] is not None)
    if total_tri_budget is not None and allocated_tris > total_tri_budget:
        issues.append(
            ValidationIssue(
                "TRIANGLE_BUDGET_EXCEEDED",
                "$.quality_gates.total_triangle_budget",
                f"Sum of part triangle_budget ({allocated_tris}) exceeds total_triangle_budget ({total_tri_budget})",
            )
        )

    stats = {
        "sections": len(section_ids),
        "parts": len(parts_map),
        "materials": len(material_ids),
        "interfaces": len(interface_ids),
        "tolerance_chains": tol_chains_checked,
        "parameters": len(param_ids),
        "datums": len(datum_ids),
        "typed_overlaps": sum(len(p["typed_overlaps"]) for p in parts_map.values()),
        "untyped_overlaps": sum(p["untyped_overlap_count"] for p in parts_map.values()),
        "pairwise_checks": pair_checks,
        "allocated_triangles": allocated_tris,
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SpecBuilder-3D-Agent parts.json file (L1 static gate).")
    parser.add_argument("parts_file", type=Path, help="Path to parts.json")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.parts_file)
    if load_issues:
        report = format_report("parts.schema.json", str(args.parts_file), load_issues)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    issues, stats = validate_parts_data(data)
    report = format_report("parts.schema.json", str(args.parts_file), issues, stats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
