/**
 * GitHub Pages zero-backend interactive closed-loop sandbox:
 * live datum evaluation, procedural in-browser cantilever bracket rebuild,
 * parameter patch/lock/rewind history, and real measured CalculiX FEA replay.
 */

import * as THREE from 'three';
import { formatIdentifierZh } from './i18n.js';

export function computeSandboxDatums(partsObj) {
  const pmap = {};
  for (const p of (partsObj.parameters || [])) {
    if (p && p.id !== undefined) pmap[p.id] = Number(p.value);
  }
  const out = {};
  for (const d of (partsObj.datums || [])) {
    if (!d || !d.id) continue;
    if (d.id === 'root_section_modulus_mm3' && pmap.beam_width_mm && pmap.beam_thickness_mm) {
      out[d.id] = { id: d.id, kind: d.kind, evaluated_value: (pmap.beam_width_mm * pmap.beam_thickness_mm * pmap.beam_thickness_mm) / 6.0 };
    }
  }
  return out;
}

export function rebuildBracketInBrowser(ctx, partsObj, preserveCamera = true) {
  if (!partsObj) return;
  const pmap = {};
  for (const p of (partsObj.parameters || [])) {
    if (p && p.id) pmap[p.id] = Number(p.value);
  }
  const beamLen = (pmap.beam_length_mm ?? 100) / 1000;
  const beamW = (pmap.beam_width_mm ?? 30) / 1000;
  const beamT = (pmap.beam_thickness_mm ?? 4) / 1000;
  const flangeT = (pmap.flange_thickness_mm ?? 10) / 1000;
  const flangeH = (pmap.flange_height_mm ?? 45) / 1000;

  const { camera, controls, scene } = ctx.sceneObjs;
  const { basePositions, baseRotations, baseQuaternions, originalEmissives, originalMaterialProps } = ctx.maps;

  const savedCamPos = preserveCamera ? camera.position.clone() : null;
  const savedTarget = preserveCamera ? controls.target.clone() : null;

  if (ctx.state.currentRoot) scene.remove(ctx.state.currentRoot);
  basePositions.clear();
  baseRotations.clear();
  baseQuaternions.clear();
  originalEmissives.clear();
  originalMaterialProps.clear();

  const grp = new THREE.Group();
  grp.name = 'cantilever_bracket_brep';
  const mkBox = (name, w, h, d, cx, cy, cz, hex) => {
    const geo = new THREE.BoxGeometry(w, h, d);
    const mat = new THREE.MeshStandardMaterial({ name: `${name}_al_6061_t6`, color: hex, metalness: 0.84, roughness: 0.30 });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = name;
    mesh.position.set(cx, cy, cz);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    basePositions.set(mesh.uuid, mesh.position.clone());
    baseRotations.set(mesh.uuid, mesh.rotation.clone());
    baseQuaternions.set(mesh.uuid, mesh.quaternion.clone());
    originalMaterialProps.set(mesh.uuid, { opacity: 1.0, transparent: false, roughness: 0.30, metalness: 0.84, hasNativeBump: false });
    return mesh;
  };
  grp.add(mkBox('wall_mount_flange', flangeT, flangeH, beamW, flangeT * 0.5, flangeH * 0.5, 0, 0xa4b0bd));
  grp.add(mkBox('cantilever_beam_body', beamLen, beamT, beamW, flangeT + beamLen * 0.5, beamT * 0.5, 0, 0xc4d0dc));

  ctx.state.currentRoot = grp;
  ctx.state.currentAssetKind = 'generic_contract';
  scene.add(grp);
  ctx.actions.buildTreeUI(grp);
  ctx.actions.rebuildCalloutTargets();
  ctx.actions.render2DSchematic();
  ctx.actions.renderSiteMap();
  ctx.actions.renderElevationProfile();
  ctx.actions.applyExplosion(Number(ctx.dom.explodeSlider.value) / 100);
  ctx.actions.applyShadingModes();
  ctx.actions.applyLookDevMaterials();
  if (preserveCamera && savedCamPos && savedTarget) {
    camera.position.copy(savedCamPos);
    controls.target.copy(savedTarget);
    controls.update();
  } else {
    ctx.actions.setCameraPreset('hero');
  }
}

