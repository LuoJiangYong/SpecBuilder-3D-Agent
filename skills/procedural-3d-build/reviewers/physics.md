# Reviewer Plugin: Rigid-Body Physics & Kinematics (`physics`)

- **Domain**: `physics` | **Stages**: `stage2_geometry`, `stage3_simulation`
- **Isolation**: Receives `parts.json`, physics/kinematics simulation results (`simulation-result.json`), and cutaway renders. Zero build code.

## Evaluation Criteria (0–10 each)
1. `gravity_and_cg_stability`: Center of gravity projects safely inside support polygon with adequate tip-over safety margin.
2. `structural_load_path`: All load-bearing parts trace continuous structural paths down to `ground_base` without unsupported cantilevers.
3. `kinematic_clearance`: Articulated joints (`revolute`/`prismatic`) sweep full `check_states` ranges with zero self-collision and realistic actuator travel.
4. `ground_contact_plausibility`: Wheels, tracks, feet, or foundations sit flush at the ground datum without sinking or hovering.

## Hard Veto Triggers (`hard_vetoes`)
- `UNSTABLE_CG_TIP_OVER`: Computed center of gravity falls outside support base or tip-over angle is below safety floor.
- `LOAD_PATH_BREAK`: Load-bearing structure lacks mechanical support to ground.
- `KINEMATIC_COLLISION`: Articulation check state causes real solid interpenetration.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "physics"`). Emit concrete `design_patches` (e.g., widen wheelbase, lower counterweight, increase clearance) and `spatial_overlays` pinning CG or collision hotspots.
