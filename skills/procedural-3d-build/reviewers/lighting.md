# Reviewer Plugin: Lighting & Visual Framing (`lighting`)

- **Domain**: `lighting` | **Stage**: `stage4_lookdev`
- **Isolation**: Receives lit material renders, `l2_5_render_qa.py` exposure metrics, and reference mood plates. Zero build code or answer keys.

## Evaluation Criteria (0–10 each)
1. `specular_readability`: Key/fill/rim lights carve bevels and metallic planes cleanly without flat plastic washout.
2. `shadow_and_dark_metal_detail`: Dark alloys preserve surface form and readable shadow gradients rather than crushing to pure black.
3. `highlight_and_exposure_control`: Zero blown-out specular clipping across emissives, brushed steel, or studio backdrop.
4. `framing_and_depth_separation`: Clean margins, crisp rim separation from background, and clear visual hierarchy.

## Hard Veto Triggers (`hard_vetoes`)
- `CRUSHED_BLACK_METAL_LOSS`: Large dark-metal zones crush to unreadable black silhouettes.
- `BLOWN_HIGHLIGHT_CLIPPING`: Overexposed highlights destroy surface detail on hero parts.
- `SUBJECT_BORDER_CLIPPING`: Subject crops against image borders.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "lighting"`). Distinguish lighting/camera issues clearly from geometry defects so Lead does not corrupt geometry to chase bad lighting.
