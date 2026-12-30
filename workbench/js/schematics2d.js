/**
 * 2D vector schematics (Plan, Site Map, Elevation Profile) & CAD SVG Lightbox.
 * Synchronizes bidirectionally with 3D semantic part selection.
 */

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

export function render2DSchematic(ctx) {
  const svg = document.getElementById('schematic-svg');
  if (!svg) return;
  svg.innerHTML = '';

  const { currentAssetKind, currentPartsSpec, selectedName } = ctx.state;
  const strokeMain = 'var(--ink)';
  const strokeSoft = 'var(--border-strong)';
  const accent = 'var(--accent)';

  if (currentAssetKind === 'planetary_engine') {
    document.getElementById('schematic-title').textContent = 'SULAWESI 03 · 7-FOLD PLAN';
    svg.appendChild(svgEl('circle', {
      cx: 0, cy: 0, r: 102, fill: 'none', stroke: strokeSoft, 'stroke-width': 4,
      class: 'sch-part', 'data-part': 'crater_perimeter_ring',
    }));
    svg.appendChild(svgEl('circle', { cx: 0, cy: 0, r: 94, fill: 'none', stroke: strokeSoft, 'stroke-width': 0.8, 'stroke-dasharray': '3 3' }));

    for (let k = 0; k < 7; k++) {
      const a = (k * 2 * Math.PI) / 7;
      const phi = a + Math.PI / 7;
      const deg = (a * 180) / Math.PI;
      svg.appendChild(svgEl('polygon', {
        points: '34,-11 91,-8.5 91,8.5 34,11',
        transform: `rotate(${deg.toFixed(2)})`,
        fill: 'var(--surface-subtle)', stroke: strokeMain, 'stroke-width': 1,
        class: 'sch-part', 'data-part': 'seven_arch_buttress_legs',
      }));
      svg.appendChild(svgEl('line', {
        x1: 42, y1: 0, x2: 86, y2: 0,
        transform: `rotate(${deg.toFixed(2)})`,
        stroke: accent, 'stroke-width': 2.0,
        'pointer-events': 'none',
      }));
      const phiDeg = (phi * 180) / Math.PI;
      svg.appendChild(svgEl('rect', {
        x: 42, y: -6, width: 16, height: 12,
        transform: `rotate(${phiDeg.toFixed(2)})`,
        fill: 'var(--surface)', stroke: strokeSoft, 'stroke-width': 1,
        class: 'sch-part', 'data-part': 'inter_leg_truss_webs',
      }));
      svg.appendChild(svgEl('line', {
        x1: 8, y1: 0, x2: 32, y2: 0,
        transform: `rotate(${deg.toFixed(2)})`,
        stroke: strokeMain, 'stroke-width': 1.5,
        'pointer-events': 'none',
      }));
      const ranks = [
        { r: 13.5, offs: [-6, 6], nr: 1.5 },
        { r: 19.5, offs: [-11, -4, 4, 11], nr: 1.7 },
        { r: 26.5, offs: [-15, -9, -3, 3, 9, 15], nr: 1.4 },
      ];
      for (const rk of ranks) {
        for (const dOff of rk.offs) {
          const na = phi + (dOff * Math.PI) / 180;
          svg.appendChild(svgEl('circle', {
            cx: (rk.r * Math.cos(na)).toFixed(1),
            cy: (rk.r * Math.sin(na)).toFixed(1),
            r: rk.nr,
            fill: accent,
            class: 'sch-part', 'data-part': 'aerospike_sector_clusters',
          }));
        }
      }
    }

    svg.appendChild(svgEl('circle', {
      cx: 0, cy: 0, r: 33, fill: 'none', stroke: strokeMain, 'stroke-width': 2.2,
      class: 'sch-part', 'data-part': 'thruster_outer_crown_wall',
    }));
    svg.appendChild(svgEl('circle', {
      cx: 0, cy: 0, r: 7.5, fill: 'var(--accent-soft)', stroke: accent, 'stroke-width': 1.5,
      class: 'sch-part', 'data-part': 'central_ignition_core',
    }));
  } else if (currentPartsSpec && Array.isArray(currentPartsSpec.sections)) {
    document.getElementById('schematic-title').textContent = '契约顶视平面图 · 2D';
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    const rects = [];
    for (const sec of currentPartsSpec.sections) {
      for (const p of (sec.parts || [])) {
        const b = p.bounds;
        if (!b || !b.min || !b.max) continue;
        minX = Math.min(minX, b.min[0]); maxX = Math.max(maxX, b.max[0]);
        minY = Math.min(minY, b.min[1]); maxY = Math.max(maxY, b.max[1]);
        rects.push({ id: p.id, min: b.min, max: b.max });
      }
    }
    const span = Math.max(maxX - minX, maxY - minY, 0.01);
    const cx0 = 0.5 * (minX + maxX);
    const cy0 = 0.5 * (minY + maxY);
    const s = 185 / span;
    for (const r of rects) {
      svg.appendChild(svgEl('rect', {
        x: ((r.min[0] - cx0) * s).toFixed(1),
        y: (-(r.max[1] - cy0) * s).toFixed(1),
        width: Math.max(2, (r.max[0] - r.min[0]) * s).toFixed(1),
        height: Math.max(2, (r.max[1] - r.min[1]) * s).toFixed(1),
        fill: 'var(--surface-subtle)', stroke: strokeMain, 'stroke-width': 1,
        class: 'sch-part', 'data-part': r.id,
      }));
    }
  } else {
    document.getElementById('schematic-title').textContent = 'RADIAL ASSEMBLY SCHEMATIC';
    for (const r of [24, 52, 82, 102]) {
      svg.appendChild(svgEl('circle', { cx: 0, cy: 0, r, fill: 'none', stroke: strokeSoft, 'stroke-width': 1 }));
    }
  }

  svg.querySelectorAll('.sch-part').forEach((node) => {
    const pid = node.getAttribute('data-part');
    if (pid === selectedName) node.classList.add('selected');
    node.addEventListener('click', () => {
      if (pid) ctx.actions.selectNode(pid);
    });
  });
}

