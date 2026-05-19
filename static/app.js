document.addEventListener('DOMContentLoaded', () => {

// ── DOM refs ──
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const fileListEmpty = document.getElementById('fileListEmpty');
const reportContainer = document.getElementById('reportContainer');
const statusText = document.getElementById('statusText');
const btnPrint = document.getElementById('btnPrint');
const btnDocx = document.getElementById('btnDocx');
const ruleList = document.getElementById('ruleList');
const ruleModal = document.getElementById('ruleModal');
const btnAddRule = document.getElementById('btnAddRule');
const btnCloseModal = document.getElementById('btnCloseModal');
const btnCancelRule = document.getElementById('btnCancelRule');
const btnSaveRule = document.getElementById('btnSaveRule');
const btnDeleteRule = document.getElementById('btnDeleteRule');
const btnImport = document.getElementById('btnImport');
const btnExport = document.getElementById('btnExport');
const importFileInput = document.getElementById('importFileInput');

let currentReportId = null;
const reportsCache = {};

// ── Drag & Drop ──
if (dropZone && fileInput) {
  dropZone.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => {
    if (fileInput.files.length) uploadFile(fileInput.files[0]);
  });
  dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
  dropZone.addEventListener('drop', e => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files.length) uploadFile(e.dataTransfer.files[0]);
  });
}

// ── Upload ──
async function uploadFile(file) {
  const ext = file.name.split('.').pop().toLowerCase();
  if (!['pdf', 'docx', 'doc'].includes(ext)) {
    showError('仅支持 PDF / DOCX / DOC 格式文件');
    return;
  }

  setStatus('uploading', '正在解析文件...');
  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: '服务器错误' }));
      throw new Error(err.detail || '上传失败');
    }
    const data = await res.json();
    reportsCache[data.report_id] = data;
    addFileItem(data);
    loadReport(data.report_id);
    setStatus('done', `分析完成 · ${data.risk_count} 条风险`);
  } catch (err) {
    showError('解析失败: ' + err.message);
    setStatus('error', '解析失败');
  }
}

function showError(msg) {
  alert(msg);
}

// ── File List ──
function addFileItem(data) {
  const empty = document.getElementById('fileListEmpty');
  if (empty && empty.parentNode) empty.remove();

  const el = document.createElement('div');
  el.className = 'file-item';
  el.dataset.rid = data.report_id;
  const highCount = data.high || 0;
  const badgeClass = highCount > 0 ? 'risk-high' : '';
  const badge = highCount > 0 ? highCount + '高风险' : data.risk_count + '风险';
  el.innerHTML = '<span class="file-icon">P</span><span class="file-name">' + escHtml(data.filename) + '</span><span class="file-badge ' + badgeClass + '">' + badge + '</span>';
  el.addEventListener('click', () => {
    document.querySelectorAll('.file-item').forEach(i => i.classList.remove('active'));
    el.classList.add('active');
    loadReport(data.report_id);
  });
  if (fileList) fileList.appendChild(el);
  document.querySelectorAll('.file-item').forEach(i => i.classList.remove('active'));
  el.classList.add('active');
}

// ── Report ──
async function loadReport(reportId) {
  currentReportId = reportId;
  if (btnPrint) btnPrint.disabled = false;
  if (btnDocx) btnDocx.disabled = false;

  try {
    const res = await fetch('/api/report/' + reportId);
    if (!res.ok) throw new Error('报告加载失败');
    const html = await res.text();

    // Use blob URL for better compatibility than srcdoc
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);

    const iframe = document.createElement('iframe');
    iframe.style.cssText = 'width:100%;height:100%;border:none;display:block;';
    iframe.src = url;
    iframe.onload = () => URL.revokeObjectURL(url);

    if (reportContainer) {
      reportContainer.innerHTML = '';
      reportContainer.appendChild(iframe);
    }
  } catch (err) {
    if (reportContainer) {
      reportContainer.innerHTML = '<div class="welcome"><p style="color:#dc2626;">报告加载失败: ' + escHtml(err.message) + '</p></div>';
    }
  }
}

if (btnPrint) {
  btnPrint.addEventListener('click', () => {
    if (!currentReportId) return;
    const w = window.open('', '_blank', 'width=900,height=700');
    if (!w) { alert('请允许弹出窗口以导出报告'); return; }
    w.document.write('<p style="padding:40px;font-size:16px;font-family:sans-serif;">正在加载报告...</p>');
    fetch('/api/report/' + currentReportId)
      .then(r => r.text())
      .then(html => { w.document.write(html); w.document.close(); setTimeout(() => w.print(), 400); })
      .catch(() => { w.document.write('<p>加载失败</p>'); w.document.close(); });
  });
}

if (btnDocx) {
  btnDocx.addEventListener('click', () => {
    if (!currentReportId) return;
    const a = document.createElement('a');
    a.href = '/api/report/' + currentReportId + '/docx';
    a.download = '';
    a.click();
  });
}

// ── Status ──
function setStatus(type, text) {
  if (!statusText) return;
  statusText.className = 'status-' + type;
  statusText.textContent = text;
}

