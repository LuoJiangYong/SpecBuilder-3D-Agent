/**
 * Look-Dev module: deterministic procedural micro-textures, automatic box UVs,
 * CAD edge crease overlay, key/rim studio light positioning, and PBR material hydration.
 */

import * as THREE from 'three';
import { LOOKDEV_LIGHT_PRESETS } from './presets.js';

const procTextureCache = new Map();

export function getProceduralTexturePack(mode) {
  if (!mode || mode === 'clean') return null;
  if (procTextureCache.has(mode)) return procTextureCache.get(mode);
  const size = 256;
  const cBump = document.createElement('canvas');
  cBump.width = size;
  cBump.height = size;
  const g = cBump.getContext('2d');
  const img = g.createImageData(size, size);
  const d = img.data;
  let seed = mode === 'brushed_metal' ? 101 : (mode === 'cast_sandblast' ? 202 : (mode === 'machined_carbon' ? 303 : 404));
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  for (let y = 0; y < size; y++) {
    const rowStreak = rand() * 0.55 + 0.22;
    for (let x = 0; x < size; x++) {
      let v = 128;
      if (mode === 'brushed_metal') {
        const fine = Math.sin(y * 1.9 + Math.sin(x * 0.06) * 1.4) * 26;
        v = 128 + fine + (rowStreak - 0.5) * 78 + (rand() - 0.5) * 18;
      } else if (mode === 'cast_sandblast') {
        const grain = (rand() - 0.5) * 135;
        const pit = Math.sin(x * 0.28) * Math.cos(y * 0.28) * 22;
        v = 128 + grain + pit;
      } else if (mode === 'machined_carbon') {
        const cx = Math.floor(x / 8) % 2;
        const cy = Math.floor(y / 8) % 2;
        const diag = ((x + y) % 8) < 4 ? 1 : -1;
        const weave = (cx ^ cy) ? diag * 42 : -diag * 28;
        v = 128 + weave + (rand() - 0.5) * 20;
      } else if (mode === 'weathered') {
        const mottle = Math.sin(x * 0.05) * Math.cos(y * 0.07) * 44 + Math.sin((x + y) * 0.11) * 26;
        const scratch = ((y * 7 + x) % 53 === 0) ? -48 : 0;
        v = 128 + mottle + scratch + (rand() - 0.5) * 45;
      }
      const cl = Math.max(0, Math.min(255, Math.round(v)));
      const idx = (y * size + x) * 4;
      d[idx] = cl;
      d[idx + 1] = cl;
      d[idx + 2] = cl;
      d[idx + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(cBump);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  const pack = { bumpMap: tex, roughnessMap: tex };
  procTextureCache.set(mode, pack);
  return pack;
}

export function ensureBoxUVs(geometry) {
  if (!geometry || geometry.attributes.uv || !geometry.attributes.position) return;
  const pos = geometry.attributes.position;
  const norm = geometry.attributes.normal;
  const uvs = new Float32Array(pos.count * 2);
  const box = new THREE.Box3().setFromBufferAttribute(pos);
  const sz = box.getSize(new THREE.Vector3());
  const span = Math.max(sz.x, sz.y, sz.z, 0.01);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const nx = norm ? Math.abs(norm.getX(i)) : 0;
    const ny = norm ? Math.abs(norm.getY(i)) : 1;
    const nz = norm ? Math.abs(norm.getZ(i)) : 0;
    if (nx >= ny && nx >= nz) {
      uvs[i * 2] = (z - box.min.z) / span;
      uvs[i * 2 + 1] = (y - box.min.y) / span;
    } else if (ny >= nx && ny >= nz) {
      uvs[i * 2] = (x - box.min.x) / span;
      uvs[i * 2 + 1] = (z - box.min.z) / span;
    } else {
      uvs[i * 2] = (x - box.min.x) / span;
      uvs[i * 2 + 1] = (y - box.min.y) / span;
    }
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
}

export function rebuildEdgeCreases(ctx) {
  const { creaseLinesGroup } = ctx.sceneObjs;
  const { lookDevState, currentRoot, currentPreset } = ctx.state;
  while (creaseLinesGroup.children.length > 0) {
    const ch = creaseLinesGroup.children.pop();
    if (ch.geometry) ch.geometry.dispose();
    if (ch.material) ch.material.dispose();
  }
  if (!lookDevState.edge_creases || !currentRoot) return;
  currentRoot.updateWorldMatrix(true, true);
  const lineColor = currentPreset === 'night' ? 0x38bdf8 : 0x1e293b;
  const lineMat = new THREE.LineBasicMaterial({ color: lineColor, transparent: true, opacity: 0.72 });
  currentRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.visible || !obj.geometry) return;
    const edgesGeo = new THREE.EdgesGeometry(obj.geometry, 24);
    const segs = new THREE.LineSegments(edgesGeo, lineMat.clone());
    segs.matrixAutoUpdate = false;
    segs.matrix.copy(obj.matrixWorld);
    creaseLinesGroup.add(segs);
  });
  lineMat.dispose();
}

