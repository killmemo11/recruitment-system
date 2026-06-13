/**
 * RecruitFlow — UI Components
 * Toast, Modal, Stage badges, XSS escape — shared across all pages.
 */

// ── XSS Escape ──────────────────────────────────────────────
function esc(str) {
  const d = document.createElement('div');
  d.appendChild(document.createTextNode(str ?? ''));
  return d.innerHTML;
}

// ── Toast ──────────────────────────────────────────────────
function showToast(msg, type='info') {
  let ct = document.getElementById('toast-container');
  if (!ct) {
    ct = document.createElement('div');
    ct.id = 'toast-container';
    ct.style.cssText = 'position:fixed;bottom:22px;right:22px;display:flex;flex-direction:column;gap:8px;z-index:9999';
    document.body.appendChild(ct);
  }
  if (!document.getElementById('rf-toast-style')) {
    const s = document.createElement('style');
    s.id = 'rf-toast-style';
    s.textContent = '@keyframes rfIn{from{transform:translateX(60px);opacity:0}to{transform:none;opacity:1}}';
    document.head.appendChild(s);
  }
  const colors = {success:'#2ec97e',info:'#4f8ef7',warning:'#f5a623',error:'#f05252'};
  const t = document.createElement('div');
  t.style.cssText = `background:#232838;border:1px solid #333848;
    border-left:3px solid ${colors[type]||colors.info};
    border-radius:8px;padding:12px 16px;font-size:13px;color:#e8eaf0;
    font-family:'DM Sans',sans-serif;box-shadow:0 4px 20px rgba(0,0,0,.4);
    max-width:320px;animation:rfIn .2s ease`;
  t.textContent = msg;
  ct.appendChild(t);
  setTimeout(() => {
    t.style.transition='opacity .3s'; t.style.opacity='0';
    setTimeout(() => t.remove(), 300);
  }, 3200);
}

// ── Modal ──────────────────────────────────────────────────
function openModal() {
  document.getElementById('modal-overlay').classList.add('open');
}
function closeModalDirect() {
  document.getElementById('modal-overlay').classList.remove('open');
}
function closeModal(e) {
  if (e.target === document.getElementById('modal-overlay')) closeModalDirect();
}
function setModal(title, bodyHtml, footerHtml='') {
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML    = bodyHtml;
  document.getElementById('modal-footer').innerHTML  = footerHtml;
  openModal();
}

// ── Stage badge ────────────────────────────────────────────
function stageBadge(stage) {
  const labels = {
    applied:'Applied', screening:'Screening', phone:'Phone Int.',
    first:'1st Interview', second:'2nd Interview', third:'3rd Interview',
    offer:'Offer Sent', rejected:'Rejected'
  };
  return `<span class="stage-badge ${stage}">${labels[stage]||stage}</span>`;
}

// ── Tab switcher ───────────────────────────────────────────
function switchTab(el, id) {
  const container = el.closest('.modal-body') || el.closest('.tab-container') || document;
  container.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
  container.querySelectorAll('[id^="tab-"]').forEach(t => t.style.display='none');
  const target = document.getElementById(id);
  if (target) target.style.display='';
}

// ── Score bar ──────────────────────────────────────────────
function scoreBar(pct, color='var(--accent)') {
  return `<div style="display:flex;align-items:center;gap:8px">
    <div style="flex:1;height:6px;background:var(--border);border-radius:3px;overflow:hidden">
      <div style="width:${pct}%;height:100%;background:${color};border-radius:3px"></div>
    </div>
    <span style="font-size:11px;font-family:var(--mono);color:var(--text2);width:30px;text-align:right">${pct}%</span>
  </div>`;
}
