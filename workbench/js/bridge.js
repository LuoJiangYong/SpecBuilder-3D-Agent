/**
 * Local `127.0.0.1` WB-3 Workbench Bridge client (HTTP JSON + SSE real-time stream)
 * and 5-Loop / revision history UI renderer.
 */

import { DOMAIN_ZH, LOOP_ZH, VERDICT_ZH } from './i18n.js';

export function renderLoopsAndRevisionsPane(ctx) {
  const el = document.getElementById('wb-loops-list');
  if (!el) return;
  const isEn = ctx.state.currentLang === 'en';
  const bs = ctx.state.bridgeState;
  if ((!ctx.state.bridgeConnected && !ctx.state.pagesSandboxMode) || !bs) {
    el.innerHTML = isEn
      ? '<span style="color:var(--ink-muted);">Connect local workbench_bridge.py (?bridge=1) or select a contract asset for 5-Loop gate control &amp; rewind.</span>'
      : '<span style="color:var(--ink-muted);">连接本地 workbench_bridge.py (?bridge=1) 或切换契约资产，即可体验 5-Loop 门禁与 rev_N 版本回滚。</span>';
    return;
  }
  const rows = [];
  const revs = bs.revisions || [];
  rows.push(`<div style="font-weight:700;color:#16a34a;">${isEn ? 'REVISION HISTORY & TIME-TRAVEL REWIND' : '版本历史与时光机回滚 (Rewind)'}</div>`);
  const revOpts = revs.map((r) => `<option value="${r.revision_id}" ${r.revision_id === bs.current_revision ? 'selected' : ''}>${r.revision_id} (${r.reason || (isEn ? 'snap' : '快照')})</option>`).join('');
  rows.push(
    `<div class="wb-param-row"><select id="wb-rev-select" class="topbar-select" style="flex:1;">${revOpts}</select>` +
    `<button class="wb-mini-btn accent-btn" onclick="window.__SPECBUILDER_WB__.bridgeRewind(document.getElementById('wb-rev-select').value)">${isEn ? 'Rewind' : '回滚版本'}</button></div>`
  );
  rows.push(`<div style="font-weight:700;color:var(--accent);margin-top:4px;">${isEn ? 'CONTROLLABLE 5-LOOP GATES' : '5 个用户可控 Loop 门禁'}</div>`);
  const modeZh = { manual_gate: '人工门禁', auto_until_pass: '自动循环', skip: '跳过' };
  for (const [lid, lcfg] of Object.entries(bs.loops || {})) {
    const badge = lcfg.approved
      ? `<span class="wb-badge pass">${isEn ? 'APPROVED' : '已批准'}</span>`
      : `<span class="wb-badge scale">${isEn ? lcfg.gate_mode : (modeZh[lcfg.gate_mode] || lcfg.gate_mode)}</span>`;
    rows.push(
      `<div class="wb-param-row"><span><b>${isEn ? lid : (LOOP_ZH[lid] || lid)}</b><br>${badge}</span>` +
      '<span style="display:flex;gap:3px;">' +
      `<button class="wb-mini-btn" onclick="window.__SPECBUILDER_WB__.bridgeLoopAction('${lid}', '${lcfg.approved ? 'reopen' : 'approve'}')">${lcfg.approved ? (isEn ? 'Reopen' : '重开') : (isEn ? 'Approve' : '批准')}</button>` +
      '</span></div>'
    );
  }
  rows.push(`<div style="font-weight:700;color:var(--accent);margin-top:4px;">${isEn ? '10 DECOUPLED REVIEWER PLUGINS' : '10 个独立多智能体评审插件'}</div>`);
  for (const [rid, en] of Object.entries(bs.enabled_reviewers || {})) {
    rows.push(
      `<div class="wb-param-row"><span><b>${isEn ? rid : (DOMAIN_ZH[rid] || rid)}</b> ${isEn ? '' : `<span style="color:var(--ink-faint);font-size:8.5px;">${rid}</span>`}</span>` +
      `<button class="wb-mini-btn ${en ? 'active' : ''}" onclick="window.__SPECBUILDER_WB__.bridgeToggleReviewer('${rid}', ${!en})">${en ? (isEn ? 'ON' : '开启') : (isEn ? 'OFF' : '关闭')}</button></div>`
    );
  }
  el.innerHTML = rows.join('');
}

