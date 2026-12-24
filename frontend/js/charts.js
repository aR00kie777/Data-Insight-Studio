/**
 * 统一结果卡片渲染器（对应设计方案 6.6 ResultRenderer）。
 * 按 figure.type 分派到具体图表实现，新增方法只需返回新的 figure，前端零改动。
 */

const PALETTE = ['#2563EB', '#DC2626', '#16A34A', '#F59E0B', '#8B5CF6', '#0891B2', '#EC4899', '#64748B'];
const instances = new Map();

/** 释放所有已创建的图表实例，避免视图切换内存泄漏。 */
export function disposeAllCharts() {
  instances.forEach((chart) => chart.dispose());
  instances.clear();
}

function isDark() {
  return document.documentElement.classList.contains('dark');
}

function baseOption() {
  const dark = isDark();
  return {
    backgroundColor: 'transparent',
    textStyle: { color: dark ? '#CBD5E1' : '#475569', fontSize: 12 },
    color: PALETTE,
    tooltip: {
      backgroundColor: dark ? '#1E293B' : '#FFFFFF',
      borderColor: dark ? '#475569' : '#E2E8F0',
      textStyle: { color: dark ? '#F1F5F9' : '#0F172A', fontSize: 12 },
    },
    legend: {
      textStyle: { color: dark ? '#CBD5E1' : '#475569' },
      top: 0,
    },
    grid: { left: 56, right: 24, top: 42, bottom: 48, containLabel: true },
  };
}

function axisStyle() {
  const dark = isDark();
  return {
    axisLine: { lineStyle: { color: dark ? '#475569' : '#CBD5E1' } },
    axisTick: { show: false },
    axisLabel: { color: dark ? '#94A3B8' : '#64748B', fontSize: 11 },
    splitLine: { lineStyle: { color: dark ? '#334155' : '#E2E8F0', type: 'dashed' } },
  };
}

/** 渲染单个 figure 为 DOM 节点。 */
export function renderFigure(figure) {
  const card = document.createElement('div');
  card.className = `result-card${figure.span === 2 ? ' span-2' : ''}`;
  card.dataset.figureId = figure.id;

  const head = document.createElement('div');
  head.className = 'figure-head';
  head.innerHTML = `
    <div>
      <div class="figure-title">${esc(figure.title)}</div>
      ${figure.description ? `<div class="figure-desc">${esc(figure.description)}</div>` : ''}
    </div>
    <div class="figure-actions">
      <button class="btn btn-sm btn-ghost" data-act="table" title="查看数据表" aria-label="查看数据表">▤</button>
      ${figure.type !== 'table' && figure.type !== 'metric'
        ? '<button class="btn btn-sm btn-ghost" data-act="png" title="导出 PNG" aria-label="导出 PNG">⤓</button>' : ''}
      <button class="btn btn-sm btn-ghost" data-act="csv" title="导出数据 CSV" aria-label="导出数据 CSV">CSV</button>
      <button class="btn btn-sm btn-ghost" data-act="fold" title="折叠/展开" aria-label="折叠/展开">⌄</button>
    </div>
  `;
  card.appendChild(head);

  const body = document.createElement('div');
  body.className = 'figure-body';
  card.appendChild(body);

  // 交互按钮
  head.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-act]');
    if (!btn) return;
    const act = btn.dataset.act;
    if (act === 'fold') {
      body.style.display = body.style.display === 'none' ? '' : 'none';
      btn.textContent = body.style.display === 'none' ? '⌃' : '⌄';
    } else if (act === 'png') {
      exportPng(figure.id);
    } else if (act === 'csv') {
      exportCsv(figure);
    } else if (act === 'table') {
      body.innerHTML = '';
      body.appendChild(buildDataTable(figure));
    }
  });

  // 延迟到卡片挂载进 DOM 后再初始化 ECharts，否则容器宽度为 0
  drawFigure(body, figure, 20);
  return card;
}

/** 在指定容器中绘制图表（支持重绘以切换主题）。 */
export function drawFigure(container, figure, delay = 0) {
  const type = figure.type;
  const data = figure.data || {};

  if (type === 'table') {
    container.appendChild(buildDataTable(figure));
    return;
  }
  if (type === 'metric') {
    container.appendChild(buildMetricCards(data.items || []));
    return;
  }

  const box = document.createElement('div');
  const isTreeLike = type === 'dendrogram' || type === 'tree';
  box.className = `chart-box${isTreeLike ? ' tall' : ''}`;
  applyAutoHeight(box, type, data);
  container.appendChild(box);

  const doInit = () => {
    const option = buildOption(type, data);
    if (!option) return;
    const chart = echarts.init(box, isDark() ? 'dark' : null, { renderer: 'canvas' });
    // 显式覆盖暗色主题下的背景与字体，保证与页面 token 一致
    chart.setOption({ ...baseOption(), ...option });
    instances.set(figure.id, chart);
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(box);
  };

  if (delay > 0) setTimeout(doInit, delay);
  else doInit();
}

