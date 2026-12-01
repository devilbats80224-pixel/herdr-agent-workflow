export type Hit = { source: string; page?: number; start_line: number; end_line: number; quote: string };

function requireElement<T extends HTMLElement>(id: string, shape: { new(): T }): T {
  const value = document.getElementById(id);
  if (!(value instanceof shape)) throw new Error('Workbench control missing: ' + id);
  return value;
}
function object(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function positiveInt(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value > 0;
}
function hitsFrom(value: unknown): Hit[] {
  if (!object(value) || !Array.isArray(value.hits)) throw new Error('invalid_response');
  return value.hits.map((hit: unknown): Hit => {
    if (!object(hit) || typeof hit.source !== 'string' || !hit.source.trim()
       || typeof hit.quote !== 'string' || !hit.quote.trim() || !positiveInt(hit.start_line)
       || !positiveInt(hit.end_line) || hit.end_line < hit.start_line
       || (hit.page !== undefined && !positiveInt(hit.page))) throw new Error('invalid_response');
    const result = {source: hit.source, quote: hit.quote, start_line: hit.start_line, end_line: hit.end_line};
    return hit.page === undefined ? result : {...result, page: hit.page};
  });
}

const file = requireElement('file', HTMLInputElement);
const query = requireElement('query', HTMLInputElement);
const upload = requireElement('upload', HTMLFormElement);
const search = requireElement('search', HTMLFormElement);
const uploadSubmit = requireElement('upload-submit', HTMLButtonElement);
const searchSubmit = requireElement('search-submit', HTMLButtonElement);
const uploadStatus = requireElement('upload-status', HTMLParagraphElement);
const searchStatus = requireElement('search-status', HTMLParagraphElement);
const citations = requireElement('citations', HTMLOListElement);
const uploadErrors = new Map([
  ['duplicate_name', '已有同名文件，不會覆寫。'], ['unsupported_file', '不支援此文件格式。'],
  ['file_over_5mb', '檔案超過 5 MB。'], ['ocr_required', 'PDF 有頁面沒有文字層，請先 OCR。'],
  ['empty_or_too_large', '檔案為空或太大。'], ['library_full', '工作區已滿。']
]);

upload.addEventListener('submit', async event => {
  event.preventDefault();
  if (uploadSubmit.disabled || searchSubmit.disabled) return;
  const selected = file.files?.[0];
  citations.replaceChildren();
  searchStatus.textContent = '';
  if (!selected || selected.size === 0) {
    uploadStatus.textContent = '請選擇非空白文件。';
    return;
  }
  uploadSubmit.disabled = true;
  searchSubmit.disabled = true;
  uploadStatus.textContent = '建立索引中…';
  try {
    const response = await fetch('/knowledge/files', {
      method: 'POST', headers: {'X-Demo-Local': '1', 'X-Demo-Filename': encodeURIComponent(selected.name)}, body: selected
    });
    const result: unknown = await response.json();
    if (response.ok && object(result) && result.name === selected.name && result.status === 'indexed' && positiveInt(result.chunks)) {
      uploadStatus.textContent = `已建立索引：${selected.name}（${result.chunks} 段）`;
    } else {
      const code = object(result) && typeof result.detail === 'string' ? result.detail : '';
      uploadStatus.textContent = uploadErrors.get(code) ?? '無法建立索引，請重新確認檔案。';
    }
  } catch {
    uploadStatus.textContent = '連線失敗，未確認索引結果。';
  } finally {
    uploadSubmit.disabled = false;
    searchSubmit.disabled = false;
  }
});

query.addEventListener('input', () => {
  citations.replaceChildren();
  searchStatus.textContent = '';
});

search.addEventListener('submit', async event => {
  event.preventDefault();
  if (searchSubmit.disabled || uploadSubmit.disabled) return;
  citations.replaceChildren();
  const value = query.value.trim();
  if (!value || value.length > 250) {
    searchStatus.textContent = '請輸入 1 到 250 個字。';
    return;
  }
  searchSubmit.disabled = true;
  uploadSubmit.disabled = true;
  query.disabled = true;
  searchStatus.textContent = '查詢中…';
  try {
    const response = await fetch('/typed-workbench/search?' + new URLSearchParams({q: value}), {cache: 'no-store'});
    if (!response.ok) throw new Error('http_error');
    const payload: unknown = await response.json();
    const hits = hitsFrom(payload);
    const items = hits.map(hit => {
      const item = document.createElement('li');
      item.className = 'citation';
      const heading = document.createElement('strong');
      heading.textContent = hit.source + (hit.page === undefined ? '' : ` · 第 ${hit.page} 頁`) + ` · 文字第 ${hit.start_line}–${hit.end_line} 行`;
      const snippet = document.createElement('p');
      snippet.textContent = hit.quote;
      item.append(heading, snippet);
      return item;
    });
    citations.append(...items);
    searchStatus.textContent = items.length ? '找到可引用片段' : '查無可引用資料';
  } catch {
    searchStatus.textContent = '查詢失敗，沒有可確認的引用。請重試。';
  } finally {
    query.disabled = false;
    searchSubmit.disabled = false;
    uploadSubmit.disabled = false;
  }
});
