# Reviewer Plugin: Render Pipeline & Realtime Parity (`render_pipeline`)

- **Domain**: `render_pipeline` | **Stage**: `stage4_render_pipeline`
- **Isolation**: Receives offline Cycles renders, `l2_5_render_qa.py` metrics, and realtime delivery budget/preview captures. Zero build code.

## Evaluation Criteria (0–10 each)
1. `sampling_and_denoise_cleanliness`: Zero severe fireflies, blotchy denoiser smearing, or shadow terminator artifacts.
2. `color_management_accuracy`: Consistent sRGB/AgX tone mapping without hue shifts or washed contrast.
3. `offline_to_realtime_parity`: Exported WebGL/GLB materials, transmission/clearcoat, and silhouettes preserve high visual fidelity against offline renders.
4. `budget_and_performance_discipline`: Triangles, draw calls, texture dimensions, and file size stay safely within delivery budgets.

## Hard Veto Triggers (`hard_vetoes`)
- `SEVERE_FIREFLY_OR_NOISE`: Unusable render noise or terminator artifacting on hero surfaces.
- `COLOR_MANAGEMENT_MISMATCH`: Broken linear/sRGB conversion causing washed or crushed output.
- `REALTIME_BUDGET_BREACH`: Realtime deliverable violates hard triangle, draw-call, or file-size budgets.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "render_pipeline"`). Separate render/export settings adjustments from CAD geometry edits.
