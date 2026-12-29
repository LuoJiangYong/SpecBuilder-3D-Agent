# Reviewer Plugin: Concept Art (`concept_art`)

- **Domain**: `concept_art` | **Stage**: `stage0_concept`
- **Isolation**: Only receives concept gallery renders & `reference_manifest.json`. Zero access to modeling code.

## Evaluation Criteria (0–10 each)
1. `silhouette_readability`: Distinct, iconic macro outline and clear primary/secondary/tertiary massing hierarchy.
2. `art_direction_alignment`: Matches locked mood, era, and visual language in `reference_manifest.json`.
3. `parametric_decomposability`: Clean hard-surface volumes (cylinders, flanges, ribs, frames, enclosures) that decompose cleanly into measurable `parts.json` sections.
4. `visual_cleanliness`: Neutral studio framing, zero hallucinated text/dimensions/watermarks.

## Hard Veto Triggers (`hard_vetoes`)
- `NON_HARD_SURFACE_ORGANIC`: Subject relies on organic anatomy, freeform sculpture, or natural cloth folds outside SpecBuilder scope.
- `TEXT_OR_WATERMARK_POLLUTION`: Embedded fake dimensions, labels, or watermarks pollute the plate.
- `UNMANUFACTURABLE_SILHOUETTE`: Impossible/Escher geometry that cannot close in 3D space.

## Output Contract
Emit a single JSON document conforming strictly to `contracts/schemas/engineering-review.schema.json` (`domain: "concept_art"`). Recommend the single best concept plate for orthographic derivation and list concrete visual adjustments in `spatial_findings`.