export function renderSiteMap(ctx) {
  const svg = document.getElementById('site-map-svg');
  if (!svg) return;
  svg.innerHTML = '';
  const { currentAssetKind, currentPartsSpec } = ctx.state;

  if (currentAssetKind !== 'planetary_engine' && currentPartsSpec && Array.isArray(currentPartsSpec.sections)) {
    document.getElementById('inspector-head-label').textContent = '装配包络与部件检视';
    svg.appendChild(svgEl('rect', { x: 1, y: 1, width: 238, height: 110, fill: 'none', stroke: 'var(--border)', 'stroke-width': 1 }));
    svg.appendChild(svgEl('line', { x1: 8, y1: 56, x2: 232, y2: 56, stroke: 'var(--border)', 'stroke-width': 0.7, 'stroke-dasharray': '3 3' }));
    svg.appendChild(svgEl('line', { x1: 120, y1: 14, x2: 120, y2: 102, stroke: 'var(--border)', 'stroke-width': 0.7, 'stroke-dasharray': '3 3' }));
    const rects = [];
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const sec of currentPartsSpec.sections) {
      for (const p of (sec.parts || [])) {
        const b = p.bounds;
        if (!b || !b.min || !b.max) continue;
        minX = Math.min(minX, b.min[0]); maxX = Math.max(maxX, b.max[0]);
        minY = Math.min(minY, b.min[1]); maxY = Math.max(maxY, b.max[1]);
        rects.push({ id: p.id, min: b.min, max: b.max });
      }
    }
    const spanX = Math.max(maxX - minX, 0.001);
    const spanY = Math.max(maxY - minY, 0.001);
    const scale = Math.min(184 / spanX, 68 / spanY);
    const cx = 0.5 * (minX + maxX);
    const cy = 0.5 * (minY + maxY);
    for (const r of rects) {
      const rx = 120 + (r.min[0] - cx) * scale;
      const ry = 60 - (r.max[1] - cy) * scale;
      const rw = Math.max(4, (r.max[0] - r.min[0]) * scale);
      const rh = Math.max(4, (r.max[1] - r.min[1]) * scale);
      const node = svgEl('rect', {
        x: rx.toFixed(1), y: ry.toFixed(1), width: rw.toFixed(1), height: rh.toFixed(1),
        fill: 'var(--accent-soft)', stroke: 'var(--ink)', 'stroke-width': 1.2,
        class: 'sch-part', 'data-part': r.id,
      });
      node.addEventListener('click', () => ctx.actions.selectNode(r.id));
      svg.appendChild(node);
    }
    const unitLabel = currentPartsSpec.units === 'millimeters' ? 'mm' : 'm';
    const lbl = svgEl('text', { x: 8, y: 14, 'font-family': 'monospace', 'font-size': 7.5, fill: 'var(--ink-muted)' });
    lbl.textContent = `${(currentPartsSpec.project_id || 'CONTRACT').toUpperCase()} · ${spanX.toFixed(1)}×${spanY.toFixed(1)} ${unitLabel} XY`;
    svg.appendChild(lbl);
    return;
  }

  document.getElementById('inspector-head-label').textContent = '基地示意与部件检视';
  svg.appendChild(svgEl('rect', { x: 1, y: 1, width: 238, height: 110, fill: 'none', stroke: 'var(--border)', 'stroke-width': 1 }));
  for (let i = 0; i < 4; i++) {
    svg.appendChild(svgEl('ellipse', {
      cx: 120, cy: 56, rx: 32 + i * 24, ry: 18 + i * 11,
      fill: 'none', stroke: 'var(--border)', 'stroke-width': 0.8, 'stroke-dasharray': i % 2 ? '3 2' : 'none',
    }));
  }
  svg.appendChild(svgEl('line', { x1: 8, y1: 56, x2: 232, y2: 56, stroke: 'var(--accent)', 'stroke-width': 1, 'stroke-dasharray': '4 3' }));
  svg.appendChild(svgEl('circle', { cx: 120, cy: 56, r: 16, fill: 'var(--accent-soft)', stroke: 'var(--ink)', 'stroke-width': 1.4 }));
  svg.appendChild(svgEl('circle', { cx: 120, cy: 56, r: 5, fill: 'var(--accent)' }));
  for (const hx of [28, 52, 76, 164, 188, 212]) {
    svg.appendChild(svgEl('rect', { x: hx - 5, y: 52, width: 10, height: 8, fill: 'var(--ink)', opacity: 0.78 }));
  }
  for (const [px, py] of [[68, 22], [172, 22], [68, 90], [172, 90], [34, 34], [206, 78]]) {
    svg.appendChild(svgEl('circle', { cx: px, cy: py, r: 2.6, fill: 'var(--accent)' }));
  }
  const lbl = svgEl('text', { x: 8, y: 14, 'font-family': 'monospace', 'font-size': 7.5, fill: 'var(--ink-muted)' });
  lbl.textContent = 'SECTOR 03 · 16-INSTANCE PERMAFROST BASE';
  svg.appendChild(lbl);
}

