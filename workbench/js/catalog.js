/**
 * Contract-driven showcase asset catalog & `showcase_manifest.json` loader.
 * Allows WB-3 to discover assets, GLBs, parts.json, 2D SVG drawings, reviews,
 * and Skill 4 simulation results declaratively without hardcoding example paths.
 */

export function parseShowcaseManifest(manifestJson) {
  if (!manifestJson || typeof manifestJson !== 'object' || !Array.isArray(manifestJson.assets)) {
    return {};
  }
  const out = {};
  for (const item of manifestJson.assets) {
    if (!item || !item.asset_id) continue;
    const key = String(item.asset_id);
    const glb = item.glb || item.glb_path || '';
    const parts = item.parts_spec || item.parts || '';
    const svg = item.blueprint_svg || item.svg || '';
    const review = item.review_json || item.review || '';
    const simulation = item.simulation_result || item.physics || '';
    out[key] = {
      label: item.label || item.name || key,
      fromManifest: true,
      pagesGlb: glb,
      pagesParts: parts,
      pagesSvg: svg,
      pagesReview: review,
      pagesSimulation: simulation,
      pagesSvgRev1: item.blueprint_svg_rev1 || '',
      pagesReviewRev1: item.review_json_rev1 || '',
      glb,
      parts,
      svg,
      review,
      simulation,
      altGlb: glb,
      altParts: parts,
    };
  }
  return out;
}

export function mergeManifestIntoCatalog(baseCatalog, manifestJson) {
  const parsed = parseShowcaseManifest(manifestJson);
  const merged = {};
  for (const [k, v] of Object.entries(baseCatalog || {})) {
    merged[k] = { ...v };
  }
  for (const [k, v] of Object.entries(parsed)) {
    merged[k] = merged[k]
      ? {
        ...merged[k],
        ...Object.fromEntries(Object.entries(v).filter(([, val]) => val !== '' && val !== undefined)),
        fromManifest: true,
      }
      : v;
  }
  return merged;
}

export function syncAssetSwitcherOptions(selectEl, catalog) {
  if (!selectEl || !catalog) return;
  for (const [key, item] of Object.entries(catalog)) {
    if (!item || !item.fromManifest) continue;
    if (!selectEl.querySelector(`option[value="${key}"]`)) {
      const opt = document.createElement('option');
      opt.value = key;
      opt.textContent = item.label || key;
      selectEl.appendChild(opt);
    }
  }
}

export function resolveAssetUrls(key, catalog, env = {}) {
  const item = catalog && catalog[key];
  if (!item) return null;
  if (env.isPagesHost || item.fromManifest) {
    return {
      glb: item.pagesGlb || item.glb || '',
      parts: item.pagesParts || item.parts || '',
      svg: item.pagesSvg || item.svg || '',
      review: item.pagesReview || item.review || '',
      simulation: item.pagesSimulation || item.simulation || '',
    };
  }
  if (env.isWebGlbDir) {
    return {
      glb: item.glb || '',
      parts: item.parts || '',
      svg: item.svg || '',
      review: item.review || '',
      simulation: item.simulation || '',
    };
  }
  return {
    glb: item.altGlb || item.glb || '',
    parts: item.altParts || item.parts || '',
    svg: item.pagesSvg || item.svg || '',
    review: item.pagesReview || item.review || '',
    simulation: item.pagesSimulation || item.simulation || '',
  };
}
