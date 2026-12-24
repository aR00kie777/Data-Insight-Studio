/**
 * 后端 API 封装（对应设计方案 6.7 与第七章接口契约）。
 */

async function request(url, options = {}) {
  const res = await fetch(url, options);
  let body = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    const err = new Error(body?.detail || `请求失败 (${res.status})`);
    err.hint = body?.hint || null;
    err.errorType = body?.error_type || 'unknown';
    throw err;
  }
  return body;
}

/** 获取方法元数据列表。 */
export async function fetchMethods() {
  return request('/api/methods');
}

/** 上传数据文件。 */
export async function uploadDataset(file, onProgress) {
  const form = new FormData();
  form.append('file', file);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/upload');
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) onProgress(e.loaded / e.total);
    };
    xhr.onload = () => {
      let body = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* ignore */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else {
        const err = new Error(body?.detail || '上传失败');
        err.hint = body?.hint || null;
        reject(err);
      }
    };
    xhr.onerror = () => reject(new Error('网络错误，上传失败'));
    xhr.send(form);
  });
}

/** 获取示例数据集清单（来自后端 examples 目录）。 */
export async function fetchDemos() {
  return request('/api/demos');
}

/** 加载示例数据集。 */
export async function uploadDemo(name) {
  return request(`/api/upload_demo?name=${encodeURIComponent(name)}`, { method: 'POST' });
}

/** 执行分析。 */
export async function runAnalysis(payload, signal) {
  return request('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  });
}