export function renderElevationProfile(ctx) {
  const svg = document.getElementById('profile-svg');
  if (!svg) return;
  svg.innerHTML = '';
  const { currentAssetKind, currentPartsSpec } = ctx.state;

  svg.appendChild(svgEl('line', { x1: 8, y1: 48, x2: 352, y2: 48, stroke: 'var(--border-strong)', 'stroke-width': 1 }));
  if (currentAssetKind !== 'planetary_engine' && currentPartsSpec && Array.isArray(currentPartsSpec.sections)) {
    const rects = [];
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const sec of currentPartsSpec.sections) {
      for (const p of (sec.parts || [])) {
        const b = p.bounds;
        if (!b || !b.min || !b.max) continue;
        minX = Math.min(minX, b.min[0]); maxX = Math.max(maxX, b.max[0]);
        minZ = Math.min(minZ, b.min[2]); maxZ = Math.max(maxZ, b.max[2]);
        rects.push({ id: p.id, min: b.min, max: b.max });
      }
    }
    const spanX = Math.max(maxX - minX, 0.001);
    const spanZ = Math.max(maxZ - minZ, 0.001);
    const sc = Math.min(240 / spanX, 36 / spanZ);
    const x0 = 180 - spanX * sc * 0.5;
    for (const r of rects) {
      const rx = x0 + (r.min[0] - minX) * sc;
      const rz = 48 - (r.max[2] - minZ) * sc;
      const rw = Math.max(3, (r.max[0] - r.min[0]) * sc);
      const rh = Math.max(3, (r.max[2] - r.min[2]) * sc);
      svg.appendChild(svgEl('rect', {
        x: rx.toFixed(1), y: rz.toFixed(1), width: rw.toFixed(1), height: rh.toFixed(1),
        fill: 'var(--surface-subtle)', stroke: 'var(--ink)', 'stroke-width': 1.1,
      }));
    }
    const u = currentPartsSpec.units === 'millimeters' ? 'mm' : 'm';
    const leftTxt = svgEl('text', { x: 10, y: 14, 'font-family': 'monospace', 'font-size': 7.5, fill: 'var(--ink-muted)' });
    leftTxt.textContent = `XZ ELEVATION · L=${spanX.toFixed(1)} ${u} · H=${spanZ.toFixed(1)} ${u}`;
    svg.appendChild(leftTxt);
    const ratio = svgEl('text', { x: 350, y: 14, 'text-anchor': 'end', 'font-family': 'monospace', 'font-size': 8, 'font-weight': '700', fill: 'var(--accent)' });
    ratio.textContent = `L:H = ${(spanX / spanZ).toFixed(2)} : 1`;
    svg.appendChild(ratio);
    return;
  }

  const poly = '32,48 44,41 96,41 118,26 128,15 136,15 138,7 222,7 224,15 232,15 242,26 264,41 316,41 328,48';
  svg.appendChild(svgEl('polygon', { points: poly, fill: 'var(--surface-subtle)', stroke: 'var(--ink)', 'stroke-width': 1.1 }));
  const bands = [
    { y: 11, label: '30 CROWN 9.4m', sec: '30_plasma_thruster' },
    { y: 21, label: '20 CORE 7.6m', sec: '20_reactor_core' },
    { y: 36, label: '10 SKIRT 30m', sec: '10_foundation_skirt' },
  ];
  for (const b of bands) {
    svg.appendChild(svgEl('line', { x1: 12, y1: b.y, x2: 126, y2: b.y, stroke: 'var(--border)', 'stroke-width': 0.8, 'stroke-dasharray': '2 2' }));
    const t = svgEl('text', { x: 12, y: b.y - 2, 'font-family': 'monospace', 'font-size': 7.5, fill: 'var(--ink-muted)', cursor: 'pointer' });
    t.textContent = b.label;
    t.addEventListener('click', () => ctx.actions.selectNode(b.sec));
    svg.appendChild(t);
  }
  const ratio = svgEl('text', { x: 348, y: 14, 'text-anchor': 'end', 'font-family': 'monospace', 'font-size': 8, 'font-weight': '700', fill: 'var(--accent)' });
  ratio.textContent = 'D:H = 3.19 : 1';
  svg.appendChild(ratio);
}

export function loadCadSvgText(ctx, svgText, label = 'blueprint.svg') {
  const hostEl = document.getElementById('cad-svg-host');
  if (!hostEl || !svgText || !svgText.includes('<svg')) return;
  hostEl.innerHTML = svgText;
  document.getElementById('schematic-tag').textContent = label.slice(0, 14).toUpperCase();
  ctx.actions.switchWbTab('cad');
  ctx.actions.logCmd(`cad_svg("${label}")`);
}

export function openSvgLightbox(ctx) {
  const src = document.getElementById('cad-svg-host');
  if (!src || !src.innerHTML.includes('<svg')) {
    ctx.actions.showToast('尚未载入 2D 工程蓝图（SVG）', 'warn');
    return;
  }
  document.getElementById('svg-lightbox-title').textContent =
    `2D 工程图纸检视 (SVG) · ${ctx.state.bridgeState ? ctx.state.bridgeState.current_revision : 'BLUEPRINT'}`;
  document.getElementById('svg-lightbox-body').innerHTML = src.innerHTML;
  document.getElementById('svg-lightbox').classList.add('show');
}
