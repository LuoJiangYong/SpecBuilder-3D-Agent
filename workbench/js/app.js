/**
 * SpecBuilder-3D Interactive Engineering Workbench v4.1 (WB-3)
 * Modular zero-build browser-native ES module entrypoint.
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

import {
  PRESET_3D,
  FALLBACK_PBR_MATERIALS,
  CALLOUT_LABELS,
  EXPLODE_VECTORS_XYZ,
  GHOST_SHELL_PATTERNS,
  CALLOUT_PRIORITY,
  DEFAULT_LOOKDEV_STATE,
  TOUR_CHAPTERS,
  DEFAULT_ASSET_CATALOG,
} from './presets.js';
import { DOMAIN_ZH, LOOP_ZH, VERDICT_ZH, formatIdentifierZh, applyUiLanguageDom } from './i18n.js';
import { updatePhysicsStripDom } from './physics_telemetry.js';
import { mergeManifestIntoCatalog, syncAssetSwitcherOptions, resolveAssetUrls as resolveCatalogUrls } from './catalog.js';
import {
  getProceduralTexturePack,
  ensureBoxUVs,
  rebuildEdgeCreases as rebuildEdgeCreasesMod,
  positionKeyAndRimLights as positionKeyAndRimLightsMod,
  applyLookDevMaterials as applyLookDevMaterialsMod,
  syncLookDevUi as syncLookDevUiMod,
  applyLookDevState as applyLookDevStateMod,
} from './lookdev.js';
import {
  render2DSchematic as render2DSchematicMod,
  renderSiteMap as renderSiteMapMod,
  renderElevationProfile as renderElevationProfileMod,
  loadCadSvgText as loadCadSvgTextMod,
  openSvgLightbox as openSvgLightboxMod,
} from './schematics2d.js';
import {
  computeSandboxDatums,
  rebuildBracketInBrowser as rebuildBracketInBrowserMod,
  initPagesSandboxForContract as initPagesSandboxForContractMod,
  pagesSandboxSyncBlueprintForBracket as pagesSandboxSyncBlueprintForBracketMod,
  pagesSandboxApplyPatch as pagesSandboxApplyPatchMod,
  pagesSandboxSimulate as pagesSandboxSimulateMod,
  pagesSandboxRewind as pagesSandboxRewindMod,
} from './sandbox.js';
import {
  renderLoopsAndRevisionsPane as renderLoopsAndRevisionsPaneMod,
  updateBridgePill as updateBridgePillMod,
  reloadBridgeModel as reloadBridgeModelMod,
  reloadBridgeReview as reloadBridgeReviewMod,
  hydrateFromBridgeState as hydrateFromBridgeStateMod,
  bridgePostJson as bridgePostJsonMod,
  connectLiveBridge as connectLiveBridgeMod,
} from './bridge.js';

const EXPLODE_VECTORS = Object.fromEntries(
  Object.entries(EXPLODE_VECTORS_XYZ).map(([k, v]) => [k, new THREE.Vector3(v[0], v[1], v[2])])
);

let ASSET_CATALOG = mergeManifestIntoCatalog(DEFAULT_ASSET_CATALOG, null);


// =========================================================================
// 2. THREE.JS SCENE, SOFT SHADOW FLOOR, LIGHTS & PLASMA FX
// =========================================================================
const host = document.getElementById('canvas-host');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(host.clientWidth, host.clientHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.localClippingEnabled = true;
host.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const keyLight = new THREE.DirectionalLight(0xfff8eb, 2.35);
keyLight.position.set(24, 38, 22);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.bias = -0.0005;
keyLight.shadow.normalBias = 0.025;
keyLight.shadow.radius = 4;
scene.add(keyLight);
scene.add(keyLight.target);

const rimLight = new THREE.DirectionalLight(0xd8b47b, 0.85);
rimLight.position.set(-26, 16, -20);
scene.add(rimLight);
scene.add(rimLight.target);

const fillLight = new THREE.HemisphereLight(0xfffaf0, 0xc9bca4, 0.72);
scene.add(fillLight);

// Real soft contact shadow ground plane + subtle polar drafting ring
const shadowMat = new THREE.ShadowMaterial({ opacity: 0.22 });
const shadowFloor = new THREE.Mesh(new THREE.PlaneGeometry(180, 180), shadowMat);
shadowFloor.rotation.x = -Math.PI / 2;
shadowFloor.position.y = -0.005;
shadowFloor.receiveShadow = true;
scene.add(shadowFloor);

let gridHelper = new THREE.PolarGridHelper(22, 14, 6, 64, 0xb0a186, 0xd0c4ae);
gridHelper.material.transparent = true;
gridHelper.material.opacity = 0.35;
gridHelper.position.y = -0.002;
scene.add(gridHelper);

// Kinematics contact ring reticle (visible in kinematics preset)
const reticleRing = new THREE.Mesh(
  new THREE.RingGeometry(15.2, 15.55, 84),
  new THREE.MeshBasicMaterial({ color: 0xe84d2b, side: THREE.DoubleSide, transparent: true, opacity: 0.0 })
);
reticleRing.rotation.x = -Math.PI / 2;
reticleRing.position.y = 0.01;
scene.add(reticleRing);

const camera = new THREE.PerspectiveCamera(38, host.clientWidth / host.clientHeight, 0.05, 600);
camera.position.set(23, 15, 27);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.65;

// Cross-section clipping plane
const clipPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 1000);
let activeClip = false;

// Procedural Heavy-Ion Fusion Plasma Beam & Arctic Snow
const ignitionGroup = new THREE.Group();
ignitionGroup.visible = false;
scene.add(ignitionGroup);

const beamCoreGeo = new THREE.CylinderGeometry(3.7, 2.6, 60, 32, 1, true);
beamCoreGeo.translate(0, 30, 0);
const beamCoreMat = new THREE.MeshBasicMaterial({
  color: 0xdff6ff, transparent: true, opacity: 0.80,
  blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
});
const beamCore = new THREE.Mesh(beamCoreGeo, beamCoreMat);
ignitionGroup.add(beamCore);

const beamHaloGeo = new THREE.CylinderGeometry(6.0, 3.7, 54, 32, 1, true);
beamHaloGeo.translate(0, 27, 0);
const beamHaloMat = new THREE.MeshBasicMaterial({
  color: 0x1e90ff, transparent: true, opacity: 0.36,
  blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
});
const beamHalo = new THREE.Mesh(beamHaloGeo, beamHaloMat);
ignitionGroup.add(beamHalo);

const plasmaLight = new THREE.PointLight(0x38bdf8, 0, 75, 1.35);
plasmaLight.position.set(0, 11.5, 0);
ignitionGroup.add(plasmaLight);

const snowCount = 750;
const snowPos = new Float32Array(snowCount * 3);
for (let i = 0; i < snowCount; i++) {
  snowPos[i * 3] = (Math.random() - 0.5) * 64;
  snowPos[i * 3 + 1] = Math.random() * 34;
  snowPos[i * 3 + 2] = (Math.random() - 0.5) * 64;
}
const snowGeo = new THREE.BufferGeometry();
snowGeo.setAttribute('position', new THREE.BufferAttribute(snowPos, 3));
const snowPoints = new THREE.Points(
  snowGeo,
  new THREE.PointsMaterial({ color: 0xcbe8ff, size: 0.14, transparent: true, opacity: 0.62 })
);
ignitionGroup.add(snowPoints);

// =========================================================================
// 3. STATE & DOM REFS
// =========================================================================
let currentPreset = 'sand';
let currentShade = 'solid';
let currentRoot = null;
let currentPartsSpec = null;
let currentAssetKind = 'planetary_engine';
let modelCenter = new THREE.Vector3();
let modelSize = new THREE.Vector3(30, 9.4, 30);
let modelRadius = 16;
let selectedName = null;
let isolatedMode = false;
let calloutsOn = false;
let pinsOn = true;
let ignitionOn = false;
let shadowsOn = true;
let currentReviewData = null;
let currentSceneContract = null;
let bridgeConnected = false;
let pagesSandboxMode = false;
let currentLang = 'zh';
let activeAssetKey = '';
let bridgeState = null;
let bridgeEventSource = null;
const contractJointValues = new Map();

const basePositions = new Map();
const baseRotations = new Map();
const baseQuaternions = new Map();
const originalEmissives = new Map();
const originalMaterialProps = new Map();
const calloutTargets = [];
const creaseLinesGroup = new THREE.Group();
creaseLinesGroup.name = '__specbuilder_creases__';
scene.add(creaseLinesGroup);


let lookDevState = { ...DEFAULT_LOOKDEV_STATE };
let autoRebuildEnabled = true;
let activeGlbRel = null;
let toastTimer = null;
let physicsBundle = null;

function showToast(message, kind = 'ok', durationMs = 3800) {
  const el = document.getElementById('wb-toast');
  if (!el) return;
  el.textContent = message;
  el.className = `show ${kind}`;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.classList.remove('show'); }, durationMs);
}

const wbCtx = {
  get catalog() { return ASSET_CATALOG; },
  sceneObjs: { renderer, scene, keyLight, rimLight, fillLight, shadowMat, camera, controls, creaseLinesGroup },
  maps: { basePositions, baseRotations, baseQuaternions, originalEmissives, originalMaterialProps, contractJointValues },
  dom: { get explodeSlider() { return explodeSlider; } },
  state: {
    get currentPreset() { return currentPreset; }, set currentPreset(v) { currentPreset = v; },
    get currentShade() { return currentShade; }, set currentShade(v) { currentShade = v; },
    get currentRoot() { return currentRoot; }, set currentRoot(v) { currentRoot = v; },
    get currentPartsSpec() { return currentPartsSpec; }, set currentPartsSpec(v) { currentPartsSpec = v; },
    get currentAssetKind() { return currentAssetKind; }, set currentAssetKind(v) { currentAssetKind = v; },
    get modelCenter() { return modelCenter; },
    get modelSize() { return modelSize; },
    get modelRadius() { return modelRadius; }, set modelRadius(v) { modelRadius = v; },
    get selectedName() { return selectedName; }, set selectedName(v) { selectedName = v; },
    get isolatedMode() { return isolatedMode; }, set isolatedMode(v) { isolatedMode = v; },
    get calloutsOn() { return calloutsOn; }, set calloutsOn(v) { calloutsOn = v; },
    get pinsOn() { return pinsOn; }, set pinsOn(v) { pinsOn = v; },
    get ignitionOn() { return ignitionOn; }, set ignitionOn(v) { ignitionOn = v; },
    get shadowsOn() { return shadowsOn; }, set shadowsOn(v) { shadowsOn = v; },
    get currentReviewData() { return currentReviewData; }, set currentReviewData(v) { currentReviewData = v; },
    get currentSceneContract() { return currentSceneContract; }, set currentSceneContract(v) { currentSceneContract = v; },
    get bridgeConnected() { return bridgeConnected; }, set bridgeConnected(v) { bridgeConnected = v; },
    get pagesSandboxMode() { return pagesSandboxMode; }, set pagesSandboxMode(v) { pagesSandboxMode = v; },
    get currentLang() { return currentLang; }, set currentLang(v) { currentLang = v; },
    get activeAssetKey() { return activeAssetKey; }, set activeAssetKey(v) { activeAssetKey = v; },
    get bridgeState() { return bridgeState; }, set bridgeState(v) { bridgeState = v; },
    get bridgeEventSource() { return bridgeEventSource; }, set bridgeEventSource(v) { bridgeEventSource = v; },
    get lookDevState() { return lookDevState; }, set lookDevState(v) { lookDevState = v; },
    get autoRebuildEnabled() { return autoRebuildEnabled; }, set autoRebuildEnabled(v) { autoRebuildEnabled = v; },
    get activeGlbRel() { return activeGlbRel; }, set activeGlbRel(v) { activeGlbRel = v; },
    get physicsBundle() { return physicsBundle; }, set physicsBundle(v) { physicsBundle = v; },
  },
  actions: {
    showToast,
    logCmd: (msg) => logCmd(msg),
    selectNode: (name) => selectNode(name),
    switchWbTab: (tabId) => switchWbTab(tabId),
    buildTreeUI: (root) => buildTreeUI(root),
    rebuildCalloutTargets: () => rebuildCalloutTargets(),
    applyExplosion: (t) => applyExplosion(t),
    applyShadingModes: () => applyShadingModes(),
    setCameraPreset: (p) => setCameraPreset(p),
    applyPartsContract: (spec) => applyPartsContract(spec),
    applyReviewReport: (rev, autoSwitch) => applyReviewReport(rev, autoSwitch),
    loadGlbUrl: (url, label, opts) => loadGlbUrl(url, label, opts),
    renderParamsAndBomPane: () => renderParamsAndBomPane(),
    render2DSchematic: () => render2DSchematic(),
    renderSiteMap: () => renderSiteMap(),
    renderElevationProfile: () => renderElevationProfile(),
    applyLookDevState: (partial, applyLP) => applyLookDevState(partial, applyLP),
    applyLookDevMaterials: () => applyLookDevMaterials(),
    syncLookDevUi: () => syncLookDevUi(),
    renderLoopsAndRevisionsPane: () => renderLoopsAndRevisionsPane(),
    updateBridgePill: () => updateBridgePill(),
    updatePhysicsStrip: (k) => updatePhysicsStrip(k),
  },
};

function rebuildEdgeCreases() { return rebuildEdgeCreasesMod(wbCtx); }
function positionKeyAndRimLights() { return positionKeyAndRimLightsMod(wbCtx); }
function applyLookDevMaterials() { return applyLookDevMaterialsMod(wbCtx); }
function syncLookDevUi() { return syncLookDevUiMod(wbCtx); }
function applyLookDevState(partial = {}, applyLightPreset = false) { return applyLookDevStateMod(wbCtx, partial, applyLightPreset); }
function render2DSchematic() { return render2DSchematicMod(wbCtx); }
function renderSiteMap() { return renderSiteMapMod(wbCtx); }
function renderElevationProfile() { return renderElevationProfileMod(wbCtx); }
function loadCadSvgText(svgText, label = 'blueprint.svg') { return loadCadSvgTextMod(wbCtx, svgText, label); }
function openSvgLightbox() { return openSvgLightboxMod(wbCtx); }
function rebuildBracketInBrowser(partsObj, preserveCamera = true) { return rebuildBracketInBrowserMod(wbCtx, partsObj, preserveCamera); }
function initPagesSandboxForContract(spec, assetKey = '') { return initPagesSandboxForContractMod(wbCtx, spec, assetKey); }
function pagesSandboxSyncBlueprintForBracket(partsObj) { return pagesSandboxSyncBlueprintForBracketMod(wbCtx, partsObj); }
function pagesSandboxApplyPatch(patches, reason = 'pages_edit') { return pagesSandboxApplyPatchMod(wbCtx, patches, reason); }
function pagesSandboxSimulate() { return pagesSandboxSimulateMod(wbCtx); }
function pagesSandboxRewind(revId) { return pagesSandboxRewindMod(wbCtx, revId); }
function renderLoopsAndRevisionsPane() { return renderLoopsAndRevisionsPaneMod(wbCtx); }
function updateBridgePill() { return updateBridgePillMod(wbCtx); }
function reloadBridgeModel(st, preserveCamera = true) { return reloadBridgeModelMod(wbCtx, st, preserveCamera); }
function reloadBridgeReview(st, autoSwitch = false) { return reloadBridgeReviewMod(wbCtx, st, autoSwitch); }
function hydrateFromBridgeState(st, opts = {}) { return hydrateFromBridgeStateMod(wbCtx, st, opts); }
function bridgePostJson(endpoint, payload, opts = {}) { return bridgePostJsonMod(wbCtx, endpoint, payload, opts); }
function connectLiveBridge() { return connectLiveBridgeMod(wbCtx); }


const calloutSvg = document.getElementById('callout-layer');
const overlayPinSvg = document.getElementById('overlay-pin-layer');
const treeEl = document.getElementById('tree');
const treeSearch = document.getElementById('tree-search');
const explodeSlider = document.getElementById('explode-slider');
const explodeVal = document.getElementById('explode-val');
const clipSlider = document.getElementById('clip-slider');
const clipVal = document.getElementById('clip-val');
const deflectorSlider = document.getElementById('deflector-slider');
const deflectorVal = document.getElementById('deflector-val');
const craneSlider = document.getElementById('crane-slider');
const craneVal = document.getElementById('crane-val');
const cmdLogEl = document.getElementById('cmd-log');
const waveCanvas = document.getElementById('wave-canvas');
const waveCtx = waveCanvas.getContext('2d');

function logCmd(msg) {
  const now = new Date();
  const ts = now.toTimeString().slice(0, 8);
  const line = document.createElement('div');
  line.innerHTML = `<span class="ts">[${ts}]</span> ${msg}`;
  cmdLogEl.prepend(line);
  while (cmdLogEl.children.length > 24) cmdLogEl.lastChild.remove();
}

// Build Lab LED blocks (compact 12-segment strip to keep topbar single-row on 1440px)
const ledContainer = document.getElementById('led-blocks');
for (let i = 0; i < 12; i++) {
  const s = document.createElement('span');
  s.className = i < 10 ? 'on' : (i < 11 ? 'hi' : '');
  ledContainer.appendChild(s);
}

// =========================================================================
// 4. PRESET ENGINE (Instant CSS + 3D Studio Re-Theming)
// =========================================================================
function applyPreset(presetName, applyDefaults = false) {
  if (!PRESET_3D[presetName]) presetName = 'sand';
  currentPreset = presetName;
  document.documentElement.setAttribute('data-preset', presetName);

  document.querySelectorAll('#preset-strip button').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.preset === presetName);
  });

  const cfg = PRESET_3D[presetName];
  keyLight.color.setHex(cfg.keyColor);
  keyLight.intensity = ignitionOn ? cfg.keyIntensity * 0.65 : cfg.keyIntensity;
  rimLight.color.setHex(cfg.rimColor);
  rimLight.intensity = cfg.rimIntensity;
  fillLight.color.setHex(cfg.hemiSky);
  fillLight.groundColor.setHex(cfg.hemiGround);
  fillLight.intensity = cfg.hemiIntensity;
  renderer.toneMappingExposure = cfg.exposure;
  shadowMat.opacity = shadowsOn ? cfg.shadowOpacity : 0.0;
  reticleRing.material.opacity = presetName === 'kinematics' ? 0.55 : 0.0;

  // Rebuild polar grid with theme colors
  const prevPos = gridHelper.position.clone();
  const prevScale = gridHelper.scale.clone();
  scene.remove(gridHelper);
  gridHelper = new THREE.PolarGridHelper(22, 14, 6, 64, cfg.gridMain, cfg.gridSub);
  gridHelper.material.transparent = true;
  gridHelper.material.opacity = cfg.gridOpacity;
  gridHelper.position.copy(prevPos);
  gridHelper.scale.copy(prevScale);
  scene.add(gridHelper);

  lookDevState.exposure = cfg.exposure;
  lookDevState.key_intensity = cfg.keyIntensity;
  lookDevState.rim_intensity = cfg.rimIntensity;
  lookDevState.fill_intensity = cfg.hemiIntensity;
  lookDevState.shadow_opacity = cfg.shadowOpacity;
  syncLookDevUi();
  if (lookDevState.edge_creases) rebuildEdgeCreases();

  if (applyDefaults) {
    calloutsOn = cfg.defaultCallouts;
    document.getElementById('btn-callouts').classList.toggle('active', calloutsOn);
    setShadingMode(cfg.defaultShade);
  }

  render2DSchematic();
  renderSiteMap();
  renderElevationProfile();
  logCmd(`preset("${presetName}")`);
}

// =========================================================================
// 5. SHADING MODES (SOLID / GLASS / GHOST-WIRE / WIRE + CLIPPING)
// =========================================================================
function isOuterShellNode(name) {
  const low = (name || '').toLowerCase();
  return GHOST_SHELL_PATTERNS.some((k) => low.includes(k));
}

function setShadingMode(mode) {
  currentShade = mode;
  document.querySelectorAll('#shading-strip button').forEach((b) => {
    b.classList.toggle('active', b.dataset.shade === mode);
  });
  const modeZh = { solid: '实体 SOLID', glass: '透视 GLASS', ghost: '线框壳 GHOST', wire: '纯线框 WIRE' }[mode] || mode.toUpperCase();
  document.getElementById('mode-tag').textContent = modeZh;
  document.getElementById('meta-shading').textContent = modeZh;
  applyShadingModes();
  logCmd(`shading("${mode}")`);
}

function applyShadingModes() {
  if (!currentRoot) return;
  currentRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const orig = originalMaterialProps.get(obj.uuid) || { opacity: 1.0, transparent: false };
    const parentName = obj.parent ? obj.parent.name : '';
    const shell = isOuterShellNode(obj.name) || isOuterShellNode(parentName);

    if (currentShade === 'solid') {
      obj.material.wireframe = false;
      obj.material.transparent = orig.transparent;
      obj.material.opacity = orig.opacity;
      obj.material.depthWrite = !orig.transparent;
    } else if (currentShade === 'glass') {
      obj.material.wireframe = false;
      obj.material.transparent = true;
      obj.material.opacity = 0.28;
      obj.material.depthWrite = false;
    } else if (currentShade === 'ghost') {
      // Outer shell -> technical translucent wireframe; inner core -> crisp solid!
      obj.material.wireframe = shell;
      obj.material.transparent = shell;
      obj.material.opacity = shell ? 0.28 : 1.0;
      obj.material.depthWrite = !shell;
    } else if (currentShade === 'wire') {
      obj.material.wireframe = true;
      obj.material.transparent = false;
      obj.material.opacity = 1.0;
      obj.material.depthWrite = true;
    }
    obj.material.clippingPlanes = activeClip ? [clipPlane] : [];
    obj.material.needsUpdate = true;
  });
}


// =========================================================================
// 7. 3D -> 2D LEADER-LINE CALLOUTS (Real-Time Projected Annotations)
// =========================================================================
function rebuildCalloutTargets() {
  calloutTargets.length = 0;
  if (!currentRoot) return;
  const found = [];
  for (const name of CALLOUT_PRIORITY) {
    const obj = currentRoot.getObjectByName(name);
    if (obj) found.push(obj);
  }
  if (found.length < 4) {
    currentRoot.traverse((o) => {
      if (o.isMesh && found.length < 7 && !found.includes(o)) found.push(o);
    });
  }
  found.slice(0, 7).forEach((obj, idx) => {
    calloutTargets.push({ idx: idx + 1, name: obj.name, obj });
  });
}

function updateCalloutsOverlay() {
  if (!calloutsOn || !currentRoot || calloutTargets.length === 0) {
    if (calloutSvg.childElementCount > 0) calloutSvg.innerHTML = '';
    return;
  }
  const w = window.innerWidth;
  const h = window.innerHeight;
  const ns = 'http://www.w3.org/2000/svg';
  const box = new THREE.Box3();
  const center = new THREE.Vector3();

  const projected = [];
  for (const item of calloutTargets) {
    if (!item.obj.visible) continue;
    box.setFromObject(item.obj);
    if (box.isEmpty()) continue;
    box.getCenter(center);
    center.project(camera);
    if (center.z > 1.0) continue;
    const sx = (center.x * 0.5 + 0.5) * w;
    const sy = (-center.y * 0.5 + 0.5) * h;
    if (sx < 260 || sx > w - 260 || sy < 60 || sy > h - 130) continue;
    projected.push({ ...item, sx, sy, side: sx < w * 0.5 ? -1 : 1 });
  }

  // Vertical declutter per side (generous 28px pitch so callout chips never touch)
  for (const side of [-1, 1]) {
    const list = projected.filter((p) => p.side === side).sort((a, b) => a.sy - b.sy);
    let lastY = 76;
    for (const p of list) {
      p.ly = Math.max(p.sy, lastY);
      lastY = p.ly + 28;
    }
  }

  calloutSvg.innerHTML = '';
  for (const p of projected) {
    const g = document.createElementNS(ns, 'g');
    g.setAttribute('class', `callout-group${p.name === selectedName ? ' active' : ''}`);
    const pretty = CALLOUT_LABELS[p.name] || p.name.replace(/_/g, ' ').toUpperCase().slice(0, 17);
    const label = `${String(p.idx).padStart(2, '0')} ${pretty}`;
    const bw = label.length * 6.5 + 14;
    const lx = p.side < 0 ? Math.max(292, p.sx - bw - 34) : Math.min(w - 298 - bw, p.sx + 44);
    const ex = p.side < 0 ? lx + bw : lx;

    const path = document.createElementNS(ns, 'path');
    path.setAttribute('class', 'callout-line');
    path.setAttribute('d', `M ${p.sx.toFixed(1)} ${p.sy.toFixed(1)} L ${(p.sx + p.side * 18).toFixed(1)} ${p.ly.toFixed(1)} L ${ex.toFixed(1)} ${p.ly.toFixed(1)}`);
    g.appendChild(path);

    const dot = document.createElementNS(ns, 'circle');
    dot.setAttribute('class', 'callout-dot');
    dot.setAttribute('cx', p.sx.toFixed(1));
    dot.setAttribute('cy', p.sy.toFixed(1));
    dot.setAttribute('r', '2.8');
    g.appendChild(dot);

    const rect = document.createElementNS(ns, 'rect');
    rect.setAttribute('class', 'callout-box');
    rect.setAttribute('x', lx.toFixed(1));
    rect.setAttribute('y', (p.ly - 10).toFixed(1));
    rect.setAttribute('width', bw.toFixed(1));
    rect.setAttribute('height', '19');
    rect.setAttribute('rx', '2');
    g.appendChild(rect);

    const txt = document.createElementNS(ns, 'text');
    txt.setAttribute('class', 'callout-text');
    txt.setAttribute('x', (lx + 6).toFixed(1));
    txt.setAttribute('y', (p.ly + 3).toFixed(1));
    txt.textContent = label;
    g.appendChild(txt);

    g.addEventListener('click', () => selectNode(p.name));
    calloutSvg.appendChild(g);
  }
}



// =========================================================================
// 7B. WB-1 ENGINEERING DRAWER TABS, PARAMS/BOM, CAD SVG, 3D SPATIAL PINS
// =========================================================================
function switchWbTab(tabId) {
  document.querySelectorAll('#wb-tab-bar button').forEach((b) => {
    b.classList.toggle('active', b.dataset.tab === tabId);
  });
  document.querySelectorAll('.wb-pane').forEach((p) => {
    p.classList.toggle('active', p.id === `wb-pane-${tabId}`);
  });
}
document.querySelectorAll('#wb-tab-bar button').forEach((btn) => {
  btn.addEventListener('click', () => switchWbTab(btn.dataset.tab));
});

document.getElementById('btn-svg-expand').addEventListener('click', openSvgLightbox);
document.getElementById('btn-svg-lightbox-close').addEventListener('click', () => {
  document.getElementById('svg-lightbox').classList.remove('show');
});
document.getElementById('svg-lightbox').addEventListener('click', (ev) => {
  if (ev.target.id === 'svg-lightbox') ev.target.classList.remove('show');
});
window.addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape') document.getElementById('svg-lightbox').classList.remove('show');
});

function paramDisplayLabel(paramId) {
  const list = (currentPartsSpec && Array.isArray(currentPartsSpec.parameters)) ? currentPartsSpec.parameters : [];
  const found = list.find((item) => item && item.id === paramId);
  return formatIdentifierZh(paramId, found && found.label);
}


function renderParamsAndBomPane() {
  const el = document.getElementById('wb-params-list');
  const isEn = currentLang === 'en';
  if (!currentPartsSpec) {
    el.innerHTML = isEn
      ? '<span style="color:var(--ink-muted);">Load parts.json v1.2 to inspect parameters, datums &amp; BOM.</span>'
      : '<span style="color:var(--ink-muted);">载入 parts.json v1.2 查看命名参数、共享基准与 BOM 清单。</span>';
    return;
  }
  const isInteractive = bridgeConnected || pagesSandboxMode;
  const rows = [];
  const caps = (bridgeState && bridgeState.capabilities) || {};
  const params = currentPartsSpec.parameters || [];
  if (isInteractive && (caps.can_rebuild || caps.can_simulate)) {
    const rbBtn = caps.can_rebuild
      ? `<button class="wb-mini-btn accent-btn" onclick="window.__SPECBUILDER_WB__.bridgeRebuild()">${isEn ? 'Rebuild 3D' : '重编 3D'}</button>` : '';
    const simBtn = caps.can_simulate
      ? `<button class="wb-mini-btn" onclick="window.__SPECBUILDER_WB__.bridgeSimulate()">${isEn ? 'Run FEA' : '运行 FEA'}</button>` : '';
    const autoChk = caps.can_rebuild
      ? `<label style="display:inline-flex;align-items:center;gap:3px;font-size:9.5px;color:var(--ink-muted);cursor:pointer;">` +
        `<input type="checkbox" ${autoRebuildEnabled ? 'checked' : ''} onchange="window.__SPECBUILDER_WB__.setAutoRebuild(this.checked)" />${isEn ? 'Auto-3D' : '自动重编 3D'}</label>` : '';
    rows.push(`<div class="wb-action-strip">${rbBtn}${simBtn}${autoChk}</div>`);
  }
  if (params.length > 0) {
    const hdr = bridgeConnected
      ? `<div style="font-weight:700;color:#16a34a;margin-bottom:2px;">${isEn ? 'LIVE PARAMETERS (WB-3 BRIDGE)' : '实时参数调节（WB-3 已联动）'}</div>`
      : (pagesSandboxMode
        ? `<div style="font-weight:700;color:#0f766e;margin-bottom:2px;">${isEn ? 'INTERACTIVE PARAMETERS (PAGES DEMO)' : '在线参数交互（Pages 沙箱）'}</div>`
        : `<div style="font-weight:700;color:var(--accent);margin-bottom:2px;">${isEn ? 'NAMED PARAMETERS (READ-ONLY)' : '命名参数列表（WB-1 只读）'}</div>`);
    rows.push(hdr);
    for (const p of params) {
      const isLocked = Boolean(p.locked);
      const lockTag = isLocked ? `<span class="wb-badge locked">${isEn ? 'LOCKED' : '已锁定'}</span>` : '';
      const pLabel = isEn ? p.id : formatIdentifierZh(p.id, p.label);
      const rng = (p.min !== undefined || p.max !== undefined) ? `[${p.min ?? '-'}..${p.max ?? '-'}]` : '';
      if (isInteractive && (p.type === 'float' || p.type === 'int')) {
        const pmin = p.min !== undefined ? p.min : 0;
        const pmax = p.max !== undefined ? p.max : Math.max(10, Number(p.value) * 2);
        const pstep = p.step !== undefined ? p.step : (p.type === 'int' ? 1 : 0.1);
        rows.push(
          `<div class="wb-param-edit">` +
          `<div class="wb-param-edit-top"><span title="${p.id}"><b>${pLabel}</b> ${lockTag}</span>` +
          `<span style="display:flex;gap:3px;align-items:center;flex-shrink:0;">` +
          `<b id="wb-pval-${p.id}">${p.value}</b>${p.unit || ''}` +
          `<button class="wb-mini-btn" onclick="window.__SPECBUILDER_WB__.bridgeLockParam('${p.id}', ${!isLocked})">${isLocked ? (isEn ? 'Unlock' : '解锁') : (isEn ? 'Lock' : '锁定')}</button>` +
          `</span></div>` +
          `<div class="wb-param-slider-row">` +
          `<input type="range" id="wb-pslider-${p.id}" min="${pmin}" max="${pmax}" step="${pstep}" value="${p.value}" ${isLocked ? 'disabled' : ''} ` +
          `oninput="document.getElementById('wb-pval-${p.id}').textContent=this.value" />` +
          `<button class="wb-mini-btn accent-btn" ${isLocked ? 'disabled' : ''} onclick="window.__SPECBUILDER_WB__.bridgePatchParam('${p.id}')">${isEn ? 'Apply' : '应用'}</button>` +
          `</div></div>`
        );
      } else {
        rows.push(
          `<div class="wb-param-row">` +
          `<span title="${p.id}" style="overflow:hidden;text-overflow:ellipsis;"><b>${pLabel}</b> ${lockTag}<br><span style="color:var(--ink-faint);font-size:9px;">${rng}</span></span>` +
          `<span style="font-weight:700;color:var(--ink);white-space:nowrap;">${p.value} ${p.unit || ''}</span>` +
          `</div>`
        );
      }
    }
  }
  const datums = currentPartsSpec.datums || [];
  if (datums.length > 0) {
    rows.push(`<div style="font-weight:700;color:var(--accent);margin-top:4px;">${isEn ? 'SHARED DATUMS' : '共享基准 (Shared Datums)'}</div>`);
    const resolvedD = (bridgeState && bridgeState.resolved_datums) || {};
    for (const d of datums) {
      const dLabel = isEn ? d.id : formatIdentifierZh(d.id, d.label);
      const rd = resolvedD[d.id];
      const numVal = (rd && typeof rd === 'object' && typeof rd.evaluated_value === 'number')
        ? rd.evaluated_value
        : (typeof rd === 'number' ? rd : null);
      const valStr = numVal !== null ? `${Number(numVal).toFixed(1)}` : (d.expression || (d.count ? `${d.count}x` : (isEn ? 'curve' : '曲线')));
      rows.push(
        `<div class="wb-param-row"><span title="${d.id}" style="overflow:hidden;text-overflow:ellipsis;"><b>${dLabel}</b></span><span style="color:var(--ink-muted);font-size:9.5px;white-space:nowrap;">${valStr}</span></div>`
      );
    }
  }
  const secs = currentPartsSpec.sections || [];
  const totalParts = secs.reduce((a, s) => a + (s.parts || []).length, 0);
  rows.push(`<div style="font-weight:700;color:var(--accent);margin-top:4px;">${isEn ? `BOM (${totalParts} PARTS)` : `零件清单 BOM (${totalParts} 件)`}</div>`);
  for (const s of secs) {
    for (const p of (s.parts || [])) {
      const partLabel = isEn ? p.id : formatIdentifierZh(p.id, /[^\x00-\x7F]/.test(p.name || '') ? p.name : null);
      const matLabel = isEn ? p.material_id : formatIdentifierZh(p.material_id);
      rows.push(
        `<div class="wb-param-row" style="cursor:pointer;" onclick="window.__SPECBUILDER_WB__.selectPart('${p.id}')">` +
        `<span title="${p.id}" style="overflow:hidden;text-overflow:ellipsis;"><b>${partLabel}</b></span><span title="${p.material_id}" style="color:var(--ink-muted);font-size:9.5px;white-space:nowrap;">${matLabel}</span></div>`
      );
    }
  }
  el.innerHTML = rows.join('');
}


function applyReviewReport(rev, autoSwitch = false) {
  currentReviewData = rev;
  const el = document.getElementById('wb-review-list');
  const isEn = currentLang === 'en';
  if (!rev) {
    el.innerHTML = isEn
      ? '<span style="color:var(--ink-muted);">No engineering-review.json loaded. Select asset 07 (Cantilever Bracket FEA) to inspect a real CalculiX closed loop.</span>'
      : '<span style="color:var(--ink-muted);">当前资产未载入评审 JSON；切换资产「07 · 悬臂支架 FEA 闭环」即可在线体验真实 CalculiX 应力反改闭环。</span>';
    overlayPinSvg.innerHTML = '';
    return;
  }
  const isInteractive = bridgeConnected || pagesSandboxMode;
  const caps = (bridgeState && bridgeState.capabilities) || {};
  const vcls = rev.verdict === 'PASS' ? 'pass' : (rev.verdict === 'HARD_VETO' ? 'veto' : 'revise');
  const verdictTxt = isEn ? rev.verdict : (VERDICT_ZH[rev.verdict] || rev.verdict);
  const domainTxt = isEn ? (rev.domain || 'review') : (DOMAIN_ZH[rev.domain] || rev.domain || '综合评审');
  const rows = [];
  if (isInteractive && caps.can_simulate) {
    rows.push(
      `<div class="wb-action-strip">` +
      `<button class="wb-mini-btn accent-btn" style="flex:1;" onclick="window.__SPECBUILDER_WB__.bridgeSimulate()">${isEn ? 'Re-Run Real FEA Simulation' : '重新运行真实 FEA 仿真'}</button>` +
      `</div>`
    );
  }
  rows.push(
    `<div class="wb-param-row"><span><b>${domainTxt}</b> · ${isEn ? `R${rev.round || 1}` : `第 ${rev.round || 1} 轮`}</span><span><span class="wb-badge ${vcls}">${verdictTxt}</span> <b>${rev.overall_score ?? '-'}/10</b></span></div>`
  );
  for (const hv of (rev.hard_vetoes || [])) {
    rows.push(`<div class="wb-param-row" style="border-color:#dc2626;"><span><b style="color:#dc2626;">${isEn ? `VETO: ${hv.code}` : `硬否决 VETO：${hv.code}`}</b><br>${hv.message}</span></div>`);
  }
  const dPatches = Array.isArray(rev.design_patches) ? rev.design_patches : [];
  if (dPatches.length > 0) {
    rows.push(`<div style="font-weight:700;color:#16a34a;margin-top:2px;">${isEn ? 'RECOMMENDED DESIGN PATCHES' : '推荐设计反改补丁 (Design Patches)'}</div>`);
    dPatches.forEach((dp, idx) => {
      const btnHtml = isInteractive
        ? `<button class="wb-mini-btn accent-btn" onclick="window.__SPECBUILDER_WB__.bridgeApplyReviewPatch(${idx})">${isEn ? 'Apply &amp; Rebuild' : '应用并重编 3D'}</button>`
        : `<span class="wb-badge scale">${isEn ? 'OFFLINE' : '离线只读'}</span>`;
      rows.push(
        `<div class="wb-param-edit" style="border-color:#16a34a;">` +
        `<div class="wb-param-edit-top"><span title="${dp.target_param}"><b>${isEn ? dp.target_param : paramDisplayLabel(dp.target_param)}</b> → <b>${dp.new_value}</b></span>${btnHtml}</div>` +
        `<div style="color:var(--ink-muted);font-size:9px;">${dp.rationale || dp.patch_id || ''}</div>` +
        `</div>`
      );
    });
  }
  for (const ov of (rev.spatial_overlays || [])) {
    const valStr = ov.value !== undefined ? `${ov.value} ${ov.unit || ''}` : '';
    rows.push(
      `<div class="wb-param-row" style="cursor:pointer;" onclick="window.__SPECBUILDER_WB__.selectPart('${ov.part_id || ''}')">` +
      `<span><b>${ov.label}</b><br><span style="color:var(--ink-faint);font-size:9px;">${isEn ? 'Hotspot' : '热点标注'} · ${ov.part_id || (isEn ? 'global' : '全局')}</span></span>` +
      `<span style="font-weight:700;white-space:nowrap;">${valStr}</span></div>`
    );
  }
  for (const sf of (rev.spatial_findings || [])) {
    rows.push(
      `<div class="wb-param-row" style="cursor:pointer;" onclick="window.__SPECBUILDER_WB__.selectPart('${sf.part_id || ''}')">` +
      `<span><b>${sf.part_id || (isEn ? 'finding' : '缺陷发现')}</b> (${sf.severity})<br><span style="color:var(--ink-muted);font-size:9px;">${sf.observation}</span></span></div>`
    );
  }
  el.innerHTML = rows.join('');
  if (currentAssetKind === 'generic_contract') {
    const scoreNum = rev.verdict === 'PASS' ? (isEn ? 'PASS' : '通过') : (rev.verdict === 'HARD_VETO' ? (isEn ? 'VETO' : '否决') : `${rev.overall_score ?? '-'}`);
    document.getElementById('hero-kpi-num').textContent = scoreNum;
    document.getElementById('hero-kpi-unit').textContent = `${domainTxt} · ${rev.overall_score ?? '-'}/10`;
  }
  if (autoSwitch) switchWbTab('review');
  logCmd(`review("${rev.review_id || 'loaded'}", ${rev.verdict})`);
}

function applySceneContract(sc) {
  currentSceneContract = sc;
  const bar = document.getElementById('scene-scale-bar');
  const badge = document.getElementById('scene-scale-badge');
  const bmHost = document.getElementById('scene-bookmarks');
  if (!sc) { bar.style.display = 'none'; return; }
  bar.style.display = 'flex';
  const sm = sc.scale_mode || 'true_physical';
  badge.textContent = sm === 'showcase_diorama' ? 'SHOWCASE DIORAMA' : 'TRUE PHYSICAL 1:1';
  bmHost.innerHTML = '';
  for (const bm of (sc.camera_bookmarks || [])) {
    const b = document.createElement('button');
    b.style.padding = '2px 5px';
    b.style.fontSize = '8.5px';
    b.textContent = bm.name.slice(0, 12);
    b.onclick = () => {
      const upZ = (sc.coordinate_system && sc.coordinate_system.up_axis === '+Z');
      const p = bm.position, t = bm.target;
      camera.position.set(p[0], upZ ? p[2] : p[1], upZ ? -p[1] : p[2]);
      controls.target.set(t[0], upZ ? t[2] : t[1], upZ ? -t[1] : t[2]);
      controls.update();
      logCmd(`bookmark("${bm.id}")`);
    };
    bmHost.appendChild(b);
  }
}

function updateSpatialOverlayPins() {
  const overlays = (currentReviewData && Array.isArray(currentReviewData.spatial_overlays))
    ? currentReviewData.spatial_overlays : [];
  if (!pinsOn || overlays.length === 0) {
    if (overlayPinSvg.childElementCount > 0) overlayPinSvg.innerHTML = '';
    return;
  }
  const w = window.innerWidth;
  const h = window.innerHeight;
  const ns = 'http://www.w3.org/2000/svg';
  const upZ = !currentPartsSpec || !currentPartsSpec.coordinate_system || currentPartsSpec.coordinate_system.up_axis === '+Z';
  const isMm = Boolean(currentPartsSpec && /mm|milli/i.test(String(currentPartsSpec.units || '')));
  const v = new THREE.Vector3();

  overlayPinSvg.innerHTML = '';
  overlays.forEach((ov, idx) => {
    if (!Array.isArray(ov.world_xyz) || ov.world_xyz.length !== 3) return;
    const [wx, wy, wz] = ov.world_xyz;
    const rawMag = Math.hypot(wx, wy, wz);
    const unitScale = (isMm || (modelRadius > 0 && modelRadius < 1.0 && rawMag > modelRadius * 8)) ? 0.001 : 1.0;
    // Map Blender/CAD +Z up (mm or m) -> glTF +Y up meters [x, z, -y]
    v.set(wx * unitScale, (upZ ? wz : wy) * unitScale, (upZ ? -wy : wz) * unitScale);
    v.project(camera);
    if (v.z > 1.0) return;
    const sx = (v.x * 0.5 + 0.5) * w;
    const sy = (-v.y * 0.5 + 0.5) * h;
    if (sx < 10 || sx > w - 10 || sy < 10 || sy > h - 10) return;

    const g = document.createElementNS(ns, 'g');
    g.setAttribute('class', 'pin-group');
    const sevCls = ov.severity === 'critical' ? 'pin-badge-critical' : (ov.severity === 'warn' ? 'pin-badge-warn' : 'pin-badge-info');
    const valText = ov.value !== undefined ? ` ${ov.value}${ov.unit || ''}` : '';
    const textStr = `${ov.label}${valText}`.slice(0, 26);
    const bw = textStr.length * 6.0 + 14;

    const circle = document.createElementNS(ns, 'circle');
    circle.setAttribute('cx', sx.toFixed(1));
    circle.setAttribute('cy', sy.toFixed(1));
    circle.setAttribute('r', '5');
    circle.setAttribute('class', sevCls);
    g.appendChild(circle);

    const rect = document.createElementNS(ns, 'rect');
    rect.setAttribute('x', (sx + 8).toFixed(1));
    rect.setAttribute('y', (sy - 10).toFixed(1));
    rect.setAttribute('width', bw.toFixed(1));
    rect.setAttribute('height', '18');
    rect.setAttribute('rx', '3');
    rect.setAttribute('class', sevCls);
    g.appendChild(rect);

    const txt = document.createElementNS(ns, 'text');
    txt.setAttribute('x', (sx + 14).toFixed(1));
    txt.setAttribute('y', (sy + 2.5).toFixed(1));
    txt.setAttribute('class', 'pin-text');
    txt.textContent = textStr;
    g.appendChild(txt);

    g.addEventListener('click', () => {
      if (ov.part_id) selectNode(ov.part_id);
      switchWbTab('review');
    });
    overlayPinSvg.appendChild(g);
  });
}

function buildContractJointSliders() {
  const dynHost = document.getElementById('contract-joints-container');
  const legHost = document.getElementById('legacy-joints-container');
  const arts = (currentPartsSpec && Array.isArray(currentPartsSpec.articulations)) ? currentPartsSpec.articulations : [];
  if (arts.length === 0) {
    dynHost.style.display = 'none';
    legHost.style.display = 'grid';
    return;
  }
  dynHost.style.display = 'flex';
  legHost.style.display = 'none';
  dynHost.innerHTML = '';
  for (const art of arts) {
    if (!contractJointValues.has(art.id)) contractJointValues.set(art.id, 0);
    const unit = art.joint_type === 'prismatic' ? (currentPartsSpec.units === 'millimeters' ? 'mm' : 'm') : '°';
    const row = document.createElement('div');
    row.className = 'slider-block';
    const lbl = document.createElement('div');
    lbl.className = 'slider-label';
    const valB = document.createElement('b');
    valB.textContent = `${contractJointValues.get(art.id)}${unit}`;
    lbl.innerHTML = `<span>${art.id.replace(/_/g, ' ')}</span>`;
    lbl.appendChild(valB);
    const inp = document.createElement('input');
    inp.type = 'range';
    inp.min = String(art.min_value);
    inp.max = String(art.max_value);
    inp.step = art.joint_type === 'prismatic' ? '0.01' : '1';
    inp.value = String(contractJointValues.get(art.id));
    inp.dataset.jointId = art.id;
    inp.addEventListener('input', () => {
      const v = Number(inp.value);
      contractJointValues.set(art.id, v);
      valB.textContent = `${v}${unit}`;
      applyKinematics();
    });
    row.appendChild(lbl);
    row.appendChild(inp);
    dynHost.appendChild(row);
  }
}

// =========================================================================
// 8. SELECTION, INSPECTOR, TREE & KINEMATICS
// =========================================================================
function getMeshTriCount(obj) {
  let t = 0;
  obj.traverse((o) => {
    if (o.isMesh && o.geometry) {
      t += o.geometry.index ? o.geometry.index.count / 3 : o.geometry.attributes.position.count / 3;
    }
  });
  return Math.round(t);
}

function updateInspector(target) {
  const boxEl = document.getElementById('inspector-box');
  const tagEl = document.getElementById('inspector-tag');
  if (!target) {
    tagEl.textContent = '就绪';
    boxEl.innerHTML = '点击任意 3D 部件或 2D 蓝图区域，查看包围盒、面数与物理尺度。';
    return;
  }
  const box = new THREE.Box3().setFromObject(target);
  const sz = box.getSize(new THREE.Vector3());
  const tris = getMeshTriCount(target);
  const parentName = target.parent && target.parent !== currentRoot ? target.parent.name : '根节点';
  const isMm = Boolean(currentPartsSpec && /mm|milli/i.test(String(currentPartsSpec.units || '')));
  const protoStr = currentAssetKind === 'planetary_engine'
    ? `${sz.x.toFixed(2)} km × ${sz.z.toFixed(2)} km × ${sz.y.toFixed(2)} km`
    : (isMm
      ? `${(sz.x * 1000).toFixed(1)} × ${(sz.z * 1000).toFixed(1)} × ${(sz.y * 1000).toFixed(1)} mm`
      : `${sz.x.toFixed(2)} m × ${sz.z.toFixed(2)} m × ${sz.y.toFixed(2)} m`);
  const parentShort = parentName.replace(/^\d+_/, '').replace(/_/g, ' ').toUpperCase();
  tagEl.textContent = parentShort;
  boxEl.innerHTML =
    `<b>${target.name}</b><br>` +
    `面数：<b>${tris.toLocaleString()}</b> · 尺寸：<b>${protoStr}</b>`;
}

function clearSelection() {
  if (!currentRoot) return;
  currentRoot.traverse((obj) => {
    if (obj.isMesh && obj.material && originalEmissives.has(obj.uuid)) {
      obj.material.emissive.copy(originalEmissives.get(obj.uuid));
    }
  });
  selectedName = null;
  if (isolatedMode) {
    isolatedMode = false;
    document.getElementById('btn-isolate').classList.remove('active');
    currentRoot.traverse((o) => { if (o.isMesh) o.visible = true; });
  }
  document.querySelectorAll('.part-row, .sch-part, .seq-pill').forEach((el) => el.classList.remove('selected', 'active'));
  updateInspector(null);
}

function selectNode(name) {
  clearSelection();
  if (!currentRoot) return;
  const target = currentRoot.getObjectByName(name);
  if (!target) return;
  selectedName = name;
  const hiHex = currentPreset === 'night' ? 0x0ea5e9 : (currentPreset === 'sand' ? 0xb87918 : 0xd92d20);
  target.traverse((obj) => {
    if (obj.isMesh && obj.material && obj.material.emissive) {
      obj.material.emissive.setHex(hiHex);
    }
  });
  document.querySelectorAll(`.part-row[data-name="${name}"]`).forEach((el) => {
    el.classList.add('selected');
    el.scrollIntoView({ block: 'nearest' });
  });
  document.querySelectorAll(`.sch-part[data-part="${name}"]`).forEach((el) => el.classList.add('selected'));
  document.querySelectorAll(`.seq-pill[data-target="${name}"]`).forEach((el) => el.classList.add('active'));
  updateInspector(target);
  document.getElementById('status-short').textContent = (CALLOUT_LABELS[name] || name.replace(/_/g, ' ').toUpperCase()).slice(0, 18);
  logCmd(`select("${name}")`);
}

function applyExplosion(t) {
  if (!currentRoot) return;
  currentRoot.traverse((obj) => {
    const base = basePositions.get(obj.uuid);
    const vec = EXPLODE_VECTORS[obj.name];
    if (base && vec) obj.position.copy(base).addScaledVector(vec, t);
  });
  document.getElementById('meta-explode').textContent = `${Math.round(t * 100)}%`;
  if (lookDevState.edge_creases) rebuildEdgeCreases();
}

function applyKinematics() {
  if (!currentRoot) return;
  const arts = (currentPartsSpec && Array.isArray(currentPartsSpec.articulations)) ? currentPartsSpec.articulations : [];
  if (arts.length > 0) {
    const upZ = !currentPartsSpec.coordinate_system || currentPartsSpec.coordinate_system.up_axis === '+Z';
    const qDelta = new THREE.Quaternion();
    for (const art of arts) {
      const obj = currentRoot.getObjectByName(art.part_id);
      if (!obj) continue;
      const val = Number(contractJointValues.get(art.id) ?? 0);
      const ax = art.axis || [0, 0, 1];
      // Map Blender +Z up axis -> glTF +Y up [ax, az, -ay]
      const gltfAxis = new THREE.Vector3(ax[0], upZ ? ax[2] : ax[1], upZ ? -ax[1] : ax[2]).normalize();
      if (art.joint_type === 'revolute' && baseQuaternions.has(obj.uuid)) {
        qDelta.setFromAxisAngle(gltfAxis, THREE.MathUtils.degToRad(val));
        obj.quaternion.copy(baseQuaternions.get(obj.uuid)).premultiply(qDelta);
      } else if (art.joint_type === 'prismatic' && basePositions.has(obj.uuid)) {
        const expT = Number(explodeSlider.value) / 100;
        const baseP = basePositions.get(obj.uuid).clone();
        const ev = EXPLODE_VECTORS[obj.name];
        if (ev) baseP.addScaledVector(ev, expT);
        obj.position.copy(baseP).addScaledVector(gltfAxis, val);
      }
    }
    return;
  }

  const defDeg = Number(deflectorSlider.value);
  const craneDeg = Number(craneSlider.value);
  deflectorVal.textContent = `${defDeg}°`;
  craneVal.textContent = `${craneDeg}°`;

  const deflector = currentRoot.getObjectByName('vector_deflector_louvers');
  if (deflector && baseRotations.has(deflector.uuid)) {
    const b = baseRotations.get(deflector.uuid);
    deflector.rotation.set(b.x, b.y + THREE.MathUtils.degToRad(defDeg), b.z);
  }
  const crane = currentRoot.getObjectByName('slewing_crane_boom');
  if (crane && baseRotations.has(crane.uuid)) {
    const b = baseRotations.get(crane.uuid);
    crane.rotation.set(b.x, b.y + THREE.MathUtils.degToRad(craneDeg), b.z);
  }
  const dumpBed = currentRoot.getObjectByName('ore_dump_hopper_bed');
  if (dumpBed && baseRotations.has(dumpBed.uuid)) {
    const tilt = Math.max(0, Math.min(36, craneDeg * 0.3));
    const b = baseRotations.get(dumpBed.uuid);
    dumpBed.rotation.set(b.x, b.y, b.z - THREE.MathUtils.degToRad(tilt));
  }
  const steerAxle = currentRoot.getObjectByName('front_steer_axle_bogie');
  if (steerAxle && baseRotations.has(steerAxle.uuid)) {
    const b = baseRotations.get(steerAxle.uuid);
    steerAxle.rotation.set(b.x, b.y + THREE.MathUtils.degToRad(defDeg * 0.8), b.z);
  }
  const swingGate = currentRoot.getObjectByName('rear_tailgate_swing_gate');
  if (swingGate && baseRotations.has(swingGate.uuid)) {
    const swing = Math.max(0, Math.min(40, craneDeg * 0.33));
    const b = baseRotations.get(swingGate.uuid);
    swingGate.rotation.set(b.x, b.y, b.z + THREE.MathUtils.degToRad(swing));
  }
  const radarDish = currentRoot.getObjectByName('orbital_radar_dish_array');
  if (radarDish && baseRotations.has(radarDish.uuid)) {
    const b = baseRotations.get(radarDish.uuid);
    radarDish.rotation.set(b.x, b.y + THREE.MathUtils.degToRad(craneDeg), b.z);
  }
  const lidarTurret = currentRoot.getObjectByName('orbital_lidar_turret');
  if (lidarTurret && baseRotations.has(lidarTurret.uuid)) {
    const b = baseRotations.get(lidarTurret.uuid);
    lidarTurret.rotation.set(b.x, b.y + THREE.MathUtils.degToRad(craneDeg), b.z);
  }
  const drillMast = currentRoot.getObjectByName('cryo_core_drill_mast');
  if (drillMast && baseRotations.has(drillMast.uuid)) {
    const pitch = Math.max(0, Math.min(44, defDeg * 2.2));
    const b = baseRotations.get(drillMast.uuid);
    drillMast.rotation.set(b.x, b.y, b.z - THREE.MathUtils.degToRad(pitch));
  }
}

function buildTreeUI(root) {
  treeEl.innerHTML = '';
  const seqPills = document.getElementById('sequence-pills');
  seqPills.innerHTML = '';

  let tris = 0, drawCalls = 0, semanticNodes = 0;
  for (const sec of root.children) {
    semanticNodes += 1 + sec.children.length;
  }
  root.traverse((obj) => {
    if (obj.isMesh) {
      drawCalls += 1;
      const g = obj.geometry;
      tris += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
      if (obj.material && obj.material.emissive && !originalEmissives.has(obj.uuid)) {
        originalEmissives.set(obj.uuid, obj.material.emissive.clone());
      }
    }
  });

  const box = new THREE.Box3().setFromObject(root);
  modelCenter = box.getCenter(new THREE.Vector3());
  modelSize = box.getSize(new THREE.Vector3());
  modelRadius = Math.max(modelSize.length() * 0.5, 0.02);

  // Adapt camera clipping, light distance, shadow frustum, and ground grid smoothly to any scale (cm -> km)
  camera.near = Math.max(0.001, modelRadius * 0.015);
  camera.far = Math.max(120, modelRadius * 48);
  camera.updateProjectionMatrix();

  const sSpan = Math.max(modelRadius * 1.85, 0.08);
  keyLight.shadow.camera.left = -sSpan;
  keyLight.shadow.camera.right = sSpan;
  keyLight.shadow.camera.top = sSpan;
  keyLight.shadow.camera.bottom = -sSpan;
  keyLight.shadow.camera.near = Math.max(0.005, modelRadius * 0.15);
  keyLight.shadow.camera.far = Math.max(2.0, modelRadius * 18);
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = Math.max(0.0005, modelRadius * 0.008);
  keyLight.shadow.camera.updateProjectionMatrix();
  positionKeyAndRimLights();

  const groundOffset = Math.max(0.0004, modelRadius * 0.004);
  shadowFloor.position.set(modelCenter.x, box.min.y - groundOffset, modelCenter.z);
  shadowFloor.scale.setScalar(Math.max(0.015, modelRadius / 15.0));
  gridHelper.position.set(modelCenter.x, box.min.y - groundOffset * 0.5, modelCenter.z);
  gridHelper.scale.setScalar(Math.max(0.006, modelRadius / 14.0));
  reticleRing.position.set(modelCenter.x, box.min.y + groundOffset * 0.5, modelCenter.z);
  reticleRing.scale.setScalar(Math.max(0.006, modelRadius / 14.0));

  // Metrics & Donut Gauge
  const roundedTris = Math.round(tris);
  const triBudget = (currentPartsSpec && currentPartsSpec.total_triangle_budget) || (roundedTris > 30000 ? 90000 : 25000);
  const pct = Math.min(100, Math.round((roundedTris / triBudget) * 100));
  const isMmSpec = Boolean(currentPartsSpec && /mm|milli/i.test(String(currentPartsSpec.units || '')));
  document.getElementById('sp-tris').textContent = `${roundedTris.toLocaleString()} 面 · ${drawCalls} DC`;
  document.getElementById('sp-nodes').textContent = `${semanticNodes} 个语义节点`;
  document.getElementById('sp-span').textContent = currentAssetKind === 'planetary_engine'
    ? `${modelSize.x.toFixed(1)} m (${modelSize.x.toFixed(1)} km)`
    : (isMmSpec
      ? `${(modelSize.x * 1000).toFixed(1)} × ${(modelSize.z * 1000).toFixed(1)} mm`
      : `${modelSize.x.toFixed(2)} × ${modelSize.z.toFixed(2)} m`);
  document.getElementById('sp-height').textContent = currentAssetKind === 'planetary_engine'
    ? `${modelSize.y.toFixed(2)} m (${modelSize.y.toFixed(2)} km)`
    : (isMmSpec ? `${(modelSize.y * 1000).toFixed(1)} mm` : `${modelSize.y.toFixed(2)} m`);
  document.getElementById('gauge-text').textContent = `${pct}%`;
  document.getElementById('gauge-sub').textContent = `${roundedTris.toLocaleString()} / ${triBudget.toLocaleString()} tris`;
  document.getElementById('gauge-arc').setAttribute('stroke-dashoffset', (138.2 * (1 - pct / 100)).toFixed(1));

  root.children.forEach((child, idx) => {
    const secEl = document.createElement('div');
    secEl.className = 'sec-row';
    secEl.title = child.name;
    secEl.dataset.search = `${child.name} ${formatIdentifierZh(child.name)}`.toLowerCase();
    secEl.innerHTML = `<span>▸ ${formatIdentifierZh(child.name)}</span><span class="sec-count">${child.children.length}</span>`;
    secEl.onclick = () => selectNode(child.name);
    treeEl.appendChild(secEl);

    // Sequence pill in center viewport
    const sp = document.createElement('button');
    sp.className = 'seq-pill';
    sp.dataset.target = child.name;
    sp.textContent = String(idx + 1);
    sp.title = child.name;
    sp.onclick = () => selectNode(child.name);
    seqPills.appendChild(sp);

    for (const part of child.children) {
      const pEl = document.createElement('div');
      pEl.className = 'part-row';
      pEl.dataset.name = part.name;
      pEl.dataset.search = `${child.name} ${part.name}`.toLowerCase();
      const labelSpan = document.createElement('span');
      labelSpan.textContent = part.name;
      labelSpan.style.overflow = 'hidden';
      labelSpan.style.textOverflow = 'ellipsis';
      const eye = document.createElement('button');
      eye.className = 'eye-btn';
      eye.textContent = '👁';
      eye.onclick = (ev) => {
        ev.stopPropagation();
        part.visible = !part.visible;
        pEl.classList.toggle('hidden-node', !part.visible);
      };
      pEl.appendChild(labelSpan);
      pEl.appendChild(eye);
      pEl.onclick = () => selectNode(part.name);
      treeEl.appendChild(pEl);
    }
  });
}

function setCameraPreset(preset) {
  const c = modelCenter;
  const r = modelRadius;
  document.querySelectorAll('.cam-strip button[data-cam]').forEach((b) => {
    b.classList.toggle('active', b.dataset.cam === preset);
  });
  if (preset === 'hero') {
    controls.target.set(c.x, c.y + modelSize.y * 0.04, c.z);
    camera.position.set(c.x + r * 1.56, c.y + r * 0.86, c.z + r * 1.56);
  } else if (preset === 'elevation') {
    controls.target.copy(c);
    camera.position.set(c.x, c.y + r * 0.08, c.z + r * 2.15);
  } else if (preset === 'side') {
    controls.target.copy(c);
    camera.position.set(c.x + r * 2.15, c.y + r * 0.08, c.z);
  } else if (preset === 'crown') {
    controls.target.set(c.x, c.y + modelSize.y * 0.36, c.z);
    camera.position.set(c.x + r * 0.38, c.y + modelSize.y * 1.38, c.z + r * 0.50);
  } else if (preset === 'shoulder') {
    controls.target.set(c.x + modelSize.x * 0.18, c.y + modelSize.y * 0.08, c.z + modelSize.z * 0.12);
    camera.position.set(c.x + r * 0.82, c.y + r * 0.52, c.z + r * 0.66);
  } else if (preset === 'top') {
    controls.target.copy(c);
    camera.position.set(c.x, c.y + r * 2.45, c.z + 0.01);
  }
  controls.update();
  logCmd(`camera("${preset}")`);
}

// =========================================================================
// 9. ASSET, MATERIAL HYDRATION & PARTS.JSON LOADERS
// =========================================================================
function hydrateMaterialsFromContract() {
  if (!currentRoot) return;
  const specMatMap = new Map();
  if (currentPartsSpec && Array.isArray(currentPartsSpec.materials)) {
    for (const m of currentPartsSpec.materials) {
      if (m && m.id) specMatMap.set(m.id, m);
    }
  }
  currentRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mat = obj.material;
    if (mat.map) return; // already has baked diffuse texture
    const matKey = (mat.name || '').replace(/\.\d+$/, '');
    const specM = specMatMap.get(matKey);
    const fbM = FALLBACK_PBR_MATERIALS[matKey];

    // Blender glTF drops unbaked procedural Cycles node graphs to default white #ffffff -> hydrate exact PBR!
    const isDefaultWhite = mat.color && mat.color.r > 0.98 && mat.color.g > 0.98 && mat.color.b > 0.98;
    if (specM && (isDefaultWhite || specM.base_color_hex)) {
      if (specM.base_color_hex && isDefaultWhite) mat.color.set(specM.base_color_hex);
      if (typeof specM.metallic === 'number') mat.metalness = specM.metallic;
      if (typeof specM.roughness === 'number') mat.roughness = specM.roughness;
      if (specM.emission_color_hex && Number(specM.emission_strength || 0) > 0) {
        mat.emissive.set(specM.emission_color_hex);
        mat.emissiveIntensity = Math.min(3.5, Math.max(1.2, Number(specM.emission_strength) * 0.35));
      }
      mat.needsUpdate = true;
    } else if (fbM && isDefaultWhite) {
      mat.color.set(fbM.hex);
      mat.metalness = fbM.metallic;
      mat.roughness = fbM.roughness;
      if (fbM.emissive) {
        mat.emissive.set(fbM.emissive);
        mat.emissiveIntensity = fbM.emissiveIntensity || 2.0;
      }
      mat.needsUpdate = true;
    }
    if (mat.emissive) {
      originalEmissives.set(obj.uuid, mat.emissive.clone());
    }
  });
}

function applyPartsContract(spec) {
  currentPartsSpec = spec;
  if (!spec) return;
  const pid = String(spec.project_id || '');
  const isSulawesi = /sulawesi|planetary/i.test(pid);
  if (!isSulawesi && currentAssetKind === 'planetary_engine') {
    currentAssetKind = 'generic_contract';
  }
  if (pid) {
    const prettyTitle = pid.replace(/_/g, ' ').toUpperCase();
    document.getElementById('hud-title').textContent = prettyTitle;
    if (!isSulawesi) {
      document.getElementById('division-label').textContent = `SPECBUILDER-3D // ${prettyTitle}`;
      const unitStr = (spec.units || 'meters').toUpperCase();
      const revStr = bridgeState && bridgeState.current_revision ? ` · ${bridgeState.current_revision}` : '';
      document.getElementById('hud-subtitle').textContent = `${(spec.domain_profile || 'ENGINEERING CONTRACT').replace(/_/g, ' ').toUpperCase()} · ${unitStr}${revStr}`;
      if (!currentReviewData) {
        const pCount = Array.isArray(spec.parameters) ? spec.parameters.length : 0;
        document.getElementById('hero-kpi-num').textContent = String(pCount || (spec.sections || []).length);
        document.getElementById('hero-kpi-unit').textContent = pCount ? 'LIVE PARAMETRIC VARS' : 'CONTRACT SECTIONS';
      }
    }
  }
  if (spec.domain_profile) {
    document.getElementById('sp-class').textContent = spec.domain_profile.replace(/_/g, ' ').toUpperCase();
  }
  if (Array.isArray(spec.articulations) && spec.articulations.length > 0) {
    const a0 = spec.articulations[0];
    document.getElementById('kin1-label').textContent = a0.id.replace(/_/g, ' ').slice(0, 16);
    deflectorSlider.min = a0.min_value ?? -20;
    deflectorSlider.max = a0.max_value ?? 20;
    if (spec.articulations.length > 1) {
      const a1 = spec.articulations[1];
      document.getElementById('kin2-label').textContent = a1.id.replace(/_/g, ' ').slice(0, 16);
      craneSlider.min = a1.min_value ?? -120;
      craneSlider.max = a1.max_value ?? 120;
    }
  }
  hydrateMaterialsFromContract();
  buildContractJointSliders();
  renderParamsAndBomPane();
  render2DSchematic();
  renderSiteMap();
  renderElevationProfile();
  applyKinematics();
  if (currentRoot) buildTreeUI(currentRoot);
  logCmd(`contract("${spec.project_id || 'parts.json'}")`);
}

const loader = new GLTFLoader();
function loadGlbUrl(url, label, opts = {}) {
  const preserveCamera = Boolean(opts && opts.preserveCamera);
  const savedCamPos = preserveCamera ? camera.position.clone() : null;
  const savedTarget = preserveCamera ? controls.target.clone() : null;
  document.getElementById('status-short').textContent = preserveCamera ? 'RELOADING...' : 'LOADING...';
  loader.load(
    url,
    (gltf) => {
      if (currentRoot) scene.remove(currentRoot);
      basePositions.clear();
      baseRotations.clear();
      baseQuaternions.clear();
      originalEmissives.clear();
      originalMaterialProps.clear();

      currentRoot = gltf.scene;
      currentRoot.traverse((obj) => {
        basePositions.set(obj.uuid, obj.position.clone());
        baseRotations.set(obj.uuid, obj.rotation.clone());
        baseQuaternions.set(obj.uuid, obj.quaternion.clone());
        if (obj.isMesh && obj.material) {
          obj.material = obj.material.clone();
          obj.castShadow = true;
          obj.receiveShadow = true;
          originalMaterialProps.set(obj.uuid, {
            opacity: obj.material.opacity ?? 1.0,
            transparent: Boolean(obj.material.transparent),
            roughness: typeof obj.material.roughness === 'number' ? obj.material.roughness : 0.45,
            metalness: typeof obj.material.metalness === 'number' ? obj.material.metalness : 0.5,
            hasNativeBump: Boolean(obj.material.bumpMap || obj.material.normalMap),
          });
        }
      });
      scene.add(currentRoot);

      const low = label.toLowerCase();
      if (low.includes('cn373') || currentRoot.getObjectByName('ore_dump_hopper_bed')) {
        currentAssetKind = 'cn373';
        document.getElementById('hud-title').textContent = 'CN-373 ORE HAULER';
        document.getElementById('hud-subtitle').textContent = '7-AXLE ARTICULATED HEAVY MINING TRANSPORT · 1:1';
        document.getElementById('hero-kpi-num').textContent = '14×14';
        document.getElementById('hero-kpi-unit').textContent = 'ALL-WHEEL DRIVE · 36° TILT';
      } else if (low.includes('pylon') || currentRoot.getObjectByName('lattice_tower_mast')) {
        currentAssetKind = 'pylon';
        document.getElementById('hud-title').textContent = 'RELAY PYLON MK-IV';
        document.getElementById('hud-subtitle').textContent = 'PERMAFROST HIGH-VOLTAGE & SEARCHLIGHT TOWER';
        document.getElementById('hero-kpi-num').textContent = '500 kV';
        document.getElementById('hero-kpi-unit').textContent = 'CRYO GRID RELAY';
      } else if (low.includes('jet') || currentRoot.getObjectByName('nozzle_petals_ring')) {
        currentAssetKind = 'jet_engine';
        document.getElementById('hud-title').textContent = 'JET ENGINE v4.4';
        document.getElementById('hud-subtitle').textContent = 'OPEN-SPINE AFTERBURNING TURBOFAN · BAKED PBR';
        document.getElementById('hero-kpi-num').textContent = '155 kN';
        document.getElementById('hero-kpi-unit').textContent = 'AFTERBURNER THRUST · 36 FLAPS';
      } else if (low.includes('crawler') || currentRoot.getObjectByName('orbital_lidar_turret')) {
        currentAssetKind = 'crawler';
        document.getElementById('hud-title').textContent = 'UEG COMMAND CRAWLER';
        document.getElementById('hud-subtitle').textContent = 'ARCTIC MOBILE COMMAND & ICE-CORE SURVEY RIG · 1:1';
        document.getElementById('hero-kpi-num').textContent = '4×TRK';
        document.getElementById('hero-kpi-unit').textContent = 'LIDAR + 45° CRYO DRILL';
      } else if (low.includes('base') || currentRoot.getObjectByName('sulawesi03_main_01')) {
        currentAssetKind = 'base_scene';
        document.getElementById('hud-title').textContent = 'SULAWESI 03 BASE';
        document.getElementById('hud-subtitle').textContent = '16-INSTANCE PERMAFROST COMPLEX · 4 UNIQUE ASSETS';
        document.getElementById('hero-kpi-num').textContent = '16';
        document.getElementById('hero-kpi-unit').textContent = 'INSTANCED ASSEMBLIES';
      } else if (low.includes('sulawesi') || low.includes('planetary') || currentRoot.getObjectByName('aerospike_sector_clusters')) {
        currentAssetKind = 'planetary_engine';
        document.getElementById('division-label').textContent = 'UEG · SULAWESI 03 // SPECBUILDER-3D';
        document.getElementById('hud-title').textContent = 'SULAWESI 03';
        document.getElementById('hud-subtitle').textContent = 'EQUATORIAL TORQUE PLANETARY ENGINE · 1:1000';
        document.getElementById('hero-kpi-num').textContent = '150.0';
        document.getElementById('hero-kpi-unit').textContent = 'TW · HEAVY-ION THRUST';
      } else {
        currentAssetKind = 'generic_contract';
        const titleRaw = (currentPartsSpec && currentPartsSpec.project_id) || label.replace(/\.(glb|gltf)$/i, '');
        const pretty = titleRaw.replace(/_/g, ' ').toUpperCase();
        document.getElementById('division-label').textContent = `SPECBUILDER-3D // ${pretty}`;
        document.getElementById('hud-title').textContent = pretty;
        const unitStr = ((currentPartsSpec && currentPartsSpec.units) || 'METERS').toUpperCase();
        const revStr = bridgeState && bridgeState.current_revision ? ` · ${bridgeState.current_revision}` : '';
        document.getElementById('hud-subtitle').textContent = `${((currentPartsSpec && currentPartsSpec.domain_profile) || 'PARAMETRIC ASSEMBLY').replace(/_/g, ' ').toUpperCase()} · ${unitStr}${revStr}`;
      }

      buildTreeUI(currentRoot);
      hydrateMaterialsFromContract();
      rebuildCalloutTargets();
      render2DSchematic();
      renderSiteMap();
      renderElevationProfile();
      applyExplosion(Number(explodeSlider.value) / 100);
      applyKinematics();
      applyShadingModes();
      applyLookDevMaterials();

      ignitionGroup.position.set(modelCenter.x, modelCenter.y + modelSize.y * 0.44, modelCenter.z);
      const scaleFactor = Math.max(0.02, modelSize.x / 30.0);
      beamCore.scale.setScalar(scaleFactor);
      beamHalo.scale.setScalar(scaleFactor);

      if (preserveCamera && savedCamPos && savedTarget) {
        camera.position.copy(savedCamPos);
        controls.target.copy(savedTarget);
        controls.update();
      } else {
        setCameraPreset('hero');
      }
      document.getElementById('status-short').textContent = '已加载';
      logCmd(`loaded("${label}")`);
      window.__SPECBUILDER_VIEWER_READY__ = { loaded: true, label, preset: currentPreset };
    },
    undefined,
    (err) => {
      document.getElementById('status-short').textContent = 'LOAD ERR';
      logCmd(`error("${err.message || err}")`);
    }
  );
}

// =========================================================================
// 10. INTERACTIVE BINDINGS & RAYCASTING
// =========================================================================
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let pointerDown = { x: 0, y: 0 };
renderer.domElement.addEventListener('pointerdown', (e) => { pointerDown = { x: e.clientX, y: e.clientY }; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!currentRoot || Math.hypot(e.clientX - pointerDown.x, e.clientY - pointerDown.y) > 5) return;
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(currentRoot.children, true).filter((h) => h.object.visible);
  if (hits.length > 0) {
    let node = hits[0].object;
    while (node.parent && node.parent !== currentRoot && !EXPLODE_VECTORS[node.name] && node.parent.parent !== currentRoot) {
      node = node.parent;
    }
    selectNode(node.name);
  } else {
    clearSelection();
  }
});

document.querySelectorAll('#preset-strip button').forEach((btn) => {
  btn.addEventListener('click', () => applyPreset(btn.dataset.preset, true));
});
document.querySelectorAll('.cam-strip button[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => {
    controls.autoRotate = false;
    document.getElementById('btn-orbit').classList.remove('active');
    setCameraPreset(btn.dataset.cam);
  });
});
document.querySelectorAll('#shading-strip button').forEach((btn) => {
  btn.addEventListener('click', () => setShadingMode(btn.dataset.shade));
});

explodeSlider.addEventListener('input', () => {
  const pct = Number(explodeSlider.value);
  explodeVal.textContent = `${pct}%`;
  applyExplosion(pct / 100);
});
clipSlider.addEventListener('input', () => {
  const v = Number(clipSlider.value);
  if (v >= 99) {
    activeClip = false;
    clipVal.textContent = '关闭';
    document.getElementById('meta-clip').textContent = '关闭';
  } else {
    activeClip = true;
    const zCut = modelCenter.z + ((v / 100) * 2 - 1) * (modelSize.z * 0.55);
    clipPlane.constant = zCut;
    clipVal.textContent = `${zCut.toFixed(2)}m`;
    document.getElementById('meta-clip').textContent = `${zCut.toFixed(2)}m`;
  }
  applyShadingModes();
});
deflectorSlider.addEventListener('input', applyKinematics);
craneSlider.addEventListener('input', applyKinematics);

document.getElementById('btn-callouts').addEventListener('click', (e) => {
  calloutsOn = !calloutsOn;
  e.target.classList.toggle('active', calloutsOn);
  if (!calloutsOn) calloutSvg.innerHTML = '';
  logCmd(`callouts(${calloutsOn})`);
});

document.getElementById('btn-pins').addEventListener('click', (e) => {
  pinsOn = !pinsOn;
  e.target.classList.toggle('active', pinsOn);
  if (!pinsOn) overlayPinSvg.innerHTML = '';
  logCmd(`pins(${pinsOn})`);
});

document.getElementById('btn-orbit').addEventListener('click', (e) => {
  controls.autoRotate = !controls.autoRotate;
  e.target.classList.toggle('active', controls.autoRotate);
});

document.getElementById('btn-shadows').addEventListener('click', (e) => {
  shadowsOn = !shadowsOn;
  e.target.classList.toggle('active', shadowsOn);
  e.target.textContent = shadowsOn ? '阴影：开' : '阴影：关';
  shadowMat.opacity = shadowsOn ? Number(lookDevState.shadow_opacity) : 0.0;
});

document.getElementById('btn-creases').addEventListener('click', () => {
  applyLookDevState({ edge_creases: !lookDevState.edge_creases });
  logCmd(`creases(${lookDevState.edge_creases})`);
});
document.getElementById('btn-ld-creases').addEventListener('click', () => {
  applyLookDevState({ edge_creases: !lookDevState.edge_creases });
  logCmd(`creases(${lookDevState.edge_creases})`);
});
const bindLookSelect = (id, key, isLightPreset = false) => {
  const el = document.getElementById(id);
  if (!el) return;
  el.addEventListener('change', () => {
    applyLookDevState({ [key]: el.value }, isLightPreset);
    logCmd(`lookdev(${key}="${el.value}")`);
  });
};
bindLookSelect('ld-light-preset', 'lighting_preset', true);
bindLookSelect('quick-light-select', 'lighting_preset', true);
bindLookSelect('ld-tex-mode', 'texture_mode', false);
bindLookSelect('quick-tex-select', 'texture_mode', false);

const bindLookSlider = (id, key) => {
  const el = document.getElementById(id);
  if (!el) return;
  el.addEventListener('input', () => applyLookDevState({ [key]: Number(el.value) }));
};
bindLookSlider('ld-exposure', 'exposure');
bindLookSlider('ld-azimuth', 'key_azimuth_deg');
bindLookSlider('ld-elevation', 'key_elevation_deg');
bindLookSlider('ld-key-int', 'key_intensity');
bindLookSlider('ld-rim-int', 'rim_intensity');
bindLookSlider('ld-env-int', 'env_intensity');
bindLookSlider('ld-bump', 'bump_strength');
bindLookSlider('ld-tex-scale', 'texture_scale');
bindLookSlider('ld-rough', 'roughness_offset');
bindLookSlider('ld-metal', 'metalness_offset');
bindLookSlider('ld-clearcoat', 'clearcoat');

document.getElementById('btn-ld-reset').addEventListener('click', () => {
  applyLookDevState({
    lighting_preset: 'studio_soft', texture_mode: 'clean', bump_strength: 0.25,
    texture_scale: 2.0, roughness_offset: 0.0, metalness_offset: 0.0, clearcoat: 0.0, edge_creases: false,
  }, true);
  showToast('光照与表面纹理已重置为默认配置', 'ok');
});
document.getElementById('btn-ld-save').addEventListener('click', () => {
  if (window.__SPECBUILDER_WB__) window.__SPECBUILDER_WB__.bridgeSaveLookDev();
});

document.getElementById('btn-ignition').addEventListener('click', (e) => {
  ignitionOn = !ignitionOn;
  ignitionGroup.visible = ignitionOn;
  e.target.classList.toggle('ignition-on', ignitionOn);
  e.target.textContent = ignitionOn ? '点火：开' : '点火：关';
  plasmaLight.intensity = ignitionOn ? 240.0 : 0.0;
  keyLight.intensity = ignitionOn ? Number(lookDevState.key_intensity) * 0.65 : Number(lookDevState.key_intensity);
  logCmd(`plasma_ignition(${ignitionOn})`);
});

document.getElementById('btn-isolate').addEventListener('click', (e) => {
  if (!currentRoot || !selectedName) return;
  isolatedMode = !isolatedMode;
  e.target.classList.toggle('active', isolatedMode);
  const target = currentRoot.getObjectByName(selectedName);
  if (!target) return;
  const keep = new Set();
  target.traverse((o) => keep.add(o.uuid));
  currentRoot.traverse((o) => { if (o.isMesh) o.visible = !isolatedMode || keep.has(o.uuid); });
  logCmd(`isolate("${selectedName}", ${isolatedMode})`);
});

document.getElementById('btn-show-all').addEventListener('click', () => {
  if (!currentRoot) return;
  isolatedMode = false;
  document.getElementById('btn-isolate').classList.remove('active');
  currentRoot.traverse((o) => { o.visible = true; });
  document.querySelectorAll('.part-row').forEach((el) => el.classList.remove('hidden-node'));
});

document.getElementById('btn-reset').addEventListener('click', () => {
  explodeSlider.value = '0'; explodeVal.textContent = '0%';
  deflectorSlider.value = '0'; craneSlider.value = '0';
  clipSlider.value = '100'; clipVal.textContent = 'OFF'; activeClip = false;
  document.getElementById('meta-clip').textContent = 'OFF';
  applyExplosion(0); applyKinematics(); setShadingMode('solid');
  clearSelection(); setCameraPreset('hero');
  controls.autoRotate = true;
  document.getElementById('btn-orbit').classList.add('active');
  logCmd('reset_all()');
});

treeSearch.addEventListener('input', () => {
  const q = treeSearch.value.trim().toLowerCase();
  document.querySelectorAll('#tree .part-row, #tree .sec-row').forEach((el) => {
    el.style.display = (!q || (el.dataset.search || '').includes(q)) ? 'flex' : 'none';
  });
});

document.getElementById('file-input').addEventListener('change', (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  loadGlbUrl(URL.createObjectURL(f), f.name);
});
document.getElementById('parts-input').addEventListener('change', async (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  const parsed = JSON.parse(await f.text());
  if (parsed.placements && parsed.asset_catalog) applySceneContract(parsed);
  else applyPartsContract(parsed);
});
document.getElementById('svg-input').addEventListener('change', async (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  loadCadSvgText(await f.text(), f.name);
});
document.getElementById('review-input').addEventListener('change', async (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  applyReviewReport(JSON.parse(await f.text()));
});

// Drag & Drop .glb / parts.json / blueprint .svg / review .json / scene .json
const dropOverlay = document.getElementById('drop-overlay');
window.addEventListener('dragover', (e) => { e.preventDefault(); dropOverlay.classList.add('show'); });
window.addEventListener('dragleave', (e) => { if (e.relatedTarget === null) dropOverlay.classList.remove('show'); });
window.addEventListener('drop', async (e) => {
  e.preventDefault();
  dropOverlay.classList.remove('show');
  for (const f of e.dataTransfer.files) {
    if (f.name.endsWith('.glb') || f.name.endsWith('.gltf')) loadGlbUrl(URL.createObjectURL(f), f.name);
    else if (f.name.endsWith('.svg')) loadCadSvgText(await f.text(), f.name);
    else if (f.name.endsWith('.json')) {
      const obj = JSON.parse(await f.text());
      if (obj.verdict && obj.criteria_scores) applyReviewReport(obj);
      else if (obj.placements && obj.asset_catalog) applySceneContract(obj);
      else applyPartsContract(obj);
    }
  }
});

window.addEventListener('resize', () => {
  camera.aspect = host.clientWidth / host.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(host.clientWidth, host.clientHeight);
});


let tourActive = false;
let tourElapsed = 0;
let tourChapterIdx = -1;
const tourStartPos = new THREE.Vector3();
const tourStartTgt = new THREE.Vector3();
let tourStartExplode = 0;

function startTour() {
  if (!currentRoot) return;
  tourActive = true;
  tourElapsed = 0;
  tourChapterIdx = -1;
  controls.autoRotate = false;
  document.getElementById('btn-orbit').classList.remove('active');
  document.getElementById('btn-tour').classList.add('active');
  document.getElementById('tour-banner').classList.add('active');
  logCmd('auto_tour(START)');
}

function stopTour() {
  if (!tourActive) return;
  tourActive = false;
  document.getElementById('btn-tour').classList.remove('active');
  document.getElementById('tour-banner').classList.remove('active');
  logCmd('auto_tour(STOP)');
}

function stepAutoTour(dt) {
  if (!tourActive || !currentRoot) return;
  const totalDur = TOUR_CHAPTERS.reduce((a, b) => a + b.dur, 0);
  tourElapsed = (tourElapsed + dt) % totalDur;
  let acc = 0;
  let idx = 0;
  let localT = 0;
  for (let i = 0; i < TOUR_CHAPTERS.length; i++) {
    if (tourElapsed < acc + TOUR_CHAPTERS[i].dur) {
      idx = i;
      localT = (tourElapsed - acc) / TOUR_CHAPTERS[i].dur;
      break;
    }
    acc += TOUR_CHAPTERS[i].dur;
  }
  const ch = TOUR_CHAPTERS[idx];
  if (idx !== tourChapterIdx) {
    tourChapterIdx = idx;
    tourStartPos.copy(camera.position);
    tourStartTgt.copy(controls.target);
    tourStartExplode = Number(explodeSlider.value);
    document.getElementById('tour-chapter-label').textContent = ch.label;
    calloutsOn = ch.callouts;
    document.getElementById('btn-callouts').classList.toggle('active', calloutsOn);
    if (!calloutsOn) calloutSvg.innerHTML = '';
  }
  // Smooth cubic ease-in-out
  const ease = localT < 0.5 ? 4 * localT * localT * localT : 1 - Math.pow(-2 * localT + 2, 3) / 2;
  const goalPos = new THREE.Vector3(...ch.pos(modelCenter, modelRadius, modelSize));
  const goalTgt = new THREE.Vector3(...ch.tgt(modelCenter, modelSize));
  camera.position.lerpVectors(tourStartPos, goalPos, ease);
  controls.target.lerpVectors(tourStartTgt, goalTgt, ease);

  const curExp = Math.round(tourStartExplode + (ch.explode - tourStartExplode) * ease);
  explodeSlider.value = String(curExp);
  explodeVal.textContent = `${curExp}%`;
  applyExplosion(curExp / 100);

  deflectorSlider.value = String(Math.round(ch.def * ease));
  craneSlider.value = String(Math.round(ch.crane * ease));
  applyKinematics();

  document.getElementById('tour-progress-fill').style.width = `${Math.round((tourElapsed / totalDur) * 100)}%`;
}

document.getElementById('btn-tour').addEventListener('click', () => {
  if (tourActive) stopTour(); else startTour();
});
document.getElementById('btn-tour-stop').addEventListener('click', stopTour);
controls.addEventListener('start', () => { if (tourActive) stopTour(); });



const IS_EXPLICIT_BRIDGE = new URLSearchParams(window.location.search).get('bridge') === '1';
const IS_LOCAL_HOST = window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost';
const IS_PAGES_HOST =
  !IS_EXPLICIT_BRIDGE &&
  (window.location.hostname.endsWith('github.io') || (!window.location.pathname.includes('05_web_glb') && !window.location.pathname.includes('examples/threejs-viewer') && !window.location.pathname.includes('/workbench/')));

function resolveAssetUrls(key) {
  return resolveCatalogUrls(key, ASSET_CATALOG, {
    isPagesHost: IS_PAGES_HOST,
    isWebGlbDir: window.location.pathname.includes('05_web_glb'),
  });
}

function updatePhysicsStrip(projectKey) {
  return updatePhysicsStripDom(physicsBundle, projectKey);
}

async function loadCatalogAsset(key) {
  const resolved = resolveAssetUrls(key);
  if (!resolved) return;
  activeAssetKey = key;
  stopTour();
  applyReviewReport(null, false);
  if (resolved.parts) {
    try {
      const r = await fetch(resolved.parts);
      if (r.ok) {
        const d = await r.json();
        applyPartsContract(d);
        if (!bridgeConnected) initPagesSandboxForContract(d, key);
      }
    } catch (_) {}
  }
  if (resolved.svg) {
    fetch(resolved.svg).then((r) => (r.ok ? r.text() : null)).then((txt) => {
      if (txt && txt.includes('<svg')) {
        document.getElementById('cad-svg-host').innerHTML = txt;
      }
    }).catch(() => {});
  }
  if (resolved.review) {
    fetch(resolved.review).then((r) => (r.ok ? r.json() : null)).then((rv) => {
      if (rv && rv.criteria_scores) applyReviewReport(rv, key === 'bracket_fea');
    }).catch(() => {});
  }
  if (resolved.simulation) {
    fetch(resolved.simulation).then((r) => (r.ok ? r.json() : null)).then((sim) => {
      if (sim) {
        physicsBundle = { ...(physicsBundle || {}), [key]: sim };
        updatePhysicsStrip(key);
      }
    }).catch(() => {});
  }
  loadGlbUrl(resolved.glb, resolved.glb.split('/').pop());
  updatePhysicsStrip(key);
}

document.getElementById('asset-switcher').addEventListener('change', (ev) => {
  if (ev.target.value) loadCatalogAsset(ev.target.value);
});


// =========================================================================
// 12. ANIMATION LOOP (Auto-Tour + Plasma Pulse + Compass Rose + Live Waveform + Callouts)
// =========================================================================
const clock = new THREE.Clock();
const compassNeedle = document.getElementById('compass-needle');

function drawWaveform(t) {
  const w = waveCanvas.width;
  const h = waveCanvas.height;
  waveCtx.clearRect(0, 0, w, h);
  const style = getComputedStyle(document.documentElement);
  const accent = style.getPropertyValue('--accent').trim() || '#b87918';
  const muted = style.getPropertyValue('--ink-faint').trim() || '#888';

  const amp1 = 10 + Math.abs(Number(deflectorSlider.value)) * 0.45 + (ignitionOn ? 7 : 0);
  const amp2 = 7 + (Number(explodeSlider.value) / 100) * 10;

  // Secondary harmonic (muted)
  waveCtx.beginPath();
  waveCtx.strokeStyle = muted;
  waveCtx.lineWidth = 1.1;
  for (let x = 0; x <= w; x += 3) {
    const y = h * 0.5 + Math.sin(x * 0.045 - t * 2.0) * amp2;
    if (x === 0) waveCtx.moveTo(x, y); else waveCtx.lineTo(x, y);
  }
  waveCtx.stroke();

  // Primary thrust / kinematic wave (accent)
  waveCtx.beginPath();
  waveCtx.strokeStyle = accent;
  waveCtx.lineWidth = 1.7;
  for (let x = 0; x <= w; x += 2) {
    const y = h * 0.5 + Math.sin(x * 0.06 + t * (ignitionOn ? 5.2 : 2.6)) * amp1 * Math.cos(x * 0.014);
    if (x === 0) waveCtx.moveTo(x, y); else waveCtx.lineTo(x, y);
  }
  waveCtx.stroke();
}

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.1);
  const t = clock.elapsedTime;
  stepAutoTour(dt);
  controls.update();

  // Update live compass rose & azimuth readout
  const azDeg = Math.round(((Math.atan2(camera.position.x - controls.target.x, camera.position.z - controls.target.z) * 180) / Math.PI + 360) % 360);
  compassNeedle.setAttribute('transform', `rotate(${azDeg} 24 24)`);
  document.getElementById('meta-cam').textContent = `ORBIT · ${String(azDeg).padStart(3, '0')}°`;

  if (ignitionOn) {
    const pulse = 0.92 + 0.08 * Math.sin(t * 14.0);
    beamCoreMat.opacity = 0.72 * pulse;
    beamHaloMat.opacity = 0.34 * pulse;
    plasmaLight.intensity = 225.0 * pulse;
    const arr = snowGeo.attributes.position.array;
    for (let i = 0; i < snowCount; i++) {
      arr[i * 3 + 1] -= 0.045;
      arr[i * 3] += 0.015;
      if (arr[i * 3 + 1] < 0) arr[i * 3 + 1] = 34;
      if (arr[i * 3] > 32) arr[i * 3] = -32;
    }
    snowGeo.attributes.position.needsUpdate = true;
  }

  drawWaveform(t);
  renderer.render(scene, camera);
  updateCalloutsOverlay();
  updateSpatialOverlayPins();
}
animate();


function applyUiLanguage(lang) {
  currentLang = lang === 'en' ? 'en' : 'zh';
  applyUiLanguageDom(currentLang, wbCtx.state);
  syncLookDevUi();
  updateBridgePill();
  renderParamsAndBomPane();
  renderLoopsAndRevisionsPane();
  if (currentReviewData) applyReviewReport(currentReviewData, false);
}
document.getElementById('btn-lang').addEventListener('click', () => {
  applyUiLanguage(currentLang === 'zh' ? 'en' : 'zh');
  showToast(currentLang === 'en' ? 'Switched UI language to English' : '已切换为中文无衬线界面', 'ok', 2200);
});


// Workbench v4.1 programmatic API (WB-1 static + WB-3 live closed-loop + Look-Dev)
window.__SPECBUILDER_WB__ = {
  version: '4.1-wb3',
  selectPart: (pid) => { if (pid) selectNode(pid); },
  switchTab: switchWbTab,
  applyPartsContract,
  applyReviewReport,
  applySceneContract,
  loadCadSvgText,
  loadGlbUrl,
  connectLiveBridge,
  setAutoRebuild: (en) => { autoRebuildEnabled = Boolean(en); },
  setLookDev: (partial, applyLightPreset = false) => applyLookDevState(partial, applyLightPreset),
  bridgeSaveLookDev: async () => {
    if (!bridgeConnected) {
      showToast(currentLang === 'en' ? 'Look-Dev applied live in browser (run local bridge to persist to disk)' : '光影与微纹理已在浏览器实时生效（本地运行桥接可写入磁盘）', 'ok');
      return null;
    }
    return bridgePostJson('/api/lookdev', lookDevState, { toastOk: () => '光影与材质配置已保存至项目（.run_state/lookdev.json）' });
  },
  bridgeRebuild: async () => {
    if (pagesSandboxMode && !bridgeConnected) {
      if (bridgeState && bridgeState.parts) {
        rebuildBracketInBrowser(bridgeState.parts, true);
        await pagesSandboxSyncBlueprintForBracket(bridgeState.parts);
        showToast(currentLang === 'en' ? 'Pages Sandbox: 3D mesh & blueprint synced' : 'Pages 沙箱：已按当前参数同步 3D 模型与 2D 蓝图', 'ok');
      }
      return { ok: true };
    }
    showToast('正在触发 3D 实体重编...', 'warn', 8000);
    return bridgePostJson('/api/rebuild', { async: true, trigger: 'workbench_button' });
  },
  bridgeSimulate: async () => {
    if (pagesSandboxMode && !bridgeConnected) return pagesSandboxSimulate();
    showToast('正在触发真实 FEA 应力仿真...', 'warn', 10000);
    return bridgePostJson('/api/simulate', { async: true, trigger: 'workbench_button' });
  },
  bridgePatchParam: async (paramId) => {
    const sl = document.getElementById(`wb-pslider-${paramId}`);
    if (!sl) return null;
    if (pagesSandboxMode && !bridgeConnected) {
      return pagesSandboxApplyPatch([{ patch_id: `pg_${paramId}`, target_param: paramId, operation: 'set', new_value: Number(sl.value) }], `slider_${paramId}`);
    }
    const pName = paramDisplayLabel(paramId);
    const caps = (bridgeState && bridgeState.capabilities) || {};
    const doRebuild = Boolean(caps.can_rebuild && autoRebuildEnabled);
    if (doRebuild) showToast(`已修改「${pName}」=${sl.value}，正在重编 3D...`, 'warn', 8000);
    return bridgePostJson('/api/patch', {
      patches: [{ patch_id: `wb_${paramId}_${Date.now()}`, target_param: paramId, operation: 'set', new_value: Number(sl.value), rationale: 'Workbench WB-3 live slider edit' }],
      reason: `wb3_slider_${paramId}`,
      auto_rebuild: doRebuild,
      async_rebuild: doRebuild,
    }, {
      toastOk: (d) => doRebuild ? `已保存 ${d.revision_id}，正在重编 3D 模型...` : `已应用「${pName}」=${sl.value}（${d.revision_id}）`,
    });
  },
  bridgeApplyReviewPatch: async (patchIdx) => {
    const dPatches = (currentReviewData && Array.isArray(currentReviewData.design_patches)) ? currentReviewData.design_patches : [];
    const dp = dPatches[patchIdx];
    if (!dp) return null;
    if (pagesSandboxMode && !bridgeConnected) {
      return pagesSandboxApplyPatch([dp], `fea_patch_${dp.target_param}`);
    }
    const pName = paramDisplayLabel(dp.target_param);
    const caps = (bridgeState && bridgeState.capabilities) || {};
    const doRebuild = Boolean(caps.can_rebuild);
    showToast(`正在应用 FEA 补丁「${pName}」→ ${dp.new_value}...`, 'warn', 9000);
    return bridgePostJson('/api/patch', {
      patches: [dp],
      reason: `review_patch_${dp.patch_id || dp.target_param}`,
      auto_rebuild: doRebuild,
      async_rebuild: doRebuild,
    }, {
      toastOk: (d) => doRebuild ? `已应用补丁生成 ${d.revision_id}，正在重编 3D...` : `已应用补丁「${pName}」=${dp.new_value}（${d.revision_id}）`,
    });
  },
  bridgeLockParam: async (paramId, locked) => {
    if (pagesSandboxMode && !bridgeConnected && bridgeState && bridgeState.parts) {
      const p = (bridgeState.parts.parameters || []).find((x) => x.id === paramId);
      if (p) {
        p.locked = Boolean(locked);
        applyPartsContract(bridgeState.parts);
        showToast(currentLang === 'en' ? `${paramId} ${locked ? 'LOCKED' : 'UNLOCKED'}` : `参数「${paramDisplayLabel(paramId)}」${locked ? '已锁定' : '已解锁'}`, 'ok');
      }
      return { ok: true };
    }
    return bridgePostJson('/api/lock-param', { param_id: paramId, locked: Boolean(locked) }, {
      toastOk: () => `参数「${paramDisplayLabel(paramId)}」${locked ? '已锁定' : '已解锁'}`,
    });
  },
  bridgeRewind: async (revisionId) => {
    if (pagesSandboxMode && !bridgeConnected) return pagesSandboxRewind(revisionId);
    const caps = (bridgeState && bridgeState.capabilities) || {};
    const doRebuild = Boolean(caps.can_rebuild && autoRebuildEnabled);
    if (doRebuild) showToast(`正在回滚至 ${revisionId} 并重编 3D...`, 'warn', 8000);
    return bridgePostJson('/api/rewind', { revision_id: revisionId, auto_rebuild: doRebuild, async_rebuild: doRebuild }, {
      toastOk: () => doRebuild ? `已回滚至 ${revisionId}，正在重编 3D 模型...` : `已回滚至 ${revisionId}`,
    });
  },
  bridgeLoopAction: async (loopId, action, gateMode) => {
    if (pagesSandboxMode && !bridgeConnected && bridgeState && bridgeState.loops && bridgeState.loops[loopId]) {
      bridgeState.loops[loopId].approved = (action === 'approve');
      renderLoopsAndRevisionsPane();
      showToast(currentLang === 'en' ? `${loopId}: ${action.toUpperCase()}` : `${LOOP_ZH[loopId] || loopId}：${action === 'approve' ? '已批准通过' : '已重新打开'}`, 'ok');
      return { ok: true };
    }
    return bridgePostJson('/api/loop', { loop_id: loopId, action, gate_mode: gateMode }, {
      toastOk: () => `${LOOP_ZH[loopId] || loopId}：${action === 'approve' ? '已批准通过' : '已重新打开'}`,
    });
  },
  bridgeToggleReviewer: async (reviewerId, enabled) => {
    if (pagesSandboxMode && !bridgeConnected && bridgeState && bridgeState.enabled_reviewers) {
      bridgeState.enabled_reviewers[reviewerId] = Boolean(enabled);
      renderLoopsAndRevisionsPane();
      showToast(currentLang === 'en' ? `Reviewer ${reviewerId}: ${enabled ? 'ON' : 'OFF'}` : `评审插件「${DOMAIN_ZH[reviewerId] || reviewerId}」：${enabled ? '已开启' : '已关闭'}`, 'ok');
      return { ok: true };
    }
    return bridgePostJson('/api/reviewer', { reviewer_id: reviewerId, enabled: Boolean(enabled) }, {
      toastOk: () => `评审插件「${DOMAIN_ZH[reviewerId] || reviewerId}」：${enabled ? '已开启' : '已关闭'}`,
    });
  },
  setLanguage: applyUiLanguage,
  setJointValue: (jointId, val) => {
    contractJointValues.set(jointId, Number(val));
    const inp = document.querySelector(`#contract-joints-container input[data-joint-id="${jointId}"]`);
    if (inp) inp.value = String(val);
    applyKinematics();
  },
  getState: () => ({
    version: '4.1-wb3',
    bridgeConnected,
    currentRevision: bridgeState ? bridgeState.current_revision : null,
    capabilities: bridgeState ? bridgeState.capabilities : null,
    lookdev: { ...lookDevState },
    preset: currentPreset,
    selectedName,
    jointCount: currentPartsSpec && currentPartsSpec.articulations ? currentPartsSpec.articulations.length : 0,
    pinCount: currentReviewData && currentReviewData.spatial_overlays ? currentReviewData.spatial_overlays.length : 0,
  }),
};

// =========================================================================
// 13. BOOTSTRAP FROM URL QUERY PARAMS (?preset=...&asset=...&model=...&parts=...&explode=...&ignition=1&tour=1)
// =========================================================================
const params = new URLSearchParams(window.location.search);
const initPreset = params.get('preset') || 'sand';
applyPreset(initPreset, true);

const explodeParam = params.get('explode');
if (explodeParam !== null && !Number.isNaN(Number(explodeParam))) {
  const ep = Math.max(0, Math.min(100, Number(explodeParam)));
  explodeSlider.value = String(ep);
  explodeVal.textContent = `${ep}%`;
}
if (params.get('ignition') === '1') {
  document.getElementById('btn-ignition').click();
}

const defaultPhysics = IS_PAGES_HOST
  ? `data/physics_summary.json?v=${Date.now()}`
  : (window.location.pathname.includes('05_web_glb') ? `physics_summary.json?v=${Date.now()}` : '');
const physicsParam = params.get('physics') || defaultPhysics;

const assetParam = params.get('asset') || (IS_PAGES_HOST && !params.get('model') ? 'sulawesi03' : '');
const resolvedInit = assetParam ? resolveAssetUrls(assetParam) : null;
const modelParam = params.get('model') || (resolvedInit ? resolvedInit.glb : '');
const partsParam = params.get('parts') || (resolvedInit ? resolvedInit.parts : '');
const blueprintParam = params.get('blueprint') || (resolvedInit ? resolvedInit.svg : '');
const reviewParam = params.get('review') || (resolvedInit ? resolvedInit.review : '');

if (params.get('lang') === 'en') {
  applyUiLanguage('en');
}
if (assetParam && document.getElementById('asset-switcher').querySelector(`option[value="${assetParam}"]`)) {
  document.getElementById('asset-switcher').value = assetParam;
  activeAssetKey = assetParam;
}
if (physicsParam) {
  fetch(physicsParam).then((r) => (r.ok ? r.json() : null)).then((d) => {
    if (d) {
      physicsBundle = d;
      const k = assetParam || (currentAssetKind === 'planetary_engine' ? 'sulawesi03' : currentAssetKind);
      updatePhysicsStrip(k);
    }
  }).catch(() => {});
}
if (partsParam) {
  fetch(partsParam).then((r) => (r.ok ? r.json() : null)).then((d) => {
    if (d) {
      applyPartsContract(d);
      if (!bridgeConnected && !IS_EXPLICIT_BRIDGE) initPagesSandboxForContract(d, assetParam);
    }
  }).catch(() => {});
}
if (blueprintParam) {
  fetch(blueprintParam).then((r) => (r.ok ? r.text() : null)).then((t) => {
    if (t && t.includes('<svg')) {
      if (params.get('blueprint')) loadCadSvgText(t, blueprintParam.split('/').pop());
      else document.getElementById('cad-svg-host').innerHTML = t;
    }
  }).catch(() => {});
}
if (reviewParam) {
  fetch(reviewParam).then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) applyReviewReport(d, assetParam === 'bracket_fea'); }).catch(() => {});
}
const sceneParam = params.get('scene');
if (sceneParam) {
  fetch(sceneParam).then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) applySceneContract(d); }).catch(() => {});
}
if (modelParam) {
  loadGlbUrl(modelParam, modelParam.split('/').pop());
}
if (IS_EXPLICIT_BRIDGE || IS_LOCAL_HOST) {
  connectLiveBridge().then((connected) => {
    if (!connected && currentPartsSpec && !pagesSandboxMode) {
      initPagesSandboxForContract(currentPartsSpec, assetParam);
    }
  });
}
if (params.get('tab')) {
  switchWbTab(params.get('tab'));
}
if (params.get('tour') === '1') {
  setTimeout(startTour, 1200);
}


// Auto-discover Skill 3 / GitHub Pages showcase_manifest.json when served alongside workbench
const manifestUrl = params.get('manifest') || (IS_PAGES_HOST || window.location.pathname.includes('05_web_glb') ? 'showcase_manifest.json' : '');
if (manifestUrl) {
  fetch(manifestUrl).then((r) => (r.ok ? r.json() : null)).then((man) => {
    if (!man || !Array.isArray(man.assets)) return;
    ASSET_CATALOG = mergeManifestIntoCatalog(ASSET_CATALOG, man);
    syncAssetSwitcherOptions(document.getElementById('asset-switcher'), ASSET_CATALOG);
    if (man.physics_summary && !physicsBundle) {
      fetch(man.physics_summary).then((pr) => (pr.ok ? pr.json() : null)).then((pd) => {
        if (pd) {
          physicsBundle = pd;
          updatePhysicsStrip(activeAssetKey || assetParam || 'sulawesi03');
        }
      }).catch(() => {});
    }
    if (!modelParam && !IS_EXPLICIT_BRIDGE && !currentRoot && man.assets.length > 0) {
      const firstId = man.assets[0].asset_id;
      const sel = document.getElementById('asset-switcher');
      if (sel && sel.querySelector(`option[value="${firstId}"]`)) sel.value = firstId;
      loadCatalogAsset(firstId);
    }
  }).catch(() => {});
}

