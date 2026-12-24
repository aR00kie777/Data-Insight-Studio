/**
 * 主应用：5 步向导 + 工作台 / 历史记录 / 方法说明。
 * 页面布局、交互流程与视觉风格对齐《数据分析可视化网站前端界面设计方案》。
 */

import { state, STEPS, subscribe, setState, setStep, setDataset, setColumnType,
  setMethod, setParam, resetWizard, pushHistory, toast } from './store.js';
import { fetchMethods, fetchDemos, uploadDataset, uploadDemo, runAnalysis } from './api.js';
import { renderFigure, disposeAllCharts, escapeHtml as esc } from './charts.js';

// 示例清单由后端扫描 examples/ 目录动态提供
let demos = [];

let abortController = null;
let slowTimer = null;
let currentParamsValid = true;

// ---------------------------------------------------------------------------
// 渲染入口
// ---------------------------------------------------------------------------

function render() {
  renderTopNav();
  renderStepBar();
  disposeAllCharts();

  const container = document.getElementById('view-container');
  container.innerHTML = '';

  if (state.view === 'history') container.appendChild(renderHistoryView());
  else if (state.view === 'docs') container.appendChild(renderDocsView());
  else if (state.view !== 'wizard') container.appendChild(renderWorkbench());
  else container.appendChild(renderWizard());
}

function renderTopNav() {
  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === state.view);
  });
  document.getElementById('theme-toggle').textContent = isDark() ? '☀' : '☾';
}

function renderStepBar() {
  const wrap = document.getElementById('stepbar-wrap');
  wrap.style.display = state.view === 'wizard' ? '' : 'none';
  const bar = document.getElementById('stepbar');
  bar.innerHTML = '';

  STEPS.forEach((label, idx) => {
    const n = idx + 1;
    const done = n < state.step;
    const active = n === state.step;
    const btn = document.createElement('button');
    btn.className = `step-item${active ? ' active' : ''}${done ? ' done' : ''}`;
    btn.disabled = n > state.step;
    btn.innerHTML = `
      <span class="step-pill">
        <span class="step-num">${done ? '✓' : n}</span>${label}
      </span>
    `;
    btn.addEventListener('click', () => n < state.step && setStep(n));
    bar.appendChild(btn);
    if (idx < STEPS.length - 1) {
      const conn = document.createElement('div');
      conn.className = 'step-connector';
      bar.appendChild(conn);
    }
  });
}

function renderWizard() {
  const box = document.createElement('div');
  const header = document.createElement('div');
  header.className = 'page-header row-between';
  header.innerHTML = `
    <div>
      <div class="page-title">${esc(STEPS[state.step - 1])}</div>
      <div class="page-subtitle">${esc(stepSubtitle(state.step))}</div>
    </div>
    <button class="btn btn-sm" id="btn-new-analysis">＋ 新建分析</button>
  `;
  header.querySelector('#btn-new-analysis').addEventListener('click', resetWizard);
  box.appendChild(header);

  const views = {
    1: stepUpload,
    2: stepPreview,
    3: stepMethod,
    4: stepParams,
    5: stepResult,
  };
  box.appendChild(views[state.step]());
  return box;
}

function stepSubtitle(step) {
  return [
    '支持 CSV / Excel / JSON，也可直接加载示例数据集',
    '检查数据并修正列类型，类型信息将用于方法可用性判断',
    '根据当前数据要求选择分析方法，不满足条件的方法会置灰',
    '参数由方法元数据动态生成，配置完成后运行分析',
    '分析结果为统一卡片，可导出 PNG / CSV / JSON',
  ][step - 1];
}

// ---------------------------------------------------------------------------
// 工作台
// ---------------------------------------------------------------------------