export function initPagesSandboxForContract(ctx, spec, assetKey = '') {
  if (ctx.state.bridgeConnected || !spec) return;
  ctx.state.pagesSandboxMode = true;
  const cloned = JSON.parse(JSON.stringify(spec));
  const isBracket = assetKey === 'bracket_fea' || String(spec.project_id || '').includes('cantilever_bracket');
  ctx.state.bridgeState = {
    ok: true,
    bridge_version: '4.1-pages-sandbox',
    project_id: cloned.project_id || '',
    current_revision: 'rev_0000',
    parts: cloned,
    resolved_datums: computeSandboxDatums(cloned),
    revisions: [{ revision_id: 'rev_0000', reason: ctx.state.currentLang === 'en' ? 'initial_contract' : '初始契约快照', parts: JSON.parse(JSON.stringify(cloned)) }],
    loops: {
      L0_VISUAL_LOCK: { gate_mode: 'manual_gate', approved: true },
      L1_BLUEPRINT: { gate_mode: 'manual_gate', approved: true },
      L2_MODEL_DRAWING: { gate_mode: 'manual_gate', approved: false },
      L3_SIM_REVISE: { gate_mode: 'auto_until_pass', approved: false },
      L4_LOOKDEV_RENDER: { gate_mode: 'manual_gate', approved: false },
    },
    enabled_reviewers: {
      concept_art: true, cross_view: true, blueprint_cad: true, geometry: true, contour: true,
      physics: true, material: true, lighting: true, stress_fea: true, render_pipeline: true,
    },
    capabilities: { can_rebuild: isBracket, can_simulate: isBracket },
    job_status: { busy: false },
  };
  ctx.actions.updateBridgePill();
  ctx.actions.renderParamsAndBomPane();
  ctx.actions.renderLoopsAndRevisionsPane();
  if (ctx.state.currentReviewData) ctx.actions.applyReviewReport(ctx.state.currentReviewData, false);
}

export async function pagesSandboxSyncBlueprintForBracket(ctx, partsObj) {
  const item = ctx.catalog.bracket_fea;
  if (!item) return;
  const thick = Number((partsObj.parameters || []).find((p) => p.id === 'beam_thickness_mm')?.value ?? 4);
  const svgUrl = thick >= 14.0 ? item.pagesSvgRev1 : item.pagesSvg;
  if (!svgUrl) return;
  fetch(svgUrl).then((r) => (r.ok ? r.text() : null)).then((txt) => {
    if (txt && txt.includes('<svg')) document.getElementById('cad-svg-host').innerHTML = txt;
  }).catch(() => {});
}

