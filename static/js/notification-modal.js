/* Unified Notification Modal — handles all channels and template types */

const NOTIF_TYPES = {
  interview: { label: '🗓️ Interview', templates: [] },
  test: { label: '📝 Technical Test', templates: [] },
  offer: { label: '📄 Job Offer', templates: [] },
  rejection: { label: '❌ Rejection', templates: [] },
  whatsapp: { label: '📱 WhatsApp', templates: [] },
  sms: { label: '💬 SMS', templates: [] },
  custom: { label: '💬 Custom', templates: [] }
};

let _notifModalCandidateId = null;
let _notifModalCandidates = [];
let _dbTemplates = []; // also referenced by dashboard.js bulk notification

async function openNotificationModal(candidateId, candidatesList, initialType) {
  _notifModalCandidateId = candidateId;
  _notifModalCandidates = candidatesList || window.candidates || [];
  const c = _notifModalCandidates.find(x => x.id === candidateId);
  const title = c ? `📨 Send to ${esc(c.name)}` : '📨 New Notification';

  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = renderNotifModalForm(c);
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="submitNotifForm()">📨 Send Now</button>`;
  openModal();

  // Load templates from DB
  try {
    const res = await fetch('/api/templates', { credentials: 'include' });
    const j = await res.json();
    _dbTemplates = j.success ? (j.data || []) : [];
    // Categorize templates by key prefix into NOTIF_TYPES
    _dbTemplates.forEach(t => {
      if (['phone','first','second','third'].includes(t.key)) NOTIF_TYPES.interview.templates.push(t.key);
      else if (t.key === 'test') NOTIF_TYPES.test.templates.push(t.key);
      else if (t.key === 'offer') NOTIF_TYPES.offer.templates.push(t.key);
      else if (t.key === 'reject') NOTIF_TYPES.rejection.templates.push(t.key);
      else if (t.key.startsWith('wa_')) NOTIF_TYPES.whatsapp.templates.push(t.key);
      else if (t.key.startsWith('sms_')) NOTIF_TYPES.sms.templates.push(t.key);
    });
  } catch(e) { _dbTemplates = []; }

  selectNotifType(initialType || (c ? 'interview' : 'custom'));
  if (c) fillNotifTemplate();
}

function renderNotifModalForm(c) {
  return `
  <div class="form-row">
    <div class="form-group"><label>Type</label>
      <select id="nm-type" onchange="selectNotifType()">
        ${Object.entries(NOTIF_TYPES).map(([k,v]) => `<option value="${k}">${v.label}</option>`).join('')}
      </select>
    </div>
    <div class="form-group"><label>Channel</label>
      <select id="nm-channel"><option value="email">📧 Email</option><option value="sms">💬 SMS</option><option value="whatsapp">📱 WhatsApp</option></select>
    </div>
  </div>

  <div class="form-row">
    <div class="form-group"><label>Template</label>
      <select id="nm-template" onchange="fillNotifTemplate()">
        <option value="">-- Custom message --</option>
      </select>
      <div style="font-size:11px;color:var(--text3);margin-top:4px">
        <a href="/email-templates.html" target="_blank" style="color:var(--accent)">✏️ Manage templates</a>
      </div>
    </div>
  </div>

  <div id="nm-interview-fields" class="notif-type-fields" style="display:none">
    <div class="form-row">
      <div class="form-group"><label>Interview Stage</label>
        <select id="nm-stage">
          ${window.STAGES ? STAGES.map(s => `<option value="${s.id}" ${c && c.stage===s.id?'selected':''}>${s.name}</option>`).join('') : ''}
        </select>
      </div>
      <div class="form-group"><label>Type</label>
        <select id="nm-interview-type">
          <option value="online">🌐 Online</option>
          <option value="offline">🏢 In-person</option>
        </select>
      </div>
    </div>
    <div class="form-row">
      <div class="form-group"><label>Date *</label><input type="date" id="nm-date" min="${new Date().toISOString().split('T')[0]}"/></div>
      <div class="form-group"><label>Time *</label><input type="time" id="nm-time"/></div>
      <div class="form-group"><label>Duration (min)</label><input type="number" id="nm-duration" value="60" min="15" max="480"/></div>
    </div>
    <div class="form-group"><label>Meeting Link</label><input id="nm-meeting-link" placeholder="https://meet.jit.si/..."/></div>
    <div class="form-group"><label>Address (in-person)</label><input id="nm-address" placeholder="Office address"/></div>
    <div class="form-group"><label>Dress Code</label><input id="nm-dress-code" placeholder="Formal suit"/></div>
    <div class="form-group"><label>Notes</label><textarea id="nm-notes" rows="2" placeholder="Additional info"></textarea></div>
  </div>

  <div id="nm-test-fields" class="notif-type-fields" style="display:none">
    <div class="form-row">
      <div class="form-group"><label>Test Link</label><input id="nm-test-link" placeholder="https://test.ege.com.eg/assess/..."/></div>
      <div class="form-group"><label>Duration</label><input id="nm-test-duration" value="60 minutes"/></div>
    </div>
  </div>

  <div id="nm-offer-fields" class="notif-type-fields" style="display:none">
    <div class="form-row">
      <div class="form-group"><label>Salary (EGP)</label><input id="nm-salary" placeholder="25,000"/></div>
      <div class="form-group"><label>Department</label><input id="nm-dept" value="${esc(c?.department||'')}"/></div>
    </div>
  </div>

  <div style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border)">
    <div class="form-group"><label>Subject</label><input id="nm-subject"/></div>
    <div class="form-group"><label>Message</label><textarea id="nm-body" rows="6"></textarea></div>

    <details style="margin-top:8px;font-size:12px">
      <summary style="cursor:pointer;color:var(--accent);font-weight:600">⚙ Template Variables</summary>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px;padding:10px;background:var(--surface2);border-radius:var(--r-sm)">
        <div class="form-group"><label>📅 Date</label><input id="nm-var-date" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>⏰ Time</label><input id="nm-var-time" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>📍 Location</label><input id="nm-var-location" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>👤 Interviewer</label><input id="nm-var-interviewer" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>📞 Phone</label><input id="nm-var-phone" value="${esc(c?.phone||'')}" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>🔗 Test Link</label><input id="nm-var-test-link" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>💰 Salary</label><input id="nm-var-salary" oninput="applyNotifVars()"/></div>
        <div class="form-group"><label>🏢 Department</label><input id="nm-var-dept" value="${esc(c?.department||'')}" oninput="applyNotifVars()"/></div>
      </div>
    </details>
  </div>

  <div style="margin-top:12px;display:flex;gap:10px">
    <label class="radio-card" style="flex:1;padding:12px;border:2px solid var(--accent);border-radius:var(--r-sm);cursor:pointer;text-align:center;background:var(--surface2)" onclick="selectNotifMode('draft')">
      <input type="radio" name="nm-mode" value="draft" checked style="display:none"/>
      <div style="font-size:20px;margin-bottom:4px">📝</div>
      <div style="font-size:13px;font-weight:600">Draft</div>
      <div style="font-size:11px;color:var(--text3)">Review in Notifications</div>
    </label>
    <label class="radio-card" style="flex:1;padding:12px;border:2px solid var(--border2);border-radius:var(--r-sm);cursor:pointer;text-align:center" onclick="selectNotifMode('send')" id="nm-mode-send">
      <input type="radio" name="nm-mode" value="send" style="display:none"/>
      <div style="font-size:20px;margin-bottom:4px">📨</div>
      <div style="font-size:13px;font-weight:600">Send Now</div>
      <div style="font-size:11px;color:var(--text3)">Deliver immediately</div>
    </label>
  </div>`;
}

let _notifMode = 'draft';

function selectNotifMode(mode) {
  _notifMode = mode;
  document.querySelectorAll('.radio-card').forEach(el => el.style.borderColor = 'var(--border2)');
  const sel = mode === 'draft' ? document.querySelector('.radio-card') : document.getElementById('nm-mode-send');
  if (sel) sel.style.borderColor = 'var(--accent)';
}

function selectNotifType() {
  const type = document.getElementById('nm-type').value;
  const tpl  = document.getElementById('nm-template');
  tpl.innerHTML = '<option value="">-- Custom message --</option>';
  const allowed = NOTIF_TYPES[type]?.templates || [];
  if (_dbTemplates && _dbTemplates.length) {
    allowed.forEach(k => {
      const t = _dbTemplates.find(dt => dt.key === k);
      if (t) {
        tpl.innerHTML += `<option value="${t.key}">${t.subject}</option>`;
      }
    });
  }
  document.querySelectorAll('.notif-type-fields').forEach(el => el.style.display = 'none');
  const fields = document.getElementById('nm-' + type + '-fields');
  if (fields) fields.style.display = 'block';
  fillNotifTemplate();
}

function fillNotifTemplate() {
  const c = _notifModalCandidates.find(x => x.id === _notifModalCandidateId);
  const t = document.getElementById('nm-template').value;
  const tpl = _dbTemplates.find(dt => dt.key === t);
  if (t && tpl) {
    const vals = makeNotifFields(c);
    mergeVarFields(vals);
    document.getElementById('nm-subject').value = fillTemplate(tpl.subject, vals);
    document.getElementById('nm-body').value    = fillTemplate(tpl.body, vals);
  } else {
    document.getElementById('nm-subject').value = '';
    document.getElementById('nm-body').value    = '';
  }
}

function mergeVarFields(vals) {
  ['date','time','location','interviewer','phone','test-link','salary','dept'].forEach(k => {
    const el = document.getElementById('nm-var-' + k);
    const vk = k === 'test-link' ? 'test_link' : k === 'dept' ? 'department' : k;
    if (el && el.value) vals[vk] = el.value;
  });
}

function applyNotifVars() {
  const c = _notifModalCandidates.find(x => x.id === _notifModalCandidateId);
  const vals = makeNotifFields(c);
  mergeVarFields(vals);
  document.getElementById('nm-subject').value = fillTemplate(document.getElementById('nm-subject').value, vals);
  document.getElementById('nm-body').value    = fillTemplate(document.getElementById('nm-body').value, vals);
}

async function submitNotifForm() {
  const c = _notifModalCandidates.find(x => x.id === _notifModalCandidateId);
  const type = document.getElementById('nm-type').value;
  const channel = document.getElementById('nm-channel').value;
  const templateKey = document.getElementById('nm-template').value;
  let title = document.getElementById('nm-subject').value;
  let body  = document.getElementById('nm-body').value;

  const vals = makeNotifFields(c);
  mergeVarFields(vals);
  title = fillTemplate(title, vals);
  body  = fillTemplate(body, vals);

  const payload = {
    type, candidate_id: _notifModalCandidateId, channel,
    template_key: templateKey, variables: vals,
    mode: _notifMode,
    title, body,
    stage: document.getElementById('nm-stage')?.value || c?.stage,
    interview_type: document.getElementById('nm-interview-type')?.value,
    date: document.getElementById('nm-date')?.value,
    time: document.getElementById('nm-time')?.value,
    duration: document.getElementById('nm-duration')?.value,
    meeting_link: document.getElementById('nm-meeting-link')?.value,
    address: document.getElementById('nm-address')?.value,
    dress_code: document.getElementById('nm-dress-code')?.value,
    notes: document.getElementById('nm-notes')?.value,
    salary: document.getElementById('nm-salary')?.value,
    department: document.getElementById('nm-dept')?.value,
    test_link: document.getElementById('nm-test-link')?.value || document.getElementById('nm-var-test-link')?.value
  };

  if (type === 'interview') {
    const date = payload.date, time = payload.time;
    if (!date || !time) { showToast('Date and time are required for interviews', 'warning'); return; }
  }
  if (!title.trim()) { showToast('Subject is required', 'warning'); return; }

  showToast('⏳ Sending...', 'info');
  try {
    const res = await fetch('/api/notifications/send', {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const j = await res.json();
    if (!j.success) throw new Error(j.error);
    const msg = _notifMode === 'draft'
      ? '✅ Draft saved — review in Notification Center'
      : '✅ Sent successfully!';
    closeModalDirect();
    showToast(msg, 'success');
    if (typeof softRefresh === 'function') softRefresh();
  } catch(e) {
    showToast('❌ ' + e.message, 'error');
  }
}