export function updateBridgePill(ctx) {
  const pill = document.getElementById('wb-live-pill');
  const bs = ctx.state.bridgeState;
  if (!pill || (!ctx.state.bridgeConnected && !ctx.state.pagesSandboxMode) || !bs) return;
  const isEn = ctx.state.currentLang === 'en';
  const busy = bs.job_status && bs.job_status.busy;
  const activeKind = busy && bs.job_status.active_job ? bs.job_status.active_job.kind : '';
  pill.classList.add('connected');
  pill.classList.toggle('busy', Boolean(busy));
  pill.classList.toggle('sandbox', Boolean(ctx.state.pagesSandboxMode && !ctx.state.bridgeConnected));
  if (busy) {
    pill.textContent = activeKind === 'simulate'
      ? (isEn ? `RUNNING FEA · ${bs.current_revision}` : `正在跑 FEA · ${bs.current_revision}`)
      : (isEn ? `REBUILDING 3D · ${bs.current_revision}` : `正在重编 3D · ${bs.current_revision}`);
  } else if (ctx.state.pagesSandboxMode && !ctx.state.bridgeConnected) {
    pill.textContent = isEn
      ? `WB-3 PAGES DEMO · ${bs.current_revision || 'rev_0000'}`
      : `WB-3 PAGES 沙箱 · ${bs.current_revision || 'rev_0000'}`;
  } else {
    pill.textContent = isEn
      ? `WB-3 LIVE · ${bs.current_revision || 'rev_0000'}`
      : `WB-3 实时联动 · ${bs.current_revision || 'rev_0000'}`;
  }
}

export async function reloadBridgeModel(ctx, st, preserveCamera = true) {
  const models = (st && st.artifacts && st.artifacts.models) || [];
  if (models.length === 0) return;
  const chosen = ctx.state.activeGlbRel && models.includes(ctx.state.activeGlbRel) ? ctx.state.activeGlbRel : models[0];
  ctx.state.activeGlbRel = chosen;
  ctx.actions.loadGlbUrl(`/project/${chosen}?t=${Date.now()}`, chosen.split('/').pop(), { preserveCamera });
}

export async function reloadBridgeReview(ctx, st, autoSwitch = false) {
  const reviews = (st && st.artifacts && st.artifacts.reviews) || [];
  if (reviews.length === 0) return;
  const revRel = reviews[0];
  try {
    const rr = await fetch(`/project/${revRel}?t=${Date.now()}`);
    if (rr.ok) {
      const rv = await rr.json();
      if (rv && rv.criteria_scores) ctx.actions.applyReviewReport(rv, autoSwitch);
    }
  } catch (_) {}
}

export async function hydrateFromBridgeState(ctx, st, opts = {}) {
  if (!st || !st.ok) return;
  const reloadSvg = opts.reloadSvg !== false;
  const reloadModel = Boolean(opts.reloadModel);
  const reloadReview = Boolean(opts.reloadReview);
  const preserveCamera = opts.preserveCamera !== false;
  ctx.state.bridgeConnected = true;
  ctx.state.bridgeState = st;
  updateBridgePill(ctx);
  if (st.lookdev && opts.hydrateLookdev) {
    ctx.actions.applyLookDevState(st.lookdev, false);
  }
  if (st.parts) ctx.actions.applyPartsContract(st.parts);
  renderLoopsAndRevisionsPane(ctx);
  if (reloadSvg && st.artifacts && st.artifacts.drawings && st.artifacts.drawings.length > 0) {
    const svgRel = st.artifacts.drawings.find((d) => d.endsWith('blueprint.svg')) || st.artifacts.drawings[0];
    fetch(`/project/${svgRel}?t=${Date.now()}`).then((r) => (r.ok ? r.text() : null)).then((txt) => {
      if (txt && txt.includes('<svg')) {
        document.getElementById('cad-svg-host').innerHTML = txt;
      }
    }).catch(() => {});
  }
  if (reloadModel) await reloadBridgeModel(ctx, st, preserveCamera);
  if (reloadReview || (!ctx.state.currentReviewData && st.artifacts && st.artifacts.reviews && st.artifacts.reviews.length > 0)) {
    await reloadBridgeReview(ctx, st, Boolean(opts.switchReviewTab));
  }
}