// ── Rules CRUD ──
async function loadRules() {
  try {
    const res = await fetch('/api/rules');
    const data = await res.json();
    const list = data.rules || data;
    renderRuleList(Array.isArray(list) ? list : []);
  } catch (err) {
    if (ruleList) ruleList.innerHTML = '<div style="text-align:center;color:#dc2626;padding:20px;font-size:13px;">规则加载失败</div>';
  }
}

function renderRuleList(rules) {
  if (!ruleList) return;
  ruleList.innerHTML = '';
  if (!rules.length) {
    ruleList.innerHTML = '<div style="text-align:center;color:#d1d5db;padding:20px;font-size:13px;">暂无规则</div>';
    return;
  }
  rules.forEach(r => {
    const el = document.createElement('div');
    el.className = 'rule-item' + (r.enabled === false ? ' disabled' : '');
    el.innerHTML = '<span class="rule-sev sev-' + r.severity + '"></span><span class="rule-name">' + escHtml(r.name) + '</span>';
    el.addEventListener('click', () => openRuleModal(r));
    ruleList.appendChild(el);
  });
}

if (btnAddRule) btnAddRule.addEventListener('click', () => openRuleModal(null));

function openRuleModal(rule) {
  const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
  document.getElementById('modalTitle').textContent = rule ? '编辑规则' : '新增规则';
  set('ruleId', rule ? rule.id : '');
  set('ruleName', rule ? rule.name : '');
  set('ruleCategory', rule ? rule.category : '其他');
  set('ruleSeverity', rule ? rule.severity : 'medium');
  set('ruleKeywords', rule ? (rule.keywords || []).join('\n') : '');
  set('rulePatterns', rule ? (rule.patterns || []).join('\n') : '');
  set('ruleDesc', rule ? (rule.description || '') : '');
  set('ruleSuggestion', rule ? (rule.suggestion || '') : '');
  const chk = document.getElementById('ruleEnabled');
  if (chk) chk.checked = rule ? rule.enabled !== false : true;
  const delBtn = document.getElementById('btnDeleteRule');
  if (delBtn) delBtn.style.display = rule ? '' : 'none';
  if (ruleModal) ruleModal.classList.add('visible');
}

function closeRuleModal() {
  if (ruleModal) ruleModal.classList.remove('visible');
}

if (btnCloseModal) btnCloseModal.addEventListener('click', closeRuleModal);
if (btnCancelRule) btnCancelRule.addEventListener('click', closeRuleModal);
if (ruleModal) {
  ruleModal.addEventListener('click', e => {
    if (e.target === ruleModal) closeRuleModal();
  });
}

if (btnSaveRule) {
  btnSaveRule.addEventListener('click', async () => {
    const get = (id) => { const el = document.getElementById(id); return el ? el.value : ''; };
    const id = get('ruleId');
    const rule = {
      name: get('ruleName').trim(),
      category: get('ruleCategory'),
      severity: get('ruleSeverity'),
      keywords: get('ruleKeywords').split('\n').map(s => s.trim()).filter(Boolean),
      patterns: get('rulePatterns').split('\n').map(s => s.trim()).filter(Boolean),
      description: get('ruleDesc').trim(),
      suggestion: get('ruleSuggestion').trim(),
      enabled: document.getElementById('ruleEnabled')?.checked ?? true,
    };

    if (!rule.name) { alert('请输入规则名称'); return; }

    try {
      const url = id ? '/api/rules/' + id : '/api/rules';
      const method = id ? 'PUT' : 'POST';
      const res = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(rule) });
      if (!res.ok) { const err = await res.json(); throw new Error(err.detail); }
      closeRuleModal();
      loadRules();
    } catch (err) {
      alert('保存失败: ' + err.message);
    }
  });
}

if (btnDeleteRule) {
  btnDeleteRule.addEventListener('click', async () => {
    const id = document.getElementById('ruleId')?.value;
    if (!id) return;
    if (!confirm('确定要删除此规则吗？')) return;
    await fetch('/api/rules/' + id, { method: 'DELETE' });
    closeRuleModal();
    loadRules();
  });
}

// ── Import / Export ──
if (btnImport) btnImport.addEventListener('click', () => importFileInput?.click());
if (importFileInput) {
  importFileInput.addEventListener('change', async () => {
    const file = importFileInput.files[0];
    if (!file) return;
    try {
      const text = await file.text();
      const data = JSON.parse(text);
      const rules = data.rules || data;
      if (!Array.isArray(rules)) throw new Error('格式错误');
      await fetch('/api/rules/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rules }),
      });
      loadRules();
    } catch (err) {
      alert('导入失败: 请确保文件为有效的规则 JSON');
    }
    importFileInput.value = '';
  });
}

if (btnExport) {
  btnExport.addEventListener('click', async () => {
    try {
      const res = await fetch('/api/rules/export');
      const rules = await res.json();
      const blob = new Blob([JSON.stringify(rules, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'rules_backup.json';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      alert('导出失败');
    }
  });
}

// ── Helpers ──
function escHtml(s) {
  const el = document.createElement('span');
  el.textContent = s || '';
  return el.innerHTML;
}

// ── Init ──
loadRules();

}); // DOMContentLoaded