function buildOption(type, data) {
  switch (type) {
    case 'line': return lineOption(data);
    case 'scatter': return scatterOption(data);
    case 'heatmap': return heatmapOption(data);
    case 'bar': return barOption(data);
    case 'dendrogram': return dendrogramOption(data);
    case 'tree': return treeOption(data);
    case 'network': return networkOption(data);
    default: return null;
  }
}

function lineOption(data) {
  const axis = axisStyle();
  return {
    ...baseOption(),
    legend: { ...baseOption().legend, data: (data.series || []).map((s) => s.name) },
    xAxis: { type: 'category', data: (data.x || []).map(String), name: data.xLabel || '', nameLocation: 'middle', nameGap: 30, ...axis },
    yAxis: { type: 'value', name: data.yLabel || '', ...axis },
    series: (data.series || []).map((s) => ({
      name: s.name, type: 'line', data: s.y || [], smooth: false,
      symbol: 'circle', symbolSize: 5,
      lineStyle: { width: 2, color: s.color },
      itemStyle: { color: s.color },
    })),
  };
}

function scatterOption(data) {
  const axis = axisStyle();
  const series = (data.series || []).map((s) => ({
    name: s.name,
    type: 'scatter',
    data: (s.x || []).map((x, i) => [x, (s.y || [])[i]]),
    symbolSize: 8,
    itemStyle: { color: s.color || '#2563EB', opacity: 0.85 },
    lineStyle: s.connect ? { color: s.color || '#2563EB', width: 2 } : undefined,
  }));
  // 对齐路径：连线版本
  if (data.series?.[0]?.connect) {
    series[0].type = 'line';
    series[0].showSymbol = true;
    series[0].smooth = false;
  }
  // Biplot 载荷向量
  if (data.arrows && data.arrows.length) {
    const markLine = data.arrows.map((a) => ({
      name: a.name,
      coord: [0, 0],
      value: [a.x, a.y],
      label: { show: true, formatter: a.name, fontSize: 10 },
    }));
    series.push({
      name: '特征向量',
      type: 'scatter',
      data: [],
      markLine: {
        silent: true,
        symbol: ['none', 'arrow'],
        lineStyle: { color: '#F59E0B', width: 2 },
        data: markLine.map((m) => [{ coord: [0, 0] }, { coord: m.value, name: m.name }]),
      },
    });
  }
  return {
    ...baseOption(),
    legend: { ...baseOption().legend, data: (data.series || []).map((s) => s.name) },
    xAxis: { type: 'value', name: data.xLabel || '', nameLocation: 'middle', nameGap: 28, scale: true, ...axis },
    yAxis: { type: 'value', name: data.yLabel || '', scale: true, ...axis },
    series,
  };
}

function heatmapOption(data) {
  const dark = isDark();
  const xLabels = data.xLabels || [];
  const yLabels = data.yLabels || [];
  const small = xLabels.length <= 30 && yLabels.length <= 30;
  return {
    ...baseOption(),
    legend: { show: false },
    tooltip: {
      ...baseOption().tooltip,
      position: 'top',
      formatter: (p) => `${yLabels[p.value[1]]} ↔ ${xLabels[p.value[0]]}<br/>数值：<b>${Number(p.value[2]).toFixed(4)}</b>`,
    },
    grid: { left: 80, right: 24, top: 20, bottom: xLabels.length > 20 ? 90 : 56, containLabel: true },
    xAxis: {
      type: 'category', data: xLabels, splitArea: { show: true },
      axisLabel: {
        rotate: xLabels.length > 12 ? 45 : 0, fontSize: 10,
        interval: Math.max(0, Math.ceil(xLabels.length / 25) - 1),
        color: dark ? '#94A3B8' : '#64748B',
      },
      axisLine: { show: false }, axisTick: { show: false },
    },
    yAxis: {
      type: 'category', data: yLabels, splitArea: { show: true },
      axisLabel: {
        fontSize: 10,
        interval: Math.max(0, Math.ceil(yLabels.length / 25) - 1),
        color: dark ? '#94A3B8' : '#64748B',
      },
      axisLine: { show: false }, axisTick: { show: false },
    },
    visualMap: {
      min: data.min ?? 0, max: data.max ?? 1, calculable: true,
      orient: 'horizontal', left: 'center', bottom: 0,
      inRange: { color: ['#EFF6FF', '#93C5FD', '#2563EB', '#1E3A8A'] },
      textStyle: { color: dark ? '#CBD5E1' : '#475569', fontSize: 11 },
    },
    series: [{
      type: 'heatmap',
      data: data.values || [],
      progressive: 1000,
      itemStyle: { borderColor: dark ? '#1E293B' : '#FFFFFF', borderWidth: small ? 1 : 0 },
      emphasis: { itemStyle: { shadowBlur: 8, shadowColor: 'rgba(0,0,0,0.2)' } },
    }],
  };
}