export async function pagesSandboxApplyPatch(ctx, patches, reason = 'pages_edit') {
  const bs = ctx.state.bridgeState;
  if (!bs || !bs.parts) return { ok: false };
  const nextParts = JSON.parse(JSON.stringify(bs.parts));
  const isEn = ctx.state.currentLang === 'en';
  for (const dp of patches) {
    const param = (nextParts.parameters || []).find((p) => p.id === dp.target_param);
    if (!param) continue;
    if (param.locked) {
      ctx.actions.showToast(
        isEn
          ? `Blocked: '${param.id}' is LOCKED. Unlock it first.`
          : `操作被拦截：参数「${formatIdentifierZh(param.id, param.label)}」已锁定，请先解锁`,
        'warn',
        4200
      );
      return { ok: false };
    }
    const v = Number(dp.new_value);
    if (param.min !== undefined && v < param.min) {
      ctx.actions.showToast(isEn ? `Out of range: ${v} < ${param.min}` : `数值越界：${v} < 下限 ${param.min}`, 'err');
      return { ok: false };
    }
    if (param.max !== undefined && v > param.max) {
      ctx.actions.showToast(isEn ? `Out of range: ${v} > ${param.max}` : `数值越界：${v} > 上限 ${param.max}`, 'err');
      return { ok: false };
    }
    param.value = v;
  }
  const nextRev = `rev_${String(bs.revisions.length).padStart(4, '0')}`;
  bs.current_revision = nextRev;
  bs.parts = nextParts;
  bs.resolved_datums = computeSandboxDatums(nextParts);
  bs.revisions.push({ revision_id: nextRev, reason, parts: JSON.parse(JSON.stringify(nextParts)) });
  ctx.actions.updateBridgePill();
  ctx.actions.applyPartsContract(nextParts);
  ctx.actions.renderLoopsAndRevisionsPane();
  if (bs.capabilities.can_rebuild && ctx.state.autoRebuildEnabled) {
    rebuildBracketInBrowser(ctx, nextParts, true);
    await pagesSandboxSyncBlueprintForBracket(ctx, nextParts);
  }
  ctx.actions.showToast(
    isEn
      ? `Pages Sandbox: applied ${nextRev} & updated 3D mesh`
      : `Pages 沙箱已生成 ${nextRev} 并实时重编 3D 模型`,
    'ok',
    4200
  );
  return { ok: true, revision_id: nextRev };
}

export async function pagesSandboxSimulate(ctx) {
  const bs = ctx.state.bridgeState;
  if (!bs || !bs.parts) return { ok: false };
  const thick = Number((bs.parts.parameters || []).find((p) => p.id === 'beam_thickness_mm')?.value ?? 4);
  const item = ctx.catalog.bracket_fea;
  if (!item) return { ok: false };
  const revUrl = thick >= 14.0 ? item.pagesReviewRev1 : item.pagesReview;
  const isEn = ctx.state.currentLang === 'en';
  try {
    const rr = await fetch(revUrl);
    if (rr.ok) {
      const rv = await rr.json();
      ctx.actions.applyReviewReport(rv, true);
      ctx.actions.showToast(
        thick >= 14.0
          ? (isEn
            ? 'Pages Real-Data Replay: PASS (120.24 MPa, FoS 2.30) · Run local workbench_bridge.py for live CalculiX solve'
            : 'Pages 实测回放：通过 PASS（120.24 MPa · FoS 2.30）｜本地启动 workbench_bridge.py 可真机实时求解')
          : (isEn
            ? 'Pages Real-Data Replay: HARD_VETO (1405.89 MPa, FoS 0.20) · Click Apply & Rebuild to reinforce to 15 mm'
            : 'Pages 实测回放：一票否决 HARD_VETO（1405.89 MPa · FoS 0.20）｜点击「应用并重编 3D」加厚至 15 mm'),
        thick >= 14.0 ? 'ok' : 'warn',
        5800
      );
      return { ok: true };
    }
  } catch (_) {}
  return { ok: false };
}

export async function pagesSandboxRewind(ctx, revId) {
  const bs = ctx.state.bridgeState;
  if (!bs) return { ok: false };
  const snap = (bs.revisions || []).find((r) => r.revision_id === revId);
  if (!snap || !snap.parts) return { ok: false };
  const restored = JSON.parse(JSON.stringify(snap.parts));
  bs.current_revision = revId;
  bs.parts = restored;
  bs.resolved_datums = computeSandboxDatums(restored);
  ctx.actions.updateBridgePill();
  ctx.actions.applyPartsContract(restored);
  ctx.actions.renderLoopsAndRevisionsPane();
  if (bs.capabilities.can_rebuild && ctx.state.autoRebuildEnabled) {
    rebuildBracketInBrowser(ctx, restored, true);
    await pagesSandboxSyncBlueprintForBracket(ctx, restored);
  }
  ctx.actions.showToast(
    ctx.state.currentLang === 'en' ? `Rewound to ${revId} & synced 3D model` : `已时光机回滚至 ${revId} 并同步 3D 几何`,
    'ok'
  );
  return { ok: true };
}