function renderWorkbench() {
  const box = document.createElement('div');
  box.innerHTML = `
    <div class="welcome-card">
      <h1>欢迎使用数据分析平台</h1>
      <p>基于 Gower 相似性 / PCA / DTW / CART / AGNES / DBSCAN 的在线分析平台 · 上传数据 → 选择方法 → 查看可视化结果</p>
    </div>
    <div class="action-grid">
      <button class="action-card" id="act-new">
        <div class="action-icon">＋</div>
        <h3>开始新分析</h3>
        <p>上传 CSV / Excel / JSON 数据集，5 步完成分析</p>
      </button>
      <button class="action-card" id="act-demo">
        <div class="action-icon">📁</div>
        <h3>查看示例数据集</h3>
        <p>数值分类 / 混合类型 / 时间序列 / 聚类示例</p>
      </button>
    </div>
    <div class="card">
      <div class="row-between" style="margin-bottom:14px">
        <div class="card-title">最近任务</div>
        <span class="small muted">本地记录 · 最多保留 30 条</span>
      </div>
      ${historyTableHtml(state.history.slice(0, 8))}
    </div>
  `;
  box.querySelector('#act-new').addEventListener('click', () => setState({ view: 'wizard', step: 1, error: null }));
  box.querySelector('#act-demo').addEventListener('click', () => setState({ view: 'wizard', step: 1, error: null }));
  box.querySelectorAll('[data-open-task]').forEach((btn) => {
    btn.addEventListener('click', () => openHistoryTask(btn.dataset.openTask));
  });
  return box;
}