export function positionKeyAndRimLights(ctx) {
  const { keyLight, rimLight } = ctx.sceneObjs;
  const { lookDevState, modelRadius, modelCenter } = ctx.state;
  const az = THREE.MathUtils.degToRad(Number(lookDevState.key_azimuth_deg) || 42);
  const el = THREE.MathUtils.degToRad(Number(lookDevState.key_elevation_deg) || 52);
  const dist = Math.max(modelRadius * 3.4, 0.4);
  const horiz = dist * Math.cos(el);
  keyLight.position.set(
    modelCenter.x + horiz * Math.sin(az),
    modelCenter.y + dist * Math.sin(el),
    modelCenter.z + horiz * Math.cos(az)
  );
  keyLight.target.position.copy(modelCenter);
  keyLight.target.updateMatrixWorld();

  const rimAz = az + Math.PI * 0.85;
  rimLight.position.set(
    modelCenter.x + dist * 0.9 * Math.sin(rimAz),
    modelCenter.y + dist * 0.45,
    modelCenter.z + dist * 0.9 * Math.cos(rimAz)
  );
}

export function applyLookDevMaterials(ctx) {
  const { currentRoot, lookDevState, modelRadius } = ctx.state;
  const { originalMaterialProps } = ctx.maps;
  if (!currentRoot) return;
  const pack = getProceduralTexturePack(lookDevState.texture_mode);
  const scale = Number(lookDevState.texture_scale) || 2.0;
  if (pack) {
    pack.bumpMap.repeat.set(scale, scale);
    pack.bumpMap.needsUpdate = true;
  }
  const bumpScaleWorld = Math.max(0.00025, modelRadius * 0.018) * Number(lookDevState.bump_strength || 0);
  const rOff = Number(lookDevState.roughness_offset || 0);
  const mOff = Number(lookDevState.metalness_offset || 0);
  const coat = Number(lookDevState.clearcoat || 0);
  const envInt = Number(lookDevState.env_intensity ?? 1.0);

  currentRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    ensureBoxUVs(obj.geometry);
    if (coat > 0.01 && obj.material.isMeshStandardMaterial && !obj.material.isMeshPhysicalMaterial) {
      const oldM = obj.material;
      const phys = new THREE.MeshPhysicalMaterial({
        name: oldM.name,
        color: oldM.color.clone(),
        metalness: oldM.metalness,
        roughness: oldM.roughness,
        emissive: oldM.emissive ? oldM.emissive.clone() : new THREE.Color(0x000000),
        emissiveIntensity: oldM.emissiveIntensity,
        map: oldM.map,
        normalMap: oldM.normalMap,
        roughnessMap: oldM.roughnessMap,
        metalnessMap: oldM.metalnessMap,
        opacity: oldM.opacity,
        transparent: oldM.transparent,
        wireframe: oldM.wireframe,
      });
      obj.material = phys;
    }
    const orig = originalMaterialProps.get(obj.uuid);
    const baseR = orig && typeof orig.roughness === 'number' ? orig.roughness : (obj.material.roughness ?? 0.45);
    const baseM = orig && typeof orig.metalness === 'number' ? orig.metalness : (obj.material.metalness ?? 0.5);
    const hasNativeMap = orig ? Boolean(orig.hasNativeBump) : false;

    obj.material.roughness = Math.max(0.04, Math.min(0.98, baseR + rOff));
    obj.material.metalness = Math.max(0.0, Math.min(1.0, baseM + mOff));
    obj.material.envMapIntensity = envInt;
    if ('clearcoat' in obj.material) {
      obj.material.clearcoat = coat;
      obj.material.clearcoatRoughness = Math.max(0.05, 0.28 - coat * 0.18);
    }
    if (!hasNativeMap) {
      if (pack) {
        obj.material.bumpMap = pack.bumpMap;
        obj.material.bumpScale = bumpScaleWorld;
      } else {
        obj.material.bumpMap = null;
        obj.material.bumpScale = 0;
      }
    }
    obj.material.needsUpdate = true;
  });
  rebuildEdgeCreases(ctx);
}

