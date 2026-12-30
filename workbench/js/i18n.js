/**
 * Bilingual (ZH default / EN toggle) engineering identifier & UI translation helpers.
 */

export const IDENTIFIER_ZH = {
  beam_length_mm: '悬臂梁长度',
  beam_width_mm: '悬臂梁宽度',
  beam_thickness_mm: '悬臂梁厚度',
  flange_thickness_mm: '安装法兰厚度',
  flange_height_mm: '安装法兰高度',
  root_section_modulus_mm3: '根部抗弯截面模量',
  cantilever_bracket_body: '悬臂支架主体',
  wall_mount_flange: '壁挂安装法兰',
  cantilever_beam_body: '悬臂承重梁',
  al_6061_t6: '6061-T6 铝合金',
};

export const TOKEN_ZH = {
  beam: '梁', flange: '法兰', wall: '壁挂', mount: '安装', body: '主体', bracket: '支架',
  cantilever: '悬臂', length: '长度', width: '宽度', height: '高度', thickness: '厚度',
  radius: '半径', diameter: '直径', angle: '角度', clearance: '间隙', gap: '缝隙',
  root: '根部', section: '截面', modulus: '模量', pitch: '节距', count: '数量',
  offset: '偏移', depth: '深度', span: '跨度', fillet: '圆角', chamfer: '倒角',
  hole: '孔径', bolt: '螺栓', shaft: '轴', nozzle: '喷口', casing: '机匣', blade: '叶片',
  core: '核心', crown: '顶部', leg: '支腿', arm: '臂', base: '底座', frame: '框架',
  crater: '坑坝', slope: '倾角', standoff: '净空', crane: '吊臂', slew: '回转', limit: '限位',
};

export const DOMAIN_ZH = {
  concept_art: '概念美术', cross_view: '多视一致', blueprint_cad: '蓝图规范', geometry: '几何水密',
  contour: '轮廓比对', physics: '刚体物理', material: '材质 PBR', lighting: '布光构图',
  stress_fea: '有限元应力 FEA', render_pipeline: '渲染管线',
};

export const LOOP_ZH = {
  L0_VISUAL_LOCK: 'L0 视觉锁稿', L1_BLUEPRINT: 'L1 工程蓝图', L2_MODEL_DRAWING: 'L2 模型与图纸',
  L3_SIM_REVISE: 'L3 仿真反改', L4_LOOKDEV_RENDER: 'L4 光影质感渲染',
};

export const VERDICT_ZH = {
  PASS: '通过 PASS',
  HARD_VETO: '一票否决 VETO',
  REVISE: '需修订 REVISE',
};

export function formatIdentifierZh(id, explicitLabel) {
  if (explicitLabel && typeof explicitLabel === 'string' && explicitLabel.trim()) return explicitLabel.trim();
  const key = String(id || '');
  if (IDENTIFIER_ZH[key]) return IDENTIFIER_ZH[key];
  const parts = key.replace(/_(mm3|mm2|mm|cm|m|deg|rad|kg|n)$/i, '').split(/[_-]+/).filter(Boolean);
  const translated = parts.map((t) => TOKEN_ZH[t.toLowerCase()]);
  if (translated.some(Boolean)) {
    return parts.map((t, i) => translated[i] || t).join('');
  }
  return key;
}

export function applyUiLanguageDom(lang, state) {
  const isEn = lang === 'en';
  const btn = document.getElementById('btn-lang');
  if (btn) btn.textContent = isEn ? '中文' : 'EN';

  const presetMap = isEn
    ? { sand: 'Sand', monograph: 'Mono', lab: 'Lab', kinematics: 'Kin', night: 'Night' }
    : { sand: '暖沙', monograph: '图鉴', lab: '蓝图', kinematics: '运动', night: '极夜' };
  document.querySelectorAll('#preset-strip button').forEach((b) => {
    if (presetMap[b.dataset.preset]) b.textContent = presetMap[b.dataset.preset];
  });

  const camMap = isEn
    ? { hero: 'Hero', elevation: 'Elev', side: 'Side', crown: 'Crown', shoulder: 'Shoulder', top: 'Plan' }
    : { hero: '主视', elevation: '正视', side: '侧视', crown: '顶视', shoulder: '肩部', top: '平面' };
  document.querySelectorAll('.cam-strip button[data-cam]').forEach((b) => {
    if (camMap[b.dataset.cam]) b.textContent = camMap[b.dataset.cam];
  });

  const tabMap = isEn
    ? { plan: 'Plan', cad: 'SVG', params: 'Params', look: 'Look', review: 'Review', loops: 'Loops' }
    : { plan: '平面', cad: '蓝图', params: '参数', look: '光影', review: '评审', loops: '闭环' };
  document.querySelectorAll('#wb-tab-bar button').forEach((b) => {
    if (tabMap[b.dataset.tab]) b.textContent = tabMap[b.dataset.tab];
  });

  const shadeMap = isEn
    ? { solid: 'Solid', glass: 'Glass', ghost: 'Ghost', wire: 'Wire' }
    : { solid: '实体', glass: '透视', ghost: '线框壳', wire: '纯线框' };
  document.querySelectorAll('#shading-strip button').forEach((b) => {
    if (shadeMap[b.dataset.shade]) b.textContent = shadeMap[b.dataset.shade];
  });

  const setTxt = (id, zh, en) => {
    const el = document.getElementById(id);
    if (el) el.textContent = isEn ? en : zh;
  };
  setTxt('btn-tour', '自动漫游', 'Auto Tour');
  setTxt('btn-callouts', '引线标注', 'Callouts');
  setTxt('btn-pins', '热点 Pin', 'Pins');
  setTxt('btn-orbit', '自动旋转', 'Orbit');
  setTxt('btn-reset', '重置', 'Reset');
  setTxt('btn-svg-expand', '放大查看 2D 工程图', 'Expand 2D Drawing');
  setTxt('btn-ld-save', '保存', 'Save');
  setTxt('btn-ld-reset', '重置', 'Reset');
  setTxt('btn-isolate', '孤立', 'Isolate');
  setTxt('btn-show-all', '全部', 'All');

  const searchEl = document.getElementById('tree-search');
  if (searchEl) searchEl.placeholder = isEn ? 'Filter section or part_id...' : '搜索分组或部件 part_id...';
  const shBtn = document.getElementById('btn-shadows');
  if (shBtn) shBtn.textContent = isEn ? (state.shadowsOn ? 'Shadow: ON' : 'Shadow: OFF') : (state.shadowsOn ? '阴影：开' : '阴影：关');
  const igBtn = document.getElementById('btn-ignition');
  if (igBtn) igBtn.textContent = isEn ? (state.ignitionOn ? 'Ignition: ON' : 'Ignition: OFF') : (state.ignitionOn ? '点火：开' : '点火：关');
}
