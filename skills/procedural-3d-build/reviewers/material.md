# Reviewer Plugin: PBR Material & Surface Finish (`material`)

- **Domain**: `material` | **Stage**: `stage4_lookdev`
- **Isolation**: Blind lookdev reviewer. Receives lit material renders, close-up material renders, `part_catalog.json`, and reference imagery. Zero build code or answer keys.

## Evaluation Criteria (0–10 each)
1. `material_separation`: Adjacent metals, painted panels, elastomers, glass/optics, and emissives read distinctly at both macro and close-up distances.
2. `pbr_physical_plausibility`: Metallic/roughness response, specular roll-off, clearcoat, and IOR match real-world industrial engineering materials.
3. `scale_appropriate_finish`: Surface grain, panel wear, brushed anisotropy, and fastener contrast match physical asset scale without noisy tiling.
4. `emissive_and_optics_balance`: Glow indicators, plasma vents, screens, and optical lenses remain crisp without washing out adjacent detail.

## Hard Veto Triggers (`hard_vetoes`)
- `UNASSIGNED_DEFAULT_SHADER`: Visible parts fall back to flat grey untextured default material.
- `PLASTIC_METAL_MISMATCH`: Bare structural metal looks like glossy plastic or vice versa.
- `TEXTURE_SCALE_DISTORTION`: Severe UV stretching or macro tiling ruins material credibility.

## Output Contract
Emit strict `contracts/schemas/engineering-review.schema.json` (`domain: "material"`). Cite exact `part_id` and material slot adjustments in `spatial_findings` and `design_patches`.