export async function bridgePostJson(ctx, endpoint, payload, opts = {}) {
  try {
    const resp = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      const firstErr = (data && data.errors && data.errors[0]) || {};
      const msg = firstErr.message || firstErr.code || `HTTP ${resp.status}`;
      ctx.actions.showToast(`操作被拦截：${msg}`, resp.status === 409 ? 'warn' : 'err', 4500);
      ctx.actions.logCmd(`bridge_err("${endpoint}", ${firstErr.code || resp.status})`);
      return data;
    }
    if (data && data.state) {
      const rebuiltNow = Boolean(data.rebuild && data.rebuild.ok && !data.rebuild.queued);
      await hydrateFromBridgeState(ctx, data.state, {
        reloadSvg: true,
        reloadModel: Boolean(opts.reloadModel || rebuiltNow),
        reloadReview: Boolean(opts.reloadReview),
        preserveCamera: true,
        switchReviewTab: Boolean(opts.switchReviewTab),
      });
    }
    if (opts.toastOk) ctx.actions.showToast(opts.toastOk(data), 'ok');
    ctx.actions.logCmd(`bridge("${endpoint}", ok=true)`);
    return data;
  } catch (err) {
    ctx.actions.showToast(`工作台通信异常：${err.message || err}`, 'err');
    return { ok: false, error: String(err) };
  }
}

export async function connectLiveBridge(ctx) {
  try {
    const r = await fetch('/api/state');
    if (!r.ok) return false;
    const st = await r.json();
    await hydrateFromBridgeState(ctx, st, {
      reloadSvg: true,
      reloadModel: !ctx.state.currentRoot,
      reloadReview: !ctx.state.currentReviewData,
      preserveCamera: false,
      hydrateLookdev: true,
    });
    if (typeof EventSource !== 'undefined' && !ctx.state.bridgeEventSource) {
      ctx.state.bridgeEventSource = new EventSource('/api/events');
      ctx.state.bridgeEventSource.onmessage = async (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          const evType = msg.event || '';
          if (evType === 'rebuild_started' || evType === 'simulation_started') {
            const fresh = await fetch('/api/state').then((x) => (x.ok ? x.json() : null));
            if (fresh) {
              ctx.state.bridgeState = fresh;
              updateBridgePill(ctx);
            }
            ctx.actions.showToast(
              evType === 'simulation_started' ? '正在运行真实 CalculiX FEA 应力仿真...' : '正在重编 3D 实体模型与图纸...',
              'warn',
              8000
            );
          } else if (evType === 'rebuild_completed') {
            const fresh = await fetch('/api/state').then((x) => (x.ok ? x.json() : null));
            if (fresh) await hydrateFromBridgeState(ctx, fresh, { reloadSvg: true, reloadModel: true, preserveCamera: true });
            ctx.actions.showToast(`3D 重编完成（${msg.revision_id || ''} · ${msg.elapsed_seconds ?? ''}s）`, 'ok');
          } else if (evType === 'simulation_completed') {
            const fresh = await fetch('/api/state').then((x) => (x.ok ? x.json() : null));
            if (fresh) await hydrateFromBridgeState(ctx, fresh, { reloadSvg: false, reloadReview: true, switchReviewTab: true });
            const rd = ctx.state.currentReviewData;
            const v = rd ? (VERDICT_ZH[rd.verdict] || rd.verdict) : '完成';
            ctx.actions.showToast(`真实 FEA 仿真完成：${v}（${msg.elapsed_seconds ?? ''}s）`, rd && rd.verdict === 'PASS' ? 'ok' : 'warn', 5000);
          } else if (evType === 'rebuild_failed' || evType === 'simulation_failed') {
            const fresh = await fetch('/api/state').then((x) => (x.ok ? x.json() : null));
            if (fresh) {
              ctx.state.bridgeState = fresh;
              updateBridgePill(ctx);
            }
            ctx.actions.showToast(`${evType === 'simulation_failed' ? 'FEA 仿真失败' : '3D 重编失败'}：${(msg.stderr_tail || '请查看日志').slice(0, 80)}`, 'err', 5500);
          } else if (['patch_applied', 'revision_rewound', 'gate_approved', 'loop_mode_updated', 'param_lock_changed', 'reviewer_toggled', 'lookdev_updated'].includes(evType)) {
            const fresh = await fetch('/api/state').then((x) => (x.ok ? x.json() : null));
            if (fresh) await hydrateFromBridgeState(ctx, fresh, { reloadSvg: true, hydrateLookdev: evType === 'lookdev_updated' });
          }
        } catch (_) {}
      };
    }
    return true;
  } catch (_) {
    return false;
  }
}