function historyTableHtml(items) {
  if (!items.length) {
    return '<div class="state-box" style="padding:32px"><div class="state-desc">暂无分析记录，点击上方卡片开始第一次分析。</div></div>';
  }
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>数据集</th><th>方法</th><th>时间</th><th>耗时</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          ${items.map((h) => `
            <tr>
              <td>${esc(h.fileName)}</td>
              <td>${esc(h.methodName || h.method)}</td>
              <td>${esc(formatTime(h.timestamp))}</td>
              <td>${Number(h.elapsed || 0).toFixed(2)}s</td>
              <td><span class="badge badge-green">✓ 完成</span></td>
              <td><button class="btn btn-sm" data-open-task="${esc(h.taskId)}">查看</button></td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

// ---------------------------------------------------------------------------
// Step 1 · 数据上传
// ---------------------------------------------------------------------------

function stepUpload() {
  const box = document.createElement('div');
  box.className = 'upload-layout';

  const left = document.createElement('div');
  left.className = 'stack';
  left.innerHTML = `
    <div class="dropzone" id="dropzone" role="button" tabindex="0" aria-label="拖拽文件到此处或点击上传">
      <div class="dropzone-icon">⬆</div>
      <div class="dropzone-title">拖拽文件到此处，或点击上传</div>
      <div class="dropzone-hint">支持 CSV / Excel / JSON，≤ 50MB</div>
      <input type="file" id="file-input" accept=".csv,.xlsx,.xls,.json,.txt" hidden />
      <div class="progress-bar" id="upload-progress" style="display:none"><div class="progress-fill" id="upload-fill" style="width:0%"></div></div>
    </div>
    ${state.error ? `<div class="error-box"><b>上传失败</b><div>${esc(state.error)}</div></div>` : ''}
    ${state.dataset ? `
      <div class="card">
        <div class="row-between">
          <div class="row">
            <span style="font-size:22px">✅</span>
            <div>
              <div style="font-weight:600">${esc(state.dataset.fileName)}</div>
              <div class="small muted">${state.dataset.rows.toLocaleString()} 行 × ${state.dataset.cols} 列</div>
            </div>
          </div>
          <button class="btn btn-primary" id="btn-to-preview">下一步：数据预览 →</button>
        </div>
        <div class="row" style="margin-top:12px;flex-wrap:wrap;gap:6px">
          ${typeBadges(state.dataset.columns)}
        </div>
      </div>` : ''}
  `;

  const right = document.createElement('div');
  right.className = 'card';
  right.innerHTML = `
    <div class="card-title">示例数据集</div>
    <div class="card-subtitle">来自 examples 目录 · 一键加载，快速体验各分析方法</div>
    <div class="demo-list">
      ${demos.length ? demos.map((d) => `
        <button class="demo-btn" data-demo="${esc(d.id)}">
          <div>
            <div style="font-weight:600;font-size:13px">${esc(d.name)}</div>
            <div class="small muted">${esc(d.desc)}</div>
            <div class="small muted" style="margin-top:3px">${d.rows} 行 × ${d.cols} 列 · ${esc((d.methods || []).map((m) => m.toUpperCase()).join(' / ') || '自定义分析')}</div>
          </div>
          <span class="muted">→</span>
        </button>`).join('') : '<div class="small muted" style="padding:16px 0">正在加载示例数据集…</div>'}
    </div>
  `;

  box.appendChild(left);
  box.appendChild(right);

  // 拖拽与点击上传
  const dz = left.querySelector('#dropzone');
  const input = left.querySelector('#file-input');
  const progress = left.querySelector('#upload-progress');
  const fill = left.querySelector('#upload-fill');

  dz.addEventListener('click', () => input.click());
  dz.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') input.click(); });
  dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('drag-active'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('drag-active'));
  dz.addEventListener('drop', (e) => {
    e.preventDefault(); dz.classList.remove('drag-active');
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
  });
  input.addEventListener('change', () => { if (input.files[0]) handleFile(input.files[0]); });

  async function handleFile(file) {
    if (file.size > 50 * 1024 * 1024) {
      setState({ error: '文件不能超过 50MB' });
      toast('文件不能超过 50MB', true);
      return;
    }
    progress.style.display = 'block';
    fill.style.width = '0%';
    setState({ error: null, running: true });
    try {
      const data = await uploadDataset(file, (p) => { fill.style.width = `${Math.round(p * 100)}%`; });
      setDataset(data);
      toast('数据上传成功');
    } catch (err) {
      setState({ error: err.message });
      toast(err.message, true);
    } finally {
      setState({ running: false });
    }
  }

  right.querySelectorAll('[data-demo]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      setState({ error: null, running: true });
      try {
        const data = await uploadDemo(btn.dataset.demo);
        setDataset(data);
        toast(`已加载 ${data.fileName}`);
      } catch (err) {
        setState({ error: err.message });
        toast(err.message, true);
      } finally {
        setState({ running: false });
      }
    });
  });

  left.querySelector('#btn-to-preview')?.addEventListener('click', () => setStep(2));
  return box;
}

function typeBadges(columns) {
  const counts = { numeric: 0, categorical: 0, datetime: 0, ignored: 0 };
  columns.forEach((c) => { counts[c.type] = (counts[c.type] || 0) + 1; });
  const labels = { numeric: '数值', categorical: '类别', datetime: '日期', ignored: '忽略' };
  const cls = { numeric: 'badge-blue', categorical: 'badge-green', datetime: 'badge-amber', ignored: '' };
  return Object.entries(counts)
    .filter(([, n]) => n > 0)
    .map(([k, n]) => `<span class="badge ${cls[k]}">${labels[k]} ${n}</span>`)
    .join('');
}

// ---------------------------------------------------------------------------
// Step 2 · 数据预览与字段配置
// ---------------------------------------------------------------------------

function stepPreview() {
  const ds = state.dataset;
  if (!ds) return emptyState('尚未上传数据', '请返回第 1 步上传或加载示例数据集。', 1);

  const box = document.createElement('div');
  box.className = 'preview-layout';

  const preview = ds.preview || [];
  const cols = ds.columns || [];
  const left = document.createElement('div');
  left.className = 'card';
  left.innerHTML = `
    <div class="row-between" style="margin-bottom:12px">
      <div class="card-title">数据预览 <span class="small muted">（前 ${preview.length} 行）</span></div>
      <div class="row">
        <span class="badge">${ds.rows} 行 × ${ds.cols} 列</span>
        <button class="btn btn-primary btn-sm" id="btn-to-method">下一步：选择方法 →</button>
      </div>
    </div>
    <div class="table-wrap table-scroll">
      <table class="data-table">
        <thead><tr>
          <th>#</th>
          ${cols.map((c) => `<th>
            <div>${esc(c.name)}</div>
            <select class="col-type-select" data-col-type="${esc(c.name)}" aria-label="${esc(c.name)} 列类型">
              ${columnTypeOptions(c.type)}
            </select>
          </th>`).join('')}
        </tr></thead>
        <tbody>
          ${preview.map((row, i) => `<tr><td class="muted">${i + 1}</td>${cols.map((c) => `<td>${esc(fmtCell(row[c.name]))}</td>`).join('')}</tr>`).join('')}
        </tbody>
      </table>
    </div>
  `;

  const right = document.createElement('div');
  right.className = 'card';
  right.innerHTML = `
    <div class="card-title">字段配置</div>
    <div class="card-subtitle">勾选参与分析的列，可修正列类型</div>
    <div style="margin-top:12px">
      ${cols.map((c) => `
        <div class="field-row">
          <label class="row" style="gap:8px;min-width:0">
            <input type="checkbox" class="field-check" data-col="${esc(c.name)}" ${c.type !== 'ignored' ? 'checked' : ''} />
            <span style="overflow:hidden;text-overflow:ellipsis">${esc(c.name)}</span>
          </label>
          <select class="field-select" data-col-type="${esc(c.name)}" aria-label="${esc(c.name)} 类型">
            ${columnTypeOptions(c.type)}
          </select>
        </div>`).join('')}
    </div>
    <div style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border)">
      <div class="small muted">缺失值统计</div>
      ${Object.entries(ds.missing || {}).filter(([, n]) => n > 0).map(([k, n]) =>
        `<div class="row-between small" style="margin-top:6px"><span>${esc(k)}</span><span class="badge badge-amber">${n} 缺失</span></div>`
      ).join('') || '<div class="small muted" style="margin-top:6px">无缺失值</div>'}
    </div>
    <div class="hint-box" style="margin-top:14px">将列标记为「忽略」可排除 id 等非分析字段；类型信息会用于判断方法是否可用。</div>
  `;

  box.appendChild(left);
  box.appendChild(right);

  box.querySelectorAll('[data-col-type]').forEach((sel) => {
    sel.addEventListener('change', () => {
      const name = sel.dataset.colType;
      const type = sel.value;
      setColumnType(name, type);
      // 同步其它 select 与勾选框
      box.querySelectorAll(`[data-col-type="${CSS.escape(name)}"]`).forEach((s) => { if (s !== sel) s.value = type; });
      const chk = box.querySelector(`[data-col="${CSS.escape(name)}"]`);
      if (chk) chk.checked = type !== 'ignored';
    });
  });
  box.querySelectorAll('.field-check').forEach((chk) => {
    chk.addEventListener('change', () => {
      const name = chk.dataset.col;
      setColumnType(name, chk.checked ? 'numeric' : 'ignored');
      box.querySelectorAll(`[data-col-type="${CSS.escape(name)}"]`).forEach((s) => { s.value = chk.checked ? 'numeric' : 'ignored'; });
    });
  });
  left.querySelector('#btn-to-method').addEventListener('click', () => setStep(3));
  return box;
}

function columnTypeOptions(current) {
  return [
    ['numeric', '数值'],
    ['categorical', '类别'],
    ['datetime', '日期'],
    ['ignored', '忽略'],
  ].map(([v, l]) => `<option value="${v}" ${v === current ? 'selected' : ''}>${l}</option>`).join('');
}

function fmtCell(v) {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(4).replace(/0+$/, '').replace(/\.$/, '');
  return String(v);
}

// ---------------------------------------------------------------------------
// Step 3 · 方法选择
// ---------------------------------------------------------------------------

function stepMethod() {
  const ds = state.dataset;
  if (!ds) return emptyState('尚未上传数据', '请返回第 1 步上传数据。', 1);

  const box = document.createElement('div');
  const activeCols = ds.columns.filter((c) => c.type !== 'ignored');
  const grid = document.createElement('div');
  grid.className = 'method-grid';

  state.methods.forEach((m) => {
    const reasons = checkRequirements(m, activeCols, ds.rows);
    const disabled = reasons.length > 0;
    const card = document.createElement('button');
    card.className = `method-card${disabled ? ' disabled' : ''}${state.selectedMethod === m.id ? ' selected' : ''}`;
    card.disabled = disabled;
    card.title = disabled ? reasons.join('；') : m.description;
    card.innerHTML = `
      <div class="method-icon">${esc(m.icon)}</div>
      <div class="method-name">${esc(m.name)}</div>
      <div class="method-desc">${esc(m.description)}</div>
      <div class="method-tags">${methodTags(m, activeCols)}</div>
      ${disabled ? `<div class="method-reason">⚠ ${esc(reasons.join('；'))}</div>` : ''}
      ${state.selectedMethod === m.id ? '<div class="badge badge-blue" style="margin-top:10px">✓ 已选择</div>' : ''}
    `;
    card.addEventListener('click', () => {
      const def = defaultParamsFor(m, activeCols);
      setMethod(m.id, def);
      setStep(4);
    });
    grid.appendChild(card);
  });

  box.appendChild(grid);

  const footer = document.createElement('div');
  footer.className = 'row-between';
  footer.style.marginTop = '20px';
  footer.innerHTML = `
    <button class="btn" id="btn-back-preview">← 上一步</button>
    <span class="small muted">共 ${state.methods.length} 种分析方法 · 基于当前 ${activeCols.length} 个有效列</span>
  `;
  footer.querySelector('#btn-back-preview').addEventListener('click', () => setStep(2));
  box.appendChild(footer);
  return box;
}

function methodTags(m, activeCols) {
  const nNum = activeCols.filter((c) => c.type === 'numeric' || c.type === 'datetime').length;
  const nCat = activeCols.filter((c) => c.type === 'categorical').length;
  const req = m.requirements || {};
  const tags = [];
  if (req.minNumeric && nNum >= req.minNumeric) tags.push(`数值 ${nNum}`);
  if (nCat > 0) tags.push(`类别 ${nCat}`);
  tags.push(`≥${req.minRows || 5} 行`);
  if (req.needTarget) tags.push('需目标列');
  return tags.map((t) => `<span class="badge badge-blue">${esc(t)}</span>`).join('');
}

/** 与后端 check_requirements 一致的前端可用性判断。 */
function checkRequirements(m, columns, rows) {
  const reasons = [];
  const req = m.requirements || {};
  const nNum = columns.filter((c) => c.type === 'numeric' || c.type === 'datetime').length;
  const nCat = columns.filter((c) => c.type === 'categorical').length;
  if (rows < (req.minRows || 0)) reasons.push(`至少需要 ${req.minRows} 行，当前 ${rows} 行`);
  if (nNum < (req.minNumeric || 0)) reasons.push(`至少需要 ${req.minNumeric} 个数值列，当前只有 ${nNum} 个`);
  if (req.needTarget && nNum + nCat < 2) reasons.push('需要目标列和至少 1 个特征列');
  return reasons;
}

/** 为方法生成合理的默认参数（含动态列自动填充）。 */
function defaultParamsFor(m, activeCols) {
  const def = {};
  const nums = activeCols.filter((c) => c.type === 'numeric' || c.type === 'datetime').map((c) => c.name);
  const cats = activeCols.filter((c) => c.type === 'categorical').map((c) => c.name);
  const all = activeCols.map((c) => c.name);

  m.params.forEach((p) => {
    let v = p.default;
    if (p.type === 'column') {
      if (p.key === 'series_a') v = nums[0] || '__none__';
      else if (p.key === 'series_b') v = nums[1] || '__none__';
      else if (p.key === 'target_column') v = cats[cats.length - 1] || all[all.length - 1] || '__none__';
      else if (p.key === 'color_by') v = cats[0] || '__none__';
      else v = '__none__';
    }
    def[p.key] = v;
  });
  return def;
}

// ---------------------------------------------------------------------------
// Step 4 · 参数配置
// ---------------------------------------------------------------------------

function stepParams() {
  const m = state.methods.find((x) => x.id === state.selectedMethod);
  const ds = state.dataset;
  if (!m || !ds) return emptyState('未选择方法', '请返回第 3 步选择分析方法。', 3);

  const activeCols = ds.columns.filter((c) => c.type !== 'ignored');
  const nums = activeCols.filter((c) => c.type === 'numeric' || c.type === 'datetime').map((c) => c.name);
  const cats = activeCols.filter((c) => c.type === 'categorical').map((c) => c.name);
  const all = activeCols.map((c) => c.name);
  const dynamicMap = { numeric_columns: nums, categorical_columns: cats, all_columns: all };

  const box = document.createElement('div');
  box.className = 'param-layout';

  const left = document.createElement('div');
  left.className = 'card';
  left.innerHTML = `
    <div class="card-title">参数配置 · ${esc(m.name)}</div>
    <div class="card-subtitle">${esc(m.description)}</div>
    <div id="param-form" style="margin-top:8px"></div>
    <div class="row-between" style="margin-top:20px;padding-top:16px;border-top:1px solid var(--border)">
      <button class="btn" id="btn-back-method">← 上一步</button>
      <button class="btn btn-primary" id="btn-run">运行分析 →</button>
    </div>
    ${state.error ? `<div class="error-box" style="margin-top:16px"><b>运行失败</b><div>${esc(state.error)}</div>${errHintHtml(state.error)}</div>` : ''}
  `;

  const form = left.querySelector('#param-form');
  m.params.forEach((p) => {
    const row = document.createElement('div');
    row.className = 'param-row';
    const val = state.params[p.key] ?? p.default;
    let control = '';

    if (p.type === 'number') {
      control = `<input type="number" class="input input-sm" data-param="${esc(p.key)}"
        value="${esc(val)}" min="${p.min ?? ''}" max="${p.max ?? ''}" step="${p.step ?? 1}" />`;
    } else if (p.type === 'select') {
      control = `<select class="select select-md" data-param="${esc(p.key)}">
        ${(p.options || []).map((o) => `<option value="${esc(o.value)}" ${String(val) === String(o.value) ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}
      </select>`;
    } else if (p.type === 'boolean') {
      control = `<label class="row" style="gap:8px;cursor:pointer">
        <input type="checkbox" class="checkbox" data-param="${esc(p.key)}" ${val ? 'checked' : ''} />
        <span class="small muted">${val ? '启用' : '禁用'}</span>
      </label>`;
    } else if (p.type === 'column') {
      const opts = dynamicMap[p.dynamic] || all;
      const optional = !['target_column', 'series_a', 'series_b'].includes(p.key);
      control = `<select class="select select-md" data-param="${esc(p.key)}">
        ${optional ? `<option value="__none__" ${val === '__none__' ? 'selected' : ''}>（不使用）</option>` : ''}
        ${opts.map((c) => `<option value="${esc(c)}" ${val === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}
      </select>`;
    } else if (p.type === 'columns') {
      const opts = dynamicMap[p.dynamic] || all;
      control = `<select class="select select-md" multiple size="4" data-param="${esc(p.key)}">
        ${opts.map((c) => `<option value="${esc(c)}" ${(Array.isArray(val) && val.includes(c)) ? 'selected' : ''}>${esc(c)}</option>`).join('')}
      </select>`;
    }

    row.innerHTML = `
      <label class="param-label">${esc(p.label)}</label>
      <div>${control}${p.help ? `<div class="param-help">${esc(p.help)}</div>` : ''}</div>
    `;
    form.appendChild(row);
  });

  const validate = () => {
    let ok = true;
    m.params.forEach((p) => {
      if (p.type !== 'number') return;
      const el = form.querySelector(`[data-param="${CSS.escape(p.key)}"]`);
      const v = Number(el.value);
      const invalid = el.value === '' || Number.isNaN(v)
        || (p.min !== undefined && v < p.min)
        || (p.max !== undefined && v > p.max);
      el.classList.toggle('invalid', invalid);
      if (invalid) ok = false;
    });
    currentParamsValid = ok;
    left.querySelector('#btn-run').disabled = !ok || state.running;
  };

  form.addEventListener('input', (e) => {
    const el = e.target.closest('[data-param]');
    if (!el) return;
    const key = el.dataset.param;
    let value;
    if (el.type === 'checkbox') value = el.checked;
    else if (el.type === 'number') value = el.value === '' ? '' : Number(el.value);
    else if (el.multiple) value = Array.from(el.selectedOptions).map((o) => o.value);
    else value = el.value;
    setParam(key, value);
    if (el.type === 'checkbox') {
      const label = el.parentElement.querySelector('.small');
      if (label) label.textContent = value ? '启用' : '禁用';
    }
    validate();
  });
  validate();

  // 右侧帮助面板
  const right = document.createElement('div');
  right.className = 'help-panel';
  right.innerHTML = `
    <h3>方法说明 · ${esc(m.name)}</h3>
    <p class="small" style="color:var(--text-secondary);line-height:1.7">${esc(m.description)}</p>
    <div class="small muted" style="margin-top:10px">分类：${esc(m.category)} · 原始算法：${esc(m.source)}</div>
    <h3 style="margin-top:20px">参数解释</h3>
    <ul>${m.params.map((p) => `<li><b>${esc(p.label)}</b>：${esc(p.help || '无特殊说明')}</li>`).join('')}</ul>
    <h3 style="margin-top:20px">预期输出</h3>
    <div class="row" style="flex-wrap:wrap;gap:6px">
      ${(m.outputs || []).map((o) => `<span class="badge badge-blue">${esc(o)}</span>`).join('')}
    </div>
  `;

  left.querySelector('#btn-back-method').addEventListener('click', () => setStep(3));
  left.querySelector('#btn-run').addEventListener('click', () => executeAnalysis());

  box.appendChild(left);
  box.appendChild(right);
  return box;
}

function errHintHtml() {
  return '<div class="small" style="margin-top:8px;opacity:0.85">请检查数据列类型或参数范围后重试。</div>';
}

async function executeAnalysis() {
  abortController = new AbortController();
  setState({ running: true, error: null });

  slowTimer = setTimeout(() => toast('仍在计算，请勿关闭页面…'), 10000);
  try {
    const res = await runAnalysis({
      fileId: state.dataset.fileId,
      columns: state.dataset.columns,
      method: state.selectedMethod,
      params: state.params,
    }, abortController.signal);
    pushHistory({ ...res, fileId: state.dataset.fileId });
    setStep(5);
    setState({ result: res });
    toast('分析完成');
  } catch (err) {
    setState({ error: err.message || '分析失败' });
    toast(err.message || '分析失败', true);
  } finally {
    clearTimeout(slowTimer);
    setState({ running: false });
  }
}

// ---------------------------------------------------------------------------
// Step 5 · 结果可视化
// ---------------------------------------------------------------------------

function stepResult() {
  const r = state.result;
  if (!r) return emptyState('暂无分析结果', '请返回第 4 步运行分析。', 4);

  const box = document.createElement('div');
  box.className = 'stack';

  // 摘要条（对应设计方案 5.6）
  const summary = document.createElement('div');
  summary.className = 'result-summary';
  summary.innerHTML = `
    <div class="row-between" style="flex-wrap:wrap">
      <div class="row">
        <span style="color:var(--success);font-size:22px">✅</span>
        <div>
          <div style="font-weight:600">${esc(r.methodName)} · 分析完成</div>
          <div class="small muted">耗时 ${Number(r.elapsed).toFixed(2)}s · ${r.rows} 行 × ${r.cols} 列 · 任务 ${esc(r.taskId)}</div>
        </div>
      </div>
      <div class="row" style="flex-wrap:wrap">
        <button class="btn btn-sm" id="btn-export-json">导出 JSON</button>
        <button class="btn btn-sm" id="btn-rerun">重新运行</button>
        <button class="btn btn-sm btn-primary" id="btn-change-method">换个方法</button>
      </div>
    </div>
    <div class="summary-metrics">${summaryBadges(r.summary)}</div>
  `;
  summary.querySelector('#btn-export-json').addEventListener('click', () => exportJson(r));
  summary.querySelector('#btn-rerun').addEventListener('click', () => executeAnalysis());
  summary.querySelector('#btn-change-method').addEventListener('click', () => setStep(3));
  box.appendChild(summary);

  if (r.warnings?.length) {
    const warn = document.createElement('div');
    warn.className = 'hint-box';
    warn.innerHTML = r.warnings.map((w) => `⚠ ${esc(w)}`).join('<br/>');
    box.appendChild(warn);
  }

  // 结果卡片网格
  const grid = document.createElement('div');
  grid.className = 'result-grid';
  r.figures.forEach((fig, idx) => {
    grid.appendChild(renderFigure(fig));
    // 延迟初始化后续图表，避免同帧阻塞
    void idx;
  });
  box.appendChild(grid);

  // 数据表（对应 tables 数组）
  if (r.tables?.length) {
    r.tables.forEach((t) => {
      const card = document.createElement('div');
      card.className = 'card';
      card.innerHTML = `
        <div class="figure-head"><div class="figure-title">${esc(t.title)}</div>
          <button class="btn btn-sm" data-export-table="${esc(t.id)}">导出 CSV</button></div>
        <div class="table-wrap table-scroll">
          <table class="data-table">
            <thead><tr>${t.columns.map((c) => `<th>${esc(String(c))}</th>`).join('')}</tr></thead>
            <tbody>${t.rows.slice(0, 100).map((row) => `<tr>${row.map((v) => `<td>${esc(fmtCell(v))}</td>`).join('')}</tr>`).join('')}</tbody>
          </table>
        </div>
      `;
      card.querySelector('[data-export-table]').addEventListener('click', () => {
        const csv = '\uFEFF' + [t.columns, ...t.rows]
          .map((row) => row.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
        a.download = `${t.id}.csv`;
        a.click();
        URL.revokeObjectURL(a.href);
      });
      box.appendChild(card);
    });
  }

  return box;
}

function summaryBadges(summary) {
  return Object.entries(summary || {}).slice(0, 8).map(([k, v]) => {
    const text = Array.isArray(v)
      ? v.slice(0, 4).map((x) => Number(x).toFixed(3)).join(', ') + (v.length > 4 ? '…' : '')
      : typeof v === 'number' ? (Number.isInteger(v) ? String(v) : v.toFixed(4)) : String(v);
    return `<span class="badge badge-blue">${esc(k)}: ${esc(text)}</span>`;
  }).join('');
}

function exportJson(result) {
  const blob = new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `analysis_${result.taskId}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

// ---------------------------------------------------------------------------
// 历史记录 / 方法说明 / 空态
// ---------------------------------------------------------------------------

function renderHistoryView() {
  const box = document.createElement('div');
  box.innerHTML = `
    <div class="page-header">
      <div class="page-title">历史记录</div>
      <div class="page-subtitle">本地保存的分析任务，点击「查看」可恢复完整结果</div>
    </div>
    <div class="card">${historyTableHtml(state.history)}</div>
  `;
  box.querySelectorAll('[data-open-task]').forEach((btn) => {
    btn.addEventListener('click', () => openHistoryTask(btn.dataset.openTask));
  });
  return box;
}

function openHistoryTask(taskId) {
  const item = state.history.find((h) => h.taskId === taskId);
  if (!item) return toast('未找到该任务记录', true);
  // 若当前数据集不匹配（如刷新后 fileId 失效），提示重新上传
  setState({
    view: 'wizard',
    step: 5,
    selectedMethod: item.method,
    params: item.params || {},
    result: item.result,
    error: null,
    dataset: state.dataset?.fileId === item.fileId ? state.dataset : {
      fileId: item.fileId, fileName: item.fileName,
      rows: item.result?.rows || 0, cols: 0, columns: item.columns || [],
      preview: [], missing: {},
    },
  });
}

function renderDocsView() {
  const box = document.createElement('div');
  box.innerHTML = `
    <div class="page-header">
      <div class="page-title">方法说明</div>
      <div class="page-subtitle">6 种分析方法的算法原理、数据要求与参数说明</div>
    </div>
    <div class="stack">
      ${state.methods.map((m) => `
        <div class="card">
          <div class="row-between">
            <div class="row"><span style="font-size:24px">${esc(m.icon)}</span>
              <div><div class="card-title">${esc(m.name)}</div>
                <div class="card-subtitle">${esc(m.category)} · 原始实现：${esc(m.source)}</div></div>
            </div>
            <span class="badge badge-blue">${m.requirements?.minRows || 5} 行起</span>
          </div>
          <p class="small" style="color:var(--text-secondary);margin-top:12px;line-height:1.7">${esc(m.description)}</p>
          <div class="row" style="flex-wrap:wrap;gap:6px;margin-top:12px">
            ${m.params.map((p) => `<span class="badge">${esc(p.label)}：默认 ${esc(String(p.default))}</span>`).join('')}
          </div>
        </div>`).join('')}
    </div>
  `;
  return box;
}

function emptyState(title, desc, backStep) {
  const box = document.createElement('div');
  box.className = 'state-box';
  box.innerHTML = `
    <div class="state-icon">📭</div>
    <div class="state-title">${esc(title)}</div>
    <div class="state-desc">${esc(desc)}</div>
    <button class="btn btn-primary" id="btn-empty-back" style="margin-top:18px">返回第 ${backStep} 步</button>
  `;
  box.querySelector('#btn-empty-back').addEventListener('click', () => setStep(backStep));
  return box;
}

function formatTime(iso) {
  try {
    const d = new Date(iso);
    return `${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
  } catch { return iso; }
}

function isDark() { return document.documentElement.classList.contains('dark'); }

// ---------------------------------------------------------------------------
// 初始化
// ---------------------------------------------------------------------------

async function init() {
  // 主题
  const saved = localStorage.getItem('dis_theme');
  if (saved === 'dark') document.documentElement.classList.add('dark');

  document.getElementById('theme-toggle').addEventListener('click', () => {
    document.documentElement.classList.toggle('dark');
    localStorage.setItem('dis_theme', isDark() ? 'dark' : 'light');
    render();
  });

  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.addEventListener('click', () => setState({ view: btn.dataset.view, error: null }));
  });
  document.getElementById('nav-brand').addEventListener('click', () => setState({ view: 'workbench' }));

  subscribe(render);

  try {
    const methods = await fetchMethods();
    setState({ methods });
  } catch (err) {
    toast(`加载方法元数据失败：${err.message}`, true);
  }

  try {
    demos = await fetchDemos();
    render();
  } catch (err) {
    toast(`加载示例数据集失败：${err.message}`, true);
  }
}

init();