function barOption(data) {
  const axis = axisStyle();
  const cats = data.categories || [];
  return {
    ...baseOption(),
    legend: { ...baseOption().legend, data: (data.series || []).map((s) => s.name) },
    grid: { left: 90, right: 30, top: 36, bottom: 48, containLabel: true },
    xAxis: { type: 'value', name: data.xLabel || '', ...axis },
    yAxis: {
      type: 'category', data: cats, ...axis,
      axisLabel: {
        ...axis.axisLabel, width: 110, overflow: 'truncate',
        interval: Math.max(0, Math.ceil(cats.length / 25) - 1),
      },
    },
    series: (data.series || []).map((s) => ({
      name: s.name, type: 'bar', data: s.data || [],
      itemStyle: { color: s.color || '#2563EB', borderRadius: [0, 4, 4, 0] },
      barMaxWidth: 24,
    })),
  };
}

/** 把 AGNES 合并历史转成 ECharts 正交树，形成树状图。 */
function dendrogramOption(data) {
  const root = dendrogramRoot(data);
  return treeOption(root.children?.length ? root : { name: '样本', children: [] });
}

/** 根据数据规模自动调整图表容器高度，避免大样本下标签/条目重叠。 */
function applyAutoHeight(box, type, data) {
  if (type === 'dendrogram') {
    const leaves = countLeaves(dendrogramRoot(data));
    if (leaves > 8) box.style.height = `${Math.min(3200, Math.max(460, leaves * 20 + 80))}px`;
  } else if (type === 'tree') {
    const leaves = countLeaves(treeRoot(data));
    if (leaves > 8) box.style.height = `${Math.min(1600, Math.max(460, leaves * 36 + 60))}px`;
  } else if (type === 'heatmap') {
    const rows = (data.yLabels || []).length;
    const cols = (data.xLabels || []).length;
    if (rows > 30 || cols > 30) {
      box.style.height = `${Math.min(640, Math.max(380, rows * 4 + 80))}px`;
    }
  } else if (type === 'bar') {
    const cats = (data.categories || []).length;
    if (cats > 20) box.style.height = `${Math.min(1500, Math.max(380, cats * 10 + 40))}px`;
  }
}

/** 把 AGNES 的 labels + linkages 还原成 ECharts 树根，供高度估算与渲染共用。 */
function dendrogramRoot(data) {
  const labels = data.labels || [];
  const linkages = data.linkages || [];
  if (!linkages.length) return { name: '合并树', children: [] };
  const nodes = new Map();
  labels.forEach((l, i) => nodes.set(i, { name: l, value: 0, children: [] }));
  linkages.forEach(([left, right, dist], idx) => {
    nodes.set(labels.length + idx, {
      name: `d=${Number(dist).toFixed(3)}`,
      value: Number(dist),
      children: [nodes.get(left), nodes.get(right)].filter(Boolean),
    });
  });
  const root = nodes.get(labels.length + linkages.length - 1);
  return { name: '合并树', children: root ? root.children : [] };
}

/** 兼容根节点直接传入或 { tree: root } 包装形式。 */
function treeRoot(data) {
  if (!data || typeof data !== 'object') return { name: '空树', children: [] };
  return data.tree && typeof data.tree === 'object' ? data.tree : data;
}

function countLeaves(node) {
  if (!node || typeof node !== 'object') return 0;
  const children = Array.isArray(node.children) ? node.children : [];
  if (!children.length) return 1;
  return children.reduce((sum, child) => sum + countLeaves(child), 0);
}

/** 将树扁平化为可导出的数据表行。 */
function flattenTree(root) {
  const rows = [];
  const walk = (node, depth, path) => {
    const children = Array.isArray(node.children) ? node.children : [];
    const label = String(node.name || '').replace(/\n/g, ' | ');
    rows.push([depth, path || ' root', label, children.length ? '内部节点' : '叶节点', node.value ?? '']);
    children.forEach((child, idx) => walk(child, depth + 1, path ? `${path} > ${idx + 1}` : `${idx + 1}`));
  };
  walk(root, 0, '');
  return rows;
}

