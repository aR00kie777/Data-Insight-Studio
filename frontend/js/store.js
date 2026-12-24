/**
 * 全局状态（对应设计方案 6.2 Zustand store 的原生实现）。
 * 单步骤路由下保存 5 步向导状态，避免跳转丢失数据。
 */

const STORAGE_KEY = 'dis_history_v1';

export const STEPS = ['上传数据', '数据预览', '选择方法', '参数配置', '结果可视化'];

export const state = {
  view: 'workbench',       // workbench | wizard | history | docs
  step: 1,                 // 1..5
  dataset: null,           // { fileId, fileName, rows, cols, columns, preview, missing }
  selectedMethod: null,    // method id
  params: {},              // 当前方法的参数
  result: null,            // 分析结果
  running: false,
  error: null,
  methods: [],             // 从 /api/methods 加载的方法元数据
  history: loadHistory(),
};

const listeners = new Set();

/** 订阅状态变化，返回取消订阅函数。 */
export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** 更新状态并触发重渲染。 */
export function setState(patch) {
  Object.assign(state, patch);
  listeners.forEach((fn) => fn(state));
}

export function setStep(step) {
  setState({ step, error: null });
}

export function setDataset(dataset) {
  setState({
    dataset,
    step: 2,
    selectedMethod: null,
    params: {},
    result: null,
    error: null,
  });
}

export function setColumnType(name, type) {
  if (!state.dataset) return;
  setState({
    dataset: {
      ...state.dataset,
      columns: state.dataset.columns.map((c) => (c.name === name ? { ...c, type } : c)),
    },
    result: null,
  });
}

export function setMethod(id, defaultParams = {}) {
  setState({ selectedMethod: id, params: { ...defaultParams }, result: null, error: null });
}

export function setParam(key, value) {
  setState({ params: { ...state.params, [key]: value } });
}

export function resetWizard() {
  setState({
    view: 'workbench',
    step: 1,
    dataset: null,
    selectedMethod: null,
    params: {},
    result: null,
    running: false,
    error: null,
  });
}

function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
  } catch {
    return [];
  }
}

/** 把一次成功的分析写入历史记录（本地持久化）。 */
export function pushHistory(entry) {
  const list = [
    {
      taskId: entry.taskId,
      fileName: state.dataset?.fileName || '-',
      fileId: entry.fileId,
      method: entry.method,
      methodName: entry.methodName,
      columns: state.dataset?.columns || [],
      params: state.params,
      elapsed: entry.elapsed,
      timestamp: new Date().toISOString(),
      result: entry.result,
    },
    ...state.history,
  ].slice(0, 30);
  state.history = list;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  } catch {
    // 存储超限时忽略，不影响主流程
  }
}

export function toast(message, isError = false) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = message;
  el.className = `toast show${isError ? ' error' : ''}`;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => { el.className = 'toast'; }, 2800);
}