export function syncLookDevUi(ctx) {
  const { lookDevState } = ctx.state;
  const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = String(val); };
  const setTxt = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
  setVal('ld-light-preset', lookDevState.lighting_preset);
  setVal('quick-light-select', lookDevState.lighting_preset);
  setVal('ld-tex-mode', lookDevState.texture_mode);
  setVal('quick-tex-select', lookDevState.texture_mode);
  setVal('ld-exposure', lookDevState.exposure);
  setTxt('ld-exp-val', Number(lookDevState.exposure).toFixed(2));
  setVal('ld-azimuth', lookDevState.key_azimuth_deg);
  setTxt('ld-az-val', `${Math.round(lookDevState.key_azimuth_deg)}°`);
  setVal('ld-elevation', lookDevState.key_elevation_deg);
  setTxt('ld-el-val', `${Math.round(lookDevState.key_elevation_deg)}°`);
  setVal('ld-key-int', lookDevState.key_intensity);
  setTxt('ld-key-val', Number(lookDevState.key_intensity).toFixed(2));
  setVal('ld-rim-int', lookDevState.rim_intensity);
  setTxt('ld-rim-val', Number(lookDevState.rim_intensity).toFixed(2));
  setVal('ld-env-int', lookDevState.env_intensity);
  setTxt('ld-env-val', Number(lookDevState.env_intensity).toFixed(2));
  setVal('ld-bump', lookDevState.bump_strength);
  setTxt('ld-bump-val', Number(lookDevState.bump_strength).toFixed(2));
  setVal('ld-tex-scale', lookDevState.texture_scale);
  setTxt('ld-scale-val', `${Number(lookDevState.texture_scale).toFixed(1)}×`);
  setVal('ld-rough', lookDevState.roughness_offset);
  setTxt('ld-rough-val', `${lookDevState.roughness_offset >= 0 ? '+' : ''}${Number(lookDevState.roughness_offset).toFixed(2)}`);
  setVal('ld-metal', lookDevState.metalness_offset);
  setTxt('ld-metal-val', `${lookDevState.metalness_offset >= 0 ? '+' : ''}${Number(lookDevState.metalness_offset).toFixed(2)}`);
  setVal('ld-clearcoat', lookDevState.clearcoat);
  setTxt('ld-coat-val', Number(lookDevState.clearcoat).toFixed(2));
  const c1 = document.getElementById('btn-creases');
  const c2 = document.getElementById('btn-ld-creases');
  if (c1) {
    c1.classList.toggle('active', lookDevState.edge_creases);
    c1.textContent = lookDevState.edge_creases ? '折痕：开' : '折痕：关';
  }
  if (c2) {
    c2.classList.toggle('active', lookDevState.edge_creases);
    c2.textContent = lookDevState.edge_creases ? 'CAD 锐边折痕：开' : 'CAD 锐边折痕：关';
  }
}

export function applyLookDevState(ctx, partial = {}, applyLightPreset = false) {
  const { renderer, keyLight, rimLight, fillLight, shadowMat } = ctx.sceneObjs;
  if (applyLightPreset && partial.lighting_preset && LOOKDEV_LIGHT_PRESETS[partial.lighting_preset]) {
    const lp = LOOKDEV_LIGHT_PRESETS[partial.lighting_preset];
    ctx.state.lookDevState = { ...ctx.state.lookDevState, ...lp, lighting_preset: partial.lighting_preset };
    keyLight.color.setHex(lp.keyColor);
    rimLight.color.setHex(lp.rimColor);
  } else {
    ctx.state.lookDevState = { ...ctx.state.lookDevState, ...partial };
  }
  const ld = ctx.state.lookDevState;
  renderer.toneMappingExposure = Number(ld.exposure) || 1.08;
  keyLight.intensity = ctx.state.ignitionOn ? Number(ld.key_intensity) * 0.65 : Number(ld.key_intensity);
  rimLight.intensity = Number(ld.rim_intensity);
  fillLight.intensity = Number(ld.fill_intensity);
  shadowMat.opacity = ctx.state.shadowsOn ? Number(ld.shadow_opacity) : 0.0;
  positionKeyAndRimLights(ctx);
  applyLookDevMaterials(ctx);
  syncLookDevUi(ctx);
}
