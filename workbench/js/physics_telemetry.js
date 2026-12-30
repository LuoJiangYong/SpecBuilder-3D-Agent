/**
 * Contract-normalized rigid-body & kinematic telemetry adapter.
 * Supports BOTH:
 *   1. Standard Skill 4 `simulation-result.schema.json` (`summary.mass_kg`, `summary.center_of_gravity`,
 *      `summary.static_tip_over_angle_deg`, `summary.kinematic_sweeps`, `summary.inertia_diag_kg_m2`)
 *   2. Legacy `physics_summary.json` (`assembly_mass_properties.mass_effective_model_kg`, ...)
 */

export function normalizePhysicsEntry(raw) {
  if (!raw || typeof raw !== 'object') return null;

  // Case A: Standard Skill 4 simulation-result.json (either root doc or wrapped in { result: ... })
  const simDoc = (raw.summary && typeof raw.summary === 'object')
    ? raw
    : (raw.result && raw.result.summary && typeof raw.result.summary === 'object' ? raw.result : null);

  if (simDoc && simDoc.summary) {
    const s = simDoc.summary;
    const massKg = Number(s.mass_kg);
    const tipDeg = Number(s.static_tip_over_angle_deg);
    const cg = Array.isArray(s.center_of_gravity) ? s.center_of_gravity : null;
    if (Number.isFinite(massKg)) {
      return {
        format: 'simulation-result-v1',
        project_id: simDoc.project_id || '',
        mass_kg: massKg,
        tip_deg: Number.isFinite(tipDeg) ? tipDeg : null,
        cg_z_m: cg && cg.length >= 3 ? Number(cg[2]) : null,
        bearing_kpa: Number.isFinite(Number(s.ground_bearing_pressure_kpa)) ? Number(s.ground_bearing_pressure_kpa) : null,
        inertia_diag: s.inertia_diag_kg_m2 || null,
        kinematic_sweeps: Array.isArray(s.kinematic_sweeps) ? s.kinematic_sweeps : [],
      };
    }
  }

  // Case B: Legacy analyze_planetary_physics.py format
  if (raw.assembly_mass_properties && typeof raw.assembly_mass_properties === 'object') {
    const mp = raw.assembly_mass_properties;
    const massKg = Number(mp.mass_effective_model_kg);
    const tipDeg = Number(mp.static_tip_over_angle_deg);
    const cg = Array.isArray(mp.center_of_gravity_m) ? mp.center_of_gravity_m : null;
    if (Number.isFinite(massKg)) {
      return {
        format: 'legacy-physics-summary',
        project_id: raw.project_id || '',
        mass_kg: massKg,
        tip_deg: Number.isFinite(tipDeg) ? tipDeg : null,
        cg_z_m: cg && cg.length >= 3 ? Number(cg[2]) : null,
        bearing_kpa: Number.isFinite(Number(mp.ground_bearing_pressure_model_kpa)) ? Number(mp.ground_bearing_pressure_model_kpa) : null,
        inertia_diag: mp.inertia_diag_kg_m2 || null,
        kinematic_sweeps: Array.isArray(raw.kinematic_sweeps) ? raw.kinematic_sweeps : [],
      };
    }
  }

  return null;
}

export function resolvePhysicsEntry(bundle, projectKey) {
  if (!bundle || typeof bundle !== 'object') return null;

  // Single simulation-result.json loaded directly
  const direct = normalizePhysicsEntry(bundle);
  if (direct) return direct;

  // Multi-asset dictionary keyed by asset_id (e.g. { sulawesi03: ..., cn373: ... })
  if (projectKey && bundle[projectKey]) {
    const exact = normalizePhysicsEntry(bundle[projectKey]);
    if (exact) return exact;
  }

  const keyStr = String(projectKey || '').toLowerCase();
  if (keyStr) {
    for (const val of Object.values(bundle)) {
      if (!val || typeof val !== 'object') continue;
      const pid = String(val.project_id || (val.result && val.result.project_id) || '').toLowerCase();
      if (pid && (pid.includes(keyStr) || keyStr.includes(pid.slice(0, 5)))) {
        const matched = normalizePhysicsEntry(val);
        if (matched) return matched;
      }
    }
  }

  return null;
}

export function updatePhysicsStripDom(bundle, projectKey) {
  const massEl = document.getElementById('ph-mass');
  const tipEl = document.getElementById('ph-tip');
  const cgEl = document.getElementById('ph-cg');
  const jointsEl = document.getElementById('ph-joints');
  if (!massEl || !tipEl || !cgEl || !jointsEl) return null;

  const entry = resolvePhysicsEntry(bundle, projectKey);
  if (!entry) {
    massEl.textContent = '—';
    tipEl.textContent = '—';
    cgEl.textContent = '—';
    jointsEl.textContent = '—';
    return null;
  }

  massEl.textContent = entry.mass_kg >= 1000
    ? `${(entry.mass_kg / 1000).toFixed(1)} t`
    : `${entry.mass_kg.toFixed(0)} kg`;
  tipEl.textContent = entry.tip_deg !== null ? `${entry.tip_deg}°` : '—';
  cgEl.textContent = entry.cg_z_m !== null ? `${entry.cg_z_m.toFixed(2)} m` : '—';
  const sweeps = entry.kinematic_sweeps || [];
  const okCount = sweeps.filter((s) => s && s.all_clear).length;
  jointsEl.textContent = `${okCount}/${sweeps.length} CLEAR`;
  return entry;
}