function treeOption(data) {
  const dark = isDark();
  const root = treeRoot(data);
  return {
    ...baseOption(),
    legend: { show: false },
    tooltip: { ...baseOption().tooltip, trigger: 'item', triggerOn: 'mousemove' },
    series: [{
      type: 'tree',
      data: [root],
      left: '2%', right: '26%', top: '6%', bottom: '6%',
      orient: 'LR',
      layout: 'orthogonal',
      symbol: 'circle',
      symbolSize: 7,
      initialTreeDepth: -1,
      expandAndCollapse: false,
      label: {
        position: 'right', verticalAlign: 'middle', align: 'left',
        fontSize: 10, lineHeight: 14, color: dark ? '#CBD5E1' : '#334155',
        formatter: (p) => p.data.name || '',
      },
      leaves: { label: { position: 'right', verticalAlign: 'middle', align: 'left' } },
      lineStyle: { color: dark ? '#64748B' : '#94A3B8', width: 1.5, curveness: 0.5 },
      itemStyle: { color: (p) => (p.data.children?.length ? '#2563EB' : '#16A34A') },
      emphasis: { focus: 'descendant' },
    }],
  };
}

function networkOption(data) {
  return {
    ...baseOption(),
    series: [{
      type: 'graph', layout: 'force', roam: true,
      data: data.nodes || [], links: data.links || [],
      label: { show: true, position: 'right' },
      force: { repulsion: 120, edgeLength: 80 },
    }],
  };
}

function buildMetricCards(items) {
  const box = document.createElement('div');
  box.className = 'metric-grid';
  items.forEach((item) => {
    const el = document.createElement('div');
    el.className = 'metric-item';
    el.innerHTML = `
      <div class="small muted">${esc(item.label)}</div>
      <div class="metric-value">${esc(String(item.value))}</div>
      ${item.hint ? `<div class="metric-hint">${esc(item.hint)}</div>` : ''}
    `;
    box.appendChild(el);
  });
  return box;
}

function buildDataTable(figure) {
  const data = figure.data || {};
  let columns = data.columns || [];
  let rows = data.rows || [];
  if (!columns.length) {
    if (data.tree || (data.name && Array.isArray(data.children))) {
      columns = ['层级', '路径', '节点内容', '类型', '样本数'];
      rows = flattenTree(treeRoot(data));
    } else if (data.values) {
      columns = [figure.xLabel || 'X', figure.yLabel || 'Y', '值'];
      rows = data.values;
    } else if (data.series) {
      columns = ['序号', ...data.series.map((s) => s.name)];
      const len = Math.max(0, ...data.series.map((s) => (s.y || s.data || []).length));
      rows = Array.from({ length: Math.min(len, 100) }, (_, i) => [
        i + 1, ...data.series.map((s) => (s.y || s.data || [])[i] ?? ''),
      ]);
    } else if (data.items) {
      columns = ['指标', '数值', '说明'];
      rows = data.items.map((it) => [it.label, it.value, it.hint || '']);
    }
  }
  const wrap = document.createElement('div');
  wrap.className = 'table-wrap table-scroll';
  wrap.innerHTML = `
    <table class="data-table">
      <thead><tr>${columns.map((c) => `<th>${esc(String(c))}</th>`).join('')}</tr></thead>
      <tbody>${rows.slice(0, 100).map((r) => `<tr>${r.map((v) => `<td>${esc(String(v ?? ''))}</td>`).join('')}</tr>`).join('')}</tbody>
    </table>
  `;
  return wrap;
}

/** 导出图表 PNG。 */
function exportPng(figureId) {
  const chart = instances.get(figureId);
  if (!chart) return;
  const url = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#FFFFFF' });
  const a = document.createElement('a');
  a.href = url;
  a.download = `${figureId}.png`;
  a.click();
}

/** 导出 figure 数据为 CSV（含 BOM，Excel 中文不乱码）。 */
function exportCsv(figure) {
  const d = figure.data || {};
  let cols = [];
  let rows = [];
  if (d.columns && d.rows) {
    cols = d.columns; rows = d.rows;
  } else if (d.tree || (d.name && Array.isArray(d.children))) {
    cols = ['层级', '路径', '节点内容', '类型', '样本数']; rows = flattenTree(treeRoot(d));
  } else if (d.values) {
    cols = ['x', 'y', 'value']; rows = d.values;
  } else if (d.series) {
    cols = ['类别', ...d.series.map((s) => s.name)];
    const len = Math.max(0, ...d.series.map((s) => (s.y || s.data || []).length));
    rows = Array.from({ length: len }, (_, i) => [
      i + 1, ...d.series.map((s) => (s.y || s.data || [])[i] ?? ''),
    ]);
  } else if (d.items) {
    cols = ['指标', '数值', '说明']; rows = d.items.map((i) => [i.label, i.value, i.hint || '']);
  }
  if (!cols.length) return;
  const csv = '\uFEFF' + [cols, ...rows]
    .map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `${figure.id}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

export function escapeHtml(s) { return esc(s); }
function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[c]);
}
