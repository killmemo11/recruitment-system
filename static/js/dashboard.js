// ── CONSTANTS ──────────────────────────────────────────────
const STAGES = [
  {id:'applied',   name:'Applied',       color:'#22d3ee'},
  {id:'screening', name:'Screening',     color:'#a78bfa'},
  {id:'phone',     name:'Phone Int.',    color:'#a78bfa'},
  {id:'first',     name:'1st Interview', color:'#4f8ef7'},
  {id:'second',    name:'2nd Interview', color:'#f5a623'},
  {id:'third',     name:'3rd Interview', color:'#7eb5ff'},
  {id:'offer',     name:'Offer Sent',    color:'#2ec97e'},
];

let filterStage = 'all';
let selectedIds = new Set();
let currentBuilderCat = 'tech';

// ── RENDER FUNCTIONS (client-side table rendering) ────────
function renderCandidatesRow(c) {
  const daysColor = c.days >= 14 ? 'var(--amber)' : c.days >= 7 ? 'var(--text2)' : 'var(--green)';
  return `<tr id="row-${c.id}">
    <td><input type="checkbox" class="row-chk" onclick="toggleSelect(${c.id},this)" style="cursor:pointer"/></td>
    <td><div class="bold">${esc(c.name)}</div><div class="text-xs text-faint mono">${esc(c.email)}</div></td>
    <td>${esc(c.job_title||'')}</td>
    <td>${stageBadge(c.stage)}</td>
    <td><span class="mono text-sm" style="color:${daysColor}">${c.days||0}d</span></td>
    <td>${c.technical ? '<span class="chip chip-amber">Technical</span>' : '<span class="chip chip-teal">General</span>'}</td>
    <td><div class="action-btns">
      <button class="btn btn-ghost btn-sm" onclick="openCandidate(${c.id})">View</button>
      <button class="btn btn-ghost btn-sm" onclick="openMoveStage(${c.id})">Move</button>
      <button class="btn btn-ghost btn-sm" onclick="openNotificationModal(${c.id})">📨</button>
    </div></td>
  </tr>`;
}

function renderJobRow(j) {
  return `<tr>
    <td class="bold">${esc(j.title)}</td>
    <td>${esc(j.department||'—')}</td>
    <td>${esc(j.location||'—')}</td>
    <td>${esc(j.experience_level||'—')}</td>
    <td>${esc(j.type||'Full-Time')}</td>
    <td class="mono">${j.applicants||0}</td>
    <td>${j.status==='active' ? '<span class="chip chip-green">Active</span>' : '<span class="chip chip-amber">Not Active</span>'}</td>
    <td>
      <button class="btn btn-ghost btn-sm" onclick="openEditJob(${j.id})" title="Edit">✏️</button>
      <button class="btn btn-ghost btn-sm hr-only" onclick="toggleJobStatus(${j.id},'${j.status}')" title="Toggle active/inactive">${j.status==='active'?'⏸️':'▶️'}</button>
      <button class="btn btn-ghost btn-sm" onclick="deleteJob(${j.id},'${esc(j.title)}')" title="Delete" style="color:var(--red)">🗑️</button>
    </td>
  </tr>`;
}

function renderNotificationItem(n) {
  const icon = n.interview_id ? '🗓️' : n.channel==='email' ? '📧' : n.channel==='sms' ? '💬' : '📱';
  const sentHtml = n.sent
    ? '<span class="notif-sent">SENT</span>'
    : '<span class="notif-sent" style="background:var(--amber-bg);color:var(--amber)">PENDING</span>';
  const draftHtml = n.interview_id && !n.sent
    ? '<span style="font-size:10px;padding:1px 5px;border-radius:4px;background:var(--surface3);color:var(--text2);margin-left:4px">DRAFT</span>' : '';
  return `<div class="notif-item" ${n.interview_id && !n.sent ? 'style="cursor:pointer;border-left:3px solid var(--amber)"' : ''}>
    <div class="notif-icon ${n.channel}">${icon}</div>
    <div style="flex:1">
      <div class="notif-title">${esc(n.title)} ${sentHtml} ${draftHtml}</div>
      <div class="notif-sub">To: ${esc(n.candidate_name||'—')} · ${(n.channel||'email').toUpperCase()}</div>
    </div>
    <div style="text-align:right">
      <div class="notif-time">${(n.created_at||'').substring(0,16)}</div>
      ${!n.sent && !n.interview_id ? `<button class="btn btn-success btn-sm" style="margin-top:6px" onclick="markSent(${n.id})">Mark Sent</button>` : ''}
      ${n.interview_id && !n.sent ? `<button class="btn btn-primary btn-sm" style="margin-top:6px" onclick="openInterviewDraft(${n.id})">📝 Review</button>` : ''}
    </div>
  </div>`;
}

async function softRefresh() {
  try {
    selectedIds.clear();
    const bulkBar = document.getElementById('bulk-bar');
    if (bulkBar) bulkBar.style.display = 'none';
    const chkAll = document.getElementById('chk-all');
    if (chkAll) chkAll.checked = false;
    const [cands, notifs, js] = await Promise.all([
      CandidatesAPI.list({per_page:500}).catch(() => typeof candidates !== 'undefined' ? candidates : []),
      NotifAPI.list().catch(() => typeof notifications_data !== 'undefined' ? notifications_data : []),
      JobsAPI.list().catch(() => typeof jobs !== 'undefined' ? jobs : [])
    ]);
    if (typeof candidates !== 'undefined') candidates = Array.isArray(cands) ? cands : (cands.data || cands);
    if (typeof notifications_data !== 'undefined') notifications_data = Array.isArray(notifs) ? notifs : (notifs.data || notifs);
    if (typeof jobs !== 'undefined') jobs = Array.isArray(js) ? js : (js.data || js);
    updateBadges();
    const path = window.location.pathname;
    if (path.includes('/candidates') && typeof candidates !== 'undefined') {
      const tbody = document.querySelector('.table-wrap tbody');
      if (tbody) {
        const stage = new URLSearchParams(location.search).get('stage') || 'all';
        const q = new URLSearchParams(location.search).get('q') || '';
        let filtered = candidates;
        if (stage !== 'all') filtered = filtered.filter(c => c.stage === stage);
        if (q) filtered = filtered.filter(c => (c.name||'').toLowerCase().includes(q.toLowerCase()) || (c.job_title||'').toLowerCase().includes(q.toLowerCase()));
        tbody.innerHTML = filtered.length ? filtered.map(renderCandidatesRow).join('') : '<tr><td colspan="7"><div class="empty-state"><div class="icon">🔍</div><p>No candidates found</p></div></td></tr>';
      }
    }
    if (path.includes('/jobs') && typeof jobs !== 'undefined') {
      const tbody = document.querySelector('.table-wrap tbody');
      if (tbody) {
        tbody.innerHTML = jobs.length ? jobs.map(renderJobRow).join('') : '<tr><td colspan="8"><div class="empty-state"><div class="icon">💼</div><p>No open positions</p></div></td></tr>';
      }
    }
    const notifLog = document.querySelector('.notif-log');
    if (notifLog && typeof notifications_data !== 'undefined') {
      const show = notifications_data.slice(0, 20);
      notifLog.innerHTML = show.length ? show.map(renderNotificationItem).join('') : '<div class="empty-state"><div class="icon">🔔</div><p>No notifications yet</p></div>';
    }
  } catch(e) {
    log('ERROR', 'softRefresh failed: ' + e.message);
  }
}

// ── BOOTSTRAP ─────────────────────────────────────────────
async function boot() {
  console.log('[BOOT] boot() started');
  const user = await requireLogin();
  if (!user) return;
  currentUser = user;
  log('AUTH', `Logged in as ${user.username} (${user.role})`);

  const nameEl = document.querySelector('.user-name');
  const roleEl = document.querySelector('.user-role');
  const avatEl = document.querySelector('.avatar');
  if (nameEl) nameEl.textContent = user.name || user.username;
  if (roleEl) roleEl.textContent = user.role.toUpperCase();
  if (avatEl) avatEl.textContent = (user.name || user.username).charAt(0).toUpperCase();

  if (isManager()) {
    const addBtn = document.getElementById('add-cand-btn');
    if (addBtn) addBtn.style.display = 'none';
    document.querySelectorAll('.hr-only').forEach(el => el.style.display = 'none');
  }

  // Real-time notifications via WebSockets
  if (typeof io !== 'undefined') {
    const socket = io();
    socket.on('candidate_updated', (data) => {
      showToast(`🔄 ${data.name} moved to ${data.stage}`, 'info');
      setTimeout(() => softRefresh(), 2000);
    });
  }

  // Periodic reminder check (every 60s)
  checkReminders();
  setInterval(checkReminders, 60000);
}

async function checkReminders() {
  try {
    const r = await fetch('/api/reminders/check', { method:'POST', credentials:'include' });
    const j = await r.json();
    if (j.success && j.data && j.data.sent > 0) {
      showToast(`⏰ ${j.data.sent} reminder${j.data.sent>1?'s':''} sent to HR`, 'info');
    }
  } catch {}
}

// ── CLIENT LOGGER ─────────────────────────────────────────
function log(section, msg) {
  const time = new Date().toLocaleTimeString('en-GB');
  const color = {BOOT:'#2ec97e', DB:'#4f8ef7', ERROR:'#f05252', AUTH:'#a78bfa', ACTION:'#f5a623'}[section] || '#9ba3b8';
  console.log(`%c[${time}] [${section}] ${msg}`, `color:${color};font-weight:600`);
}

function updateBadges() {
  if (typeof notifications_data === 'undefined' || typeof candidates === 'undefined') return;
  const pending = notifications_data.filter(n => !n.sent).length;
  const active  = candidates.filter(c => c.stage !== 'offer' && c.stage !== 'rejected').length;
  if(document.getElementById('notif-badge')) document.getElementById('notif-badge').textContent = pending || '0';
  if(document.getElementById('top-notif-badge')) document.getElementById('top-notif-badge').textContent = pending || '0';
  if(document.getElementById('pipeline-badge')) document.getElementById('pipeline-badge').textContent = active;
}

// ── MODALS & ACTIONS ──────────────────────────────────────

async function openCandidate(id) {
  log('ACTION', `Opening candidate profile id=${id}`);
  const c = await CandidatesAPI.get(id);
  document.getElementById('modal-title').textContent = c.name;
  
  const scs = c.scorecards || [];
  const scList = scs.length ? scs.map(s => `
    <div style="background:var(--surface2);border:1px solid var(--border);border-radius:var(--r-sm);padding:14px;margin-bottom:10px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
        <div style="font-size:13px;font-weight:600;flex:1">${esc(s.interview)}</div>
        <span style="font-size:11px;color:var(--text3)">${esc((s.created_at||'').substring(0,10))}</span>
        <span class="chip ${s.decision==='pass'?'chip-green':s.decision==='fail'?'chip-red':'chip-amber'}">${esc(s.decision)}</span>
      </div>
      <div style="font-size:11px;color:var(--text3);margin-bottom:8px">Interviewer: ${esc(s.interviewer||'—')}</div>
      <div class="score-row"><span class="score-label">Communication</span><div class="score-bar"><div class="score-fill green" style="width:${s.comm}%"></div></div><span class="score-val">${s.comm}%</span></div>
      <div class="score-row"><span class="score-label">Technical</span><div class="score-bar"><div class="score-fill" style="width:${s.technical}%"></div></div><span class="score-val">${s.technical}%</span></div>
      <div class="score-row"><span class="score-label">Cultural Fit</span><div class="score-bar"><div class="score-fill amber" style="width:${s.fit}%"></div></div><span class="score-val">${s.fit}%</span></div>
      ${s.notes?`<div style="font-size:12px;color:var(--text2);margin-top:8px;padding:8px;background:var(--surface);border-radius:var(--r-sm)">${esc(s.notes)}</div>`:''}
    </div>`).join('') : '<div class="empty-state"><div class="icon">📋</div><p>No scorecards yet</p></div>';

  const cvHtml = c.cv_path
    ? `<div style="background:var(--surface2);border:1px solid var(--border);border-radius:var(--r-sm);padding:16px;margin-bottom:14px;display:flex;align-items:center;gap:12px">
        <span style="font-size:28px">📄</span>
        <div style="flex:1">
          <div style="font-size:13px;font-weight:600;margin-bottom:2px">${esc(c.cv_filename||'CV File')}</div>
          <div style="font-size:11px;color:var(--text3)">${esc(c.cv_path)}</div>
        </div>
        <a href="${encodeURI(c.cv_path)}" target="_blank"><button class="btn btn-primary btn-sm">👁 View CV</button></a>
        <a href="${encodeURI(c.cv_path)}" download><button class="btn btn-ghost btn-sm">⬇ Download</button></a>
       </div>`
    : `<div style="border:2px dashed var(--border2);border-radius:var(--r);padding:28px;text-align:center;margin-bottom:14px">
        <div style="font-size:32px;margin-bottom:8px">📎</div>
        <div style="font-size:13px;color:var(--text2);margin-bottom:12px">No CV uploaded yet</div>
        <input type="file" id="cv-file-input" accept=".pdf,.doc,.docx" style="display:none" onchange="uploadCVFile(${c.id},this)"/>
        ${canEdit() ? `<button class="btn btn-ghost btn-sm" onclick="document.getElementById('cv-file-input').click()">Upload CV</button>` : ''}
       </div>`;

  document.getElementById('modal-body').innerHTML = `
  <div class="tabs">
    <div class="tab active" onclick="switchTab(this,'tab-profile')">Profile</div>
    <div class="tab" onclick="switchTab(this,'tab-history')">History</div>
    <div class="tab" onclick="switchTab(this,'tab-scorecard')">Scorecard ${scs.length?`<span style="background:var(--accent);color:#fff;font-size:9px;padding:1px 5px;border-radius:8px;margin-left:4px">${scs.length}</span>`:''}</div>
    <div class="tab" onclick="switchTab(this,'tab-interviews');loadCandidateInterviews(${c.id})">🗓️ Int.</div>
    <div class="tab" onclick="switchTab(this,'tab-cv')">CV ${c.cv_path?'✅':''}</div>
    <div class="tab" onclick="switchTab(this,'tab-notes')">Notes</div>
  </div>

  <div id="tab-profile">
    <div class="info-grid" style="margin-bottom:16px">
      <div class="info-item"><label>Position</label><div class="val">${esc(c.job_title)}</div></div>
      <div class="info-item"><label>Stage</label><div>${stageBadge(c.stage)}</div></div>
      <div class="info-item"><label>Phone</label><div class="val mono">${esc(c.phone||'—')}</div></div>
      <div class="info-item"><label>Email</label><div class="val">${esc(c.email)}</div></div>
      <div class="info-item"><label>Days in Pipeline</label><div class="val">${c.days} days</div></div>
      <div class="info-item"><label>Source</label><div class="val">${esc(c.source||'—')}</div></div>
    </div>
    <div style="display:flex;gap:10px">
      <div style="background:var(--surface2);border-radius:var(--r-sm);padding:12px;flex:1;text-align:center">
        <div style="font-size:22px;font-weight:700;color:var(--green)">${c.score_comm||0}%</div>
        <div style="font-size:11px;color:var(--text3)">Communication</div>
      </div>
      <div style="background:var(--surface2);border-radius:var(--r-sm);padding:12px;flex:1;text-align:center">
        <div style="font-size:22px;font-weight:700;color:var(--accent)">${c.score_tech||0}%</div>
        <div style="font-size:11px;color:var(--text3)">Technical</div>
      </div>
      <div style="background:var(--surface2);border-radius:var(--r-sm);padding:12px;flex:1;text-align:center">
        <div style="font-size:22px;font-weight:700;color:var(--amber)">${c.score_fit||0}%</div>
        <div style="font-size:11px;color:var(--text3)">Cultural Fit</div>
      </div>
    </div>
  </div>

  <div id="tab-history" style="display:none">
    <div class="timeline">
      ${(c.history||[]).map((h,i,arr)=>`<div class="tl-item">
        <div class="tl-left">
          <div class="tl-dot ${i===arr.length-1?'current':'done'}">${i===arr.length-1?'●':'✓'}</div>
          ${i<arr.length-1?'<div class="tl-line"></div>':''}
        </div>
        <div class="tl-right">
          <div class="tl-title">${esc(STAGES.find(s=>s.id===h.stage)?.name||h.stage)}</div>
          <div class="tl-date">${esc((h.created_at||'').substring(0,10))}</div>
          <div class="tl-note">${esc(h.note)}</div>
        </div>
      </div>`).join('')}
    </div>
  </div>

  <div id="tab-scorecard" style="display:none">
    ${scList}
    <div class="divider"></div>
    <div style="font-size:13px;font-weight:600;margin-bottom:12px">+ Add New Scorecard</div>
    <div class="form-row">
      <div class="form-group"><label>Interview Round</label>
        <select id="sc-interview">
          <option>Phone Interview</option><option>1st Interview</option>
          <option>2nd Interview</option><option>3rd Interview</option>
        </select>
      </div>
      <div class="form-group"><label>Decision</label>
        <select id="sc-decision">
          <option value="pending">Pending</option>
          <option value="pass">✅ Pass</option>
          <option value="fail">❌ Fail</option>
        </select>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:12px">
      <div class="form-group">
        <label>Communication (0-100)</label>
        <input type="range" id="sc-comm" min="0" max="100" value="0" oninput="document.getElementById('sc-comm-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="sc-comm-val">0%</div>
      </div>
      <div class="form-group">
        <label>Technical (0-100)</label>
        <input type="range" id="sc-tech" min="0" max="100" value="0" oninput="document.getElementById('sc-tech-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="sc-tech-val">0%</div>
      </div>
      <div class="form-group">
        <label>Cultural Fit (0-100)</label>
        <input type="range" id="sc-fit" min="0" max="100" value="0" oninput="document.getElementById('sc-fit-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="sc-fit-val">0%</div>
      </div>
    </div>
    <div class="form-group" style="margin-bottom:12px">
      <label>Interviewer Notes</label>
      <textarea id="sc-notes" rows="3" placeholder="Strengths, weaknesses, observations..."></textarea>
    </div>
    ${canEdit() ? `<button class="btn btn-primary btn-sm" onclick="submitScorecard(${c.id})">💾 Save Scorecard</button>` : ""}
  </div>

  <div id="tab-interviews" style="display:none">
    <div id="cand-interviews-list" style="font-size:13px;color:var(--text3);padding:20px 0;text-align:center">Loading...</div>
  </div>

  <div id="tab-cv" style="display:none">
    ${cvHtml}
    <div style="font-size:12px;color:var(--text3);margin-top:8px">Allowed: PDF, DOC, DOCX · Max 5MB</div>
  </div>

  <div id="tab-notes" style="display:none">
    <textarea id="notes-field" style="width:100%;min-height:120px;margin-bottom:12px">${esc(c.notes||'')}</textarea>
    <button class="btn btn-primary btn-sm" onclick="saveNotes(${c.id})">Save Notes</button>
  </div>`;

  document.getElementById('modal-footer').innerHTML = `
    ${canEdit() || isManager() ? `<button class="btn btn-ghost" onclick="openMoveStage(${c.id})">Move Stage →</button>` : ''}
    ${canEdit() ? `<button class="btn btn-primary" onclick="openNotificationModal(${c.id})">📨 Notify</button>` : ''}
    ${canEdit() && ['third','offer'].includes(c.stage) ? `<button class="btn btn-ghost" onclick="openGenerateOffer(${c.id})">📄 Offer</button>` : ''}
    ${isManager() ? '<span style="font-size:12px;color:var(--text3);padding:8px">👁 View only</span>' : ''}`;
  openModal();
}

async function submitScorecard(cid) {
  const interview = document.getElementById('sc-interview').value;
  const decision  = document.getElementById('sc-decision').value;
  const comm      = parseInt(document.getElementById('sc-comm').value)||0;
  const tech      = parseInt(document.getElementById('sc-tech').value)||0;
  const fit       = parseInt(document.getElementById('sc-fit').value)||0;
  const notes     = document.getElementById('sc-notes').value;
  const overall   = Math.round((comm+tech+fit)/3);
  const userName  = (typeof currentUser !== 'undefined' && currentUser) ? (currentUser.name || currentUser.username) : 'HR';
  await CandidatesAPI.scorecard(cid, {
    interview, decision, comm, technical: tech, fit, overall,
    notes, interviewer: userName
  });
  showToast('✅ Scorecard saved', 'success');
  softRefresh();
}

async function uploadCVFile(cid, input) {
  if (!input.files[0]) return;
  const file = input.files[0];
  if (file.size > 5*1024*1024) { showToast('File too large (max 5MB)', 'warning'); return; }
  const formData = new FormData();
  formData.append('file', file);
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
  showToast('⏳ Uploading CV...', 'info');
  try {
    const r = await fetch('/api/upload/cv', { method: 'POST', credentials: 'include', headers: { ...(csrfToken ? { 'X-CSRFToken': csrfToken } : {}) }, body: formData });
    const j = await r.json();
    if (!j.success) throw new Error(j.error);
    await fetch(`/api/candidates/${cid}/cv`, {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({filename: j.data.filename, path: j.data.path})
    });
    showToast('✅ CV uploaded successfully', 'success');
    softRefresh();
  } catch(e) {
    showToast('Upload failed: ' + e.message, 'error');
  }
}

async function openMoveStage(id) {
  const c = candidates.find(x => x.id === id) || await CandidatesAPI.get(id);
  const curIdx = STAGES.findIndex(s => s.id === c.stage);
  const allowedStages = canEdit() ? STAGES : STAGES.filter(s => canManageStage(s.id));
  document.getElementById('modal-title').textContent = `Move: ${c.name}`;
  document.getElementById('modal-body').innerHTML = `
  <p class="text-sm text-muted" style="margin-bottom:16px">Current: ${stageBadge(c.stage)}</p>
  <div style="display:flex;flex-direction:column;gap:8px">
    ${allowedStages.map((s,i) => `<div class="candidate-card" style="cursor:pointer;${s.id===c.stage?'border-color:var(--accent)':''}" onclick="moveCandidate(${c.id},'${s.id}')">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:10px;height:10px;border-radius:50%;background:${s.color};flex-shrink:0"></div>
        <div class="bold text-sm">${s.name}</div>
        ${s.id===c.stage?'<span class="chip chip-blue" style="margin-left:auto">Current</span>':''}
      </div>
    </div>`).join('')}
    ${canEdit() ? `<div style="height:1px;background:var(--border);margin:4px 0"></div>
    <div class="candidate-card" style="cursor:pointer;border-color:var(--red)" onclick="rejectCandidate(${c.id})">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:10px;height:10px;border-radius:50%;background:var(--red)"></div>
        <div class="bold text-sm" style="color:var(--red)">Reject Candidate</div>
      </div>
    </div>` : ''}
  </div>`;
  document.getElementById('modal-footer').innerHTML = `<button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>`;
  openModal();
}

async function moveCandidate(id, newStage) {
  log('ACTION', `Moving candidate ${id} → ${newStage}`);
  await CandidatesAPI.move(id, newStage);
  closeModalDirect();
  showToast(`Moved to ${STAGES.find(s=>s.id===newStage)?.name}`, 'success');
  softRefresh();
}

async function rejectCandidate(id) {
  const sendEmail = confirm('Send rejection email to the candidate?');
  await CandidatesAPI.move(id, 'rejected', 'Application rejected');
  closeModalDirect();
  if (sendEmail) {
    openNotificationModal(id);
    document.getElementById('nm-type').value = 'rejection';
    selectNotifType();
  } else {
    showToast('Candidate rejected', 'warning');
    softRefresh();
  }
}

// ── INTERVIEW SCHEDULER ──────────────────────────────────

async function openScheduleInterview(cid) {
  const c = candidates.find(x => x.id === cid) || await CandidatesAPI.get(cid);
  // Load defaults
  let defAddr = '', defDress = '', defPlatform = '';
  try {
    const r = await fetch('/api/interviews/defaults', {credentials:'include'});
    const j = await r.json();
    if (j.success && j.data) {
      defAddr = j.data.office_address || '';
      defDress = j.data.dress_code_notes || '';
      defPlatform = j.data.default_meeting_platform || 'https://teams.microsoft.com/';
    }
  } catch {}
  document.getElementById('modal-title').textContent = `🗓️ Schedule Interview — ${esc(c.name)}`;
  document.getElementById('modal-body').innerHTML = `
  <div class="form-row">
    <div class="form-group"><label>Interview Stage</label>
      <select id="si-stage">
        <option value="phone" ${c.stage==='phone'?'selected':''}>Phone Interview</option>
        <option value="first" ${c.stage==='first'?'selected':''}>1st Interview</option>
        <option value="second" ${c.stage==='second'?'selected':''}>2nd Interview</option>
        <option value="third" ${c.stage==='third'?'selected':''}>3rd Interview</option>
      </select>
    </div>
    <div class="form-group"><label>Type</label>
      <select id="si-type" onchange="toggleInterviewType()">
        <option value="online">🌐 Online (Teams)</option>
        <option value="offline">🏢 In-person</option>
      </select>
    </div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Date *</label><input type="date" id="si-date" min="${new Date().toISOString().split('T')[0]}"/></div>
    <div class="form-group"><label>Time *</label><input type="time" id="si-time"/></div>
    <div class="form-group"><label>Duration (min)</label><input type="number" id="si-duration" value="60" min="15" max="480"/></div>
  </div>
  <div id="si-online-fields">
    <div class="form-group"><label>Meeting Link</label>
      <div style="display:flex;gap:6px"><input id="si-link" placeholder="https://meet.jit.si/RecruitFlow-..." value="${esc(defPlatform)}" style="flex:1"/>
      <button class="btn btn-ghost btn-sm" type="button" onclick="generateMeetingLink()" title="Generate new meeting link">🔄</button></div>
    </div>
  </div>
  <div id="si-offline-fields" style="display:none">
    <div class="form-group"><label>Office Address</label><input id="si-address" placeholder="e.g. 5th Settlement, Cairo" value="${esc(defAddr)}"/></div>
    <div class="form-group"><label>Dress Code</label><input id="si-dress" placeholder="e.g. Formal suit" value="${esc(defDress)}"/></div>
  </div>
  <div class="form-group"><label>Notes</label><textarea id="si-notes" rows="2" placeholder="Any additional info for attendees"></textarea></div>
  <div style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border)">
    <label style="font-size:13px;font-weight:500;display:block;margin-bottom:8px">Mode</label>
    <div style="display:flex;gap:10px">
      <label class="radio-card" style="flex:1;padding:12px;border:2px solid var(--border2);border-radius:var(--r-sm);cursor:pointer;text-align:center;background:var(--surface2);${'border-color:var(--accent)'}" onclick="selectMode('draft')">
        <input type="radio" name="si-mode" value="draft" checked style="display:none"/>
        <div style="font-size:20px;margin-bottom:4px">📝</div>
        <div style="font-size:13px;font-weight:600">Draft</div>
        <div style="font-size:11px;color:var(--text3)">Review in Notifications</div>
      </label>
      <label class="radio-card" style="flex:1;padding:12px;border:2px solid var(--border2);border-radius:var(--r-sm);cursor:pointer;text-align:center" onclick="selectMode('send')" id="si-mode-send">
        <input type="radio" name="si-mode" value="send" style="display:none"/>
        <div style="font-size:20px;margin-bottom:4px">📨</div>
        <div style="font-size:13px;font-weight:600">Send Now</div>
        <div style="font-size:11px;color:var(--text3)">Send invites immediately</div>
      </label>
    </div>
  </div>`;
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="submitScheduleInterview(${cid})" id="si-submit-btn">📝 Create Draft</button>`;
  openModal();
  selectMode('draft');
}

let selectedMode = 'draft';

function selectMode(mode) {
  selectedMode = mode;
  document.querySelectorAll('.radio-card').forEach(el => el.style.borderColor = 'var(--border2)');
  if (mode === 'draft') {
    document.querySelector('.radio-card').style.borderColor = 'var(--accent)';
    document.getElementById('si-submit-btn').innerHTML = '📝 Create Draft';
  } else {
    document.getElementById('si-mode-send').style.borderColor = 'var(--accent)';
    document.getElementById('si-submit-btn').innerHTML = '📨 Schedule & Send Invites';
  }
}

async function loadCandidateInterviews(cid) {
  const el = document.getElementById('cand-interviews-list');
  if (!el) return;
  try {
    const rows = await InterviewsAPI.forCandidate(cid);
    if (!rows || !rows.length) {
      el.innerHTML = '<div style="font-size:13px;color:var(--text3);padding:20px 0;text-align:center">No interviews scheduled yet</div>';
      return;
    }
    el.innerHTML = rows.map(i => `
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:var(--r-sm);padding:12px;margin-bottom:8px;display:flex;align-items:center;gap:10px">
        <div style="flex:1">
          <div style="font-size:13px;font-weight:600">${stageLabel2(i.stage)}</div>
          <div style="font-size:12px;color:var(--text3)">${i.date} at ${i.time.substring(0,5)} · ${i.duration} min</div>
          <div style="font-size:12px;color:var(--text2)">${i.type === 'online' ? '🌐 ' + esc(i.meeting_link||'') : '🏢 ' + esc(i.address||'')}${i.dress_code ? ' · Dress: ' + esc(i.dress_code) : ''}</div>
        </div>
        <span style="font-size:12px;font-weight:500;color:${i.status==='completed'?'var(--green)':i.status==='cancelled'?'var(--red)':'var(--accent)'}">${i.status}</span>
      </div>
    `).join('');
  } catch(e) {
    el.innerHTML = '<div style="color:var(--red);padding:20px 0;text-align:center">Error loading interviews</div>';
  }
}

function stageLabel2(s) {
  return {phone:'Phone Int.',first:'1st Interview',second:'2nd Interview',third:'3rd Interview'}[s]||s;
}

function generateMeetingLink() {
  const room = 'RecruitFlow-' + Math.random().toString(36).substring(2,10) + '-' + Date.now().toString(36);
  document.getElementById('si-link').value = 'https://meet.jit.si/' + room;
}

function toggleInterviewType() {
  const v = document.getElementById('si-type').value;
  document.getElementById('si-online-fields').style.display = v === 'online' ? '' : 'none';
  document.getElementById('si-offline-fields').style.display = v === 'offline' ? '' : 'none';
  // Auto-generate link when switching to online if field is empty/default
  if (v === 'online') {
    const linkEl = document.getElementById('si-link');
    if (!linkEl.value || linkEl.value === 'https://teams.microsoft.com/') {
      generateMeetingLink();
    }
  }
}

async function submitScheduleInterview(cid) {
  const stage = document.getElementById('si-stage').value;
  const type = document.getElementById('si-type').value;
  const date = document.getElementById('si-date').value;
  const time = document.getElementById('si-time').value;
  const duration = parseInt(document.getElementById('si-duration').value) || 60;
  const meeting_link = document.getElementById('si-link').value;
  const address = document.getElementById('si-address').value;
  const dress_code = document.getElementById('si-dress').value;
  const notes = document.getElementById('si-notes').value;
  if (!date || !time) { showToast('Date and time are required', 'warning'); return; }
  const isDraft = selectedMode === 'draft';
  showToast(isDraft ? '⏳ Creating draft...' : '⏳ Scheduling & sending invites...', 'info');
  try {
    const r = await InterviewsAPI.schedule({ candidate_id: cid, stage, type, date, time, duration, meeting_link, address, dress_code, notes, mode: selectedMode });
    showToast(isDraft ? '✅ Draft created — review in Notification Center' : '✅ Interview scheduled & invitations sent!', 'success');
    closeModalDirect();
    softRefresh();
  } catch(e) {
    showToast('❌ ' + e.message, 'error');
  }
}

async function openSendNotif(id) {
  const c = candidates.find(x => x.id === id);
  document.getElementById('modal-title').textContent = `Notify: ${c?.name}`;
  document.getElementById('modal-body').innerHTML = `
  <div class="form-row">
    <div class="form-group"><label>Channel</label>
      <select id="nt-type"><option value="email">📧 Email</option><option value="sms">💬 SMS</option><option value="whatsapp">📱 WhatsApp</option></select>
    </div>
    <div class="form-group"><label>Template</label>
      <select id="nt-tmpl" onchange="fillNtTemplate(${id})">
        <option value="phone">Phone Interview Invite</option>
        <option value="first">1st Interview Invite</option>
        <option value="second">2nd Interview Invite</option>
        <option value="third">Final Interview Invite</option>
        <option value="test">Technical Test</option>
        <option value="offer">Job Offer</option>
        <option value="reject">Rejection</option>
      </select>
    </div>
  </div>
  <div class="form-group" style="margin-bottom:12px"><label>Subject</label><input id="nt-subject" value="Phone Interview Invitation"/></div>
  <div class="form-group"><label>Message</label>
    <textarea id="nt-body" rows="5">Dear ${esc(c?.name||'')}, you are invited for a phone interview for the ${esc(c?.job_title||'')} position.</textarea>
  </div>
  <details style="margin-top:12px;font-size:12px">
    <summary style="cursor:pointer;color:var(--accent);font-weight:600">⚙ Template Variables</summary>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px;padding:10px;background:var(--surface2);border-radius:var(--r-sm)">
      <div class="form-group"><label>📅 Date</label><input id="nt-date" placeholder="June 15, 2025"/></div>
      <div class="form-group"><label>⏰ Time</label><input id="nt-time" placeholder="10:00 AM"/></div>
      <div class="form-group"><label>📍 Location</label><input id="nt-location" placeholder="EGE Head Office, Cairo"/></div>
      <div class="form-group"><label>👤 Interviewer</label><input id="nt-interviewer" placeholder="HR Manager"/></div>
      <div class="form-group"><label>📞 Phone</label><input id="nt-phone" value="${esc(c?.phone||'')}"/></div>
      <div class="form-group"><label>🔗 Test Link</label><input id="nt-test-link" placeholder="https://test.ege.com.eg/..."/></div>
      <div class="form-group"><label>💰 Salary</label><input id="nt-salary" placeholder="25,000"/></div>
      <div class="form-group"><label>🏢 Department</label><input id="nt-dept" value="${esc(c?.department||'')}"/></div>
    </div>
  </details>`;
}

function fillNtTemplate(cId) {
  const c   = candidates.find(x => x.id === cId);
  const t   = document.getElementById('nt-tmpl').value;
  const tpl = typeof _dbTemplates !== 'undefined' ? _dbTemplates.find(dt => dt.key === t) : null;
  if (tpl) {
    const vals = makeNotifFields(c);
    const dyna = ['date','time','location','interviewer','phone','test_link','salary','department'];
    dyna.forEach(k => {
      const el = document.getElementById('nt-'+k);
      if (el && el.value) vals[k] = el.value;
    });
    document.getElementById('nt-subject').value = fillTemplate(tpl.subject, vals);
    document.getElementById('nt-body').value    = fillTemplate(tpl.body, vals);
  }
}

async function submitNotif(cId) {
  const channel = document.getElementById('nt-type').value;
  let title   = document.getElementById('nt-subject').value;
  let body    = document.getElementById('nt-body').value;
  const c = candidates.find(x => x.id === cId);
  const dyna = {
    date: document.getElementById('nt-date')?.value,
    time: document.getElementById('nt-time')?.value,
    location: document.getElementById('nt-location')?.value,
    interviewer: document.getElementById('nt-interviewer')?.value,
    phone: document.getElementById('nt-phone')?.value || c?.phone,
    test_link: document.getElementById('nt-test-link')?.value,
    salary: document.getElementById('nt-salary')?.value,
    department: document.getElementById('nt-dept')?.value || c?.department
  };
  const vals = makeNotifFields(c);
  Object.assign(vals, Object.fromEntries(Object.entries(dyna).filter(([,v]) => v)));
  title = fillTemplate(title, vals);
  body  = fillTemplate(body, vals);
  await NotifAPI.send({ candidate_id: cId, channel, title, body, sent: true });
  closeModalDirect();
  showToast(`✅ ${channel.toUpperCase()} sent`, 'success');
  softRefresh();
}

function openAddCandidate() {
  document.getElementById('modal-title').textContent = 'Add New Candidate';
  document.getElementById('modal-body').innerHTML = `
  <div class="form-row">
    <div class="form-group"><label>Full Name *</label><input id="new-name" placeholder="Ahmed Mohamed"/></div>
    <div class="form-group"><label>Email *</label><input id="new-email" type="email" placeholder="ahmed@email.com"/></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Phone</label><input id="new-phone" placeholder="010xxxxxxxx"/></div>
    <div class="form-group"><label>Position *</label>
      <select id="new-job">${jobs.map(j => `<option>${j.title}</option>`).join('')}</select>
    </div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Stage</label>
      <select id="new-stage">${STAGES.map(s=>`<option value="${s.id}">${s.name}</option>`).join('')}</select>
    </div>
    <div class="form-group"><label>Type</label>
      <select id="new-tech"><option value="0">General</option><option value="1">Technical</option></select>
    </div>
  </div>
  <div class="form-group full"><label>Notes</label><textarea id="new-notes" placeholder="Initial notes..."></textarea></div>`;
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="submitAddCandidate()">Add Candidate</button>`;
  openModal();
}

async function submitAddCandidate() {
  const name  = document.getElementById('new-name').value.trim();
  const email = document.getElementById('new-email').value.trim();
  if (!name || !email) { showToast('Name and email are required', 'warning'); return; }
  await CandidatesAPI.add({
    name, email,
    phone:     document.getElementById('new-phone').value,
    job_title: document.getElementById('new-job').value,
    stage:     document.getElementById('new-stage').value,
    technical: parseInt(document.getElementById('new-tech').value),
    notes:     document.getElementById('new-notes').value,
  });
  closeModalDirect();
  showToast(`✅ ${name} added`, 'success');
  softRefresh();
}

let departmentsCache = [];

async function loadDepartmentsCache() {
  try {
    const d = await http.get('/departments');
    departmentsCache = Array.isArray(d) ? d : (d.data || []);
  } catch(e) {
    departmentsCache = [];
  }
}

function deptOptions(selectedId) {
  let opts = '<option value="">-- Select department --</option>';
  departmentsCache.forEach(d => {
    opts += `<option value="${d.id}" ${d.id == selectedId ? 'selected' : ''}>${d.name}</option>`;
  });
  return opts;
}

function hideVal(data, field) {
  if (!data || !data.hide_fields) return true;
  try { return JSON.parse(data.hide_fields).indexOf(field) === -1; } catch(e) { return true; }
}

function renderJobForm(data) {
  const isEdit = !!data;
  return `
  <div class="form-row">
    <div class="form-group full"><label>Job Title *</label><input id="j-title" value="${data ? htmlEscape(data.title) : ''}" placeholder="e.g. Senior Accountant"/></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Department</label><select id="j-dept">${deptOptions(data ? data.department_id : '')}</select></div>
    <div class="form-group"><label>Location</label><input id="j-location" value="${data ? htmlEscape(data.location || '') : ''}" placeholder="e.g. Cairo, Egypt"/><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-location" ${hideVal(data,'location')?'checked':''}> Show on portal</label></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Employment Type</label>
      <select id="j-type"><option ${data && data.type=='Full-Time'?'selected':''}>Full-Time</option><option ${data && data.type=='Part-Time'?'selected':''}>Part-Time</option><option ${data && data.type=='Contract'?'selected':''}>Contract</option></select>
    </div>
    <div class="form-group"><label>Experience Level</label>
      <select id="j-level"><option value="">-- Select --</option>
        <option value="Intern" ${data && data.experience_level=='Intern'?'selected':''}>Intern</option>
        <option value="Junior" ${data && data.experience_level=='Junior'?'selected':''}>Junior</option>
        <option value="Mid" ${data && data.experience_level=='Mid'?'selected':''}>Mid</option>
        <option value="Senior" ${data && data.experience_level=='Senior'?'selected':''}>Senior</option>
        <option value="Lead" ${data && data.experience_level=='Lead'?'selected':''}>Lead</option>
        <option value="Manager" ${data && data.experience_level=='Manager'?'selected':''}>Manager</option>
        <option value="Director" ${data && data.experience_level=='Director'?'selected':''}>Director</option>
      </select>
      <label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-level" ${hideVal(data,'experience_level')?'checked':''}> Show on portal</label></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Role Type</label>
      <select id="j-tech"><option value="0" ${data && !data.technical?'selected':''}>General</option><option value="1" ${data && data.technical?'selected':''}>Technical</option></select>
    </div>
    <div class="form-group"><label>Salary Range</label><input id="j-salary" value="${data ? htmlEscape(data.salary_range || '') : ''}" placeholder="e.g. 15,000 - 25,000 EGP"/><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-salary" ${hideVal(data,'salary_range')?'checked':''}> Show on portal</label></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Vacancies</label><input type="number" id="j-vacancies" min="1" value="${data ? data.vacancies || 1 : 1}"/><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-vacancies" ${hideVal(data,'vacancies')?'checked':''}> Show on portal</label></div>
    <div class="form-group"><label>Closing Date</label><input type="date" id="j-closing" value="${data ? (data.closing_date || '') : ''}"/></div>
  </div>
  <div class="form-group"><label>Role Purpose</label><textarea id="j-purpose" rows="3" placeholder="Why this role exists">${data ? htmlEscape(data.role_purpose || '') : ''}</textarea><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-purpose" ${hideVal(data,'role_purpose')?'checked':''}> Show on portal</label></div>
  <div class="form-group"><label>Key Responsibilities</label><textarea id="j-responsibilities" rows="4" placeholder="Main duties and responsibilities">${data ? htmlEscape(data.key_responsibilities || '') : ''}</textarea><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-responsibilities" ${hideVal(data,'key_responsibilities')?'checked':''}> Show on portal</label></div>
  <div class="form-group"><label>Qualifications & Requirements</label><textarea id="j-qualifications" rows="4" placeholder="Required skills, education, experience">${data ? htmlEscape(data.qualifications || '') : ''}</textarea><label style="font-size:11px;font-weight:400;gap:4px;display:flex;align-items:center;margin-top:2px"><input type="checkbox" id="j-show-qualifications" ${hideVal(data,'qualifications')?'checked':''}> Show on portal</label></div>
  <hr style="margin:16px 0;border:0;border-top:1px solid var(--border)">
  <h4 style="margin:0 0 8px">Screening Requirements</h4>
  <p style="font-size:12px;color:#666;margin:0 0 12px">Candidates who don't meet these will be auto-rejected.</p>
  <div class="form-row">
    <div class="form-group"><label>Min. English Level</label>
      <select id="j-min-english"><option value="">-- Not required --</option>
        <option value="Basic" ${data && data.min_english=='Basic'?'selected':''}>Basic</option>
        <option value="Good" ${data && data.min_english=='Good'?'selected':''}>Good</option>
        <option value="Fluent" ${data && data.min_english=='Fluent'?'selected':''}>Fluent</option>
        <option value="Native" ${data && data.min_english=='Native'?'selected':''}>Native</option>
      </select></div>
    <div class="form-group"><label>Min. Experience</label>
      <select id="j-min-experience">
        <option value="0" ${!data || data.min_experience==0?'selected':''}>Fresh Graduate (0 years)</option>
        <option value="1" ${data && data.min_experience==1?'selected':''}>1 – 2 years</option>
        <option value="3" ${data && data.min_experience==3?'selected':''}>3 – 5 years</option>
        <option value="6" ${data && data.min_experience==6?'selected':''}>6 – 10 years</option>
        <option value="10" ${data && data.min_experience==10?'selected':''}>10+ years</option>
      </select></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Min. Education</label>
      <select id="j-min-education"><option value="">-- Not required --</option>
        <option value="High School" ${data && data.min_education=='High School'?'selected':''}>High School</option>
        <option value="Diploma" ${data && data.min_education=='Diploma'?'selected':''}>Diploma</option>
        <option value="Bachelor" ${data && data.min_education=='Bachelor'?'selected':''}>Bachelor's Degree</option>
        <option value="Master" ${data && data.min_education=='Master'?'selected':''}>Master's Degree</option>
        <option value="PhD" ${data && data.min_education=='PhD'?'selected':''}>PhD</option>
      </select></div>
    <div class="form-group"><label>Require Driving License</label>
      <input type="checkbox" id="j-driving" style="width:auto;margin-top:6px" ${data && data.require_driving_license?'checked':''}/></div>
  </div>
  <div class="form-row">
    <div class="form-group full"><label>Location Preference</label>
      <select id="j-location-pref"><option value="">-- No preference --</option>
        <option value="Local" ${data && data.location_pref=='Local'?'selected':''}>Local (same city)</option>
        <option value="Regional" ${data && data.location_pref=='Regional'?'selected':''}>Regional (same region)</option>
        <option value="Remote" ${data && data.location_pref=='Remote'?'selected':''}>Remote</option>
        <option value="Any" ${data && data.location_pref=='Any'?'selected':''}>Any</option>
      </select></div>
  </div>`;
}

function openAddJob() {
  loadDepartmentsCache().then(() => {
    document.getElementById('modal-title').textContent = 'Add Open Position';
    document.getElementById('modal-body').innerHTML = renderJobForm(null);
    document.getElementById('modal-footer').innerHTML = `
      <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
      <button class="btn btn-primary" onclick="submitAddJob()">Add Position</button>`;
    openModal();
  });
}

function collectJobForm() {
  var hide = [];
  if (!document.getElementById('j-show-location').checked) hide.push('location');
  if (!document.getElementById('j-show-level').checked) hide.push('experience_level');
  if (!document.getElementById('j-show-salary').checked) hide.push('salary_range');
  if (!document.getElementById('j-show-vacancies').checked) hide.push('vacancies');
  if (!document.getElementById('j-show-purpose').checked) hide.push('role_purpose');
  if (!document.getElementById('j-show-responsibilities').checked) hide.push('key_responsibilities');
  if (!document.getElementById('j-show-qualifications').checked) hide.push('qualifications');
  return {
    title: document.getElementById('j-title').value.trim(),
    department_id: parseInt(document.getElementById('j-dept').value) || null,
    location: document.getElementById('j-location').value.trim(),
    type: document.getElementById('j-type').value,
    experience_level: document.getElementById('j-level').value,
    technical: parseInt(document.getElementById('j-tech').value),
    salary_range: document.getElementById('j-salary').value.trim(),
    vacancies: parseInt(document.getElementById('j-vacancies').value) || 1,
    closing_date: document.getElementById('j-closing').value,
    role_purpose: document.getElementById('j-purpose').value.trim(),
    key_responsibilities: document.getElementById('j-responsibilities').value.trim(),
    qualifications: document.getElementById('j-qualifications').value.trim(),
    hide_fields: hide,
    min_english: document.getElementById('j-min-english').value,
    min_experience: parseInt(document.getElementById('j-min-experience').value) || 0,
    min_education: document.getElementById('j-min-education').value,
    require_driving_license: document.getElementById('j-driving').checked,
    location_pref: document.getElementById('j-location-pref').value,
  };
}

async function submitAddJob() {
  const data = collectJobForm();
  if (!data.title) { showToast('Title required', 'warning'); return; }
  await JobsAPI.add(data);
  closeModalDirect();
  showToast('Position added', 'success');
  softRefresh();
}

async function openEditJob(jobId) {
  const job = await http.get('/jobs/' + jobId);
  loadDepartmentsCache().then(() => {
    document.getElementById('modal-title').textContent = 'Edit Position: ' + job.title;
    document.getElementById('modal-body').innerHTML = renderJobForm(job);
    document.getElementById('modal-footer').innerHTML = `
      <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
      <button class="btn btn-primary" onclick="submitEditJob(${jobId})">Save Changes</button>`;
    openModal();
  });
}

async function submitEditJob(jobId) {
  const data = collectJobForm();
  if (!data.title) { showToast('Title required', 'warning'); return; }
  await JobsAPI.update(jobId, data);
  closeModalDirect();
  showToast('Position updated', 'success');
  softRefresh();
}

async function deleteJob(jobId, title) {
  if (!confirm(`Are you sure you want to delete "${title}"? This cannot be undone.`)) return;
  await JobsAPI.delete(jobId);
  showToast(`"${title}" deleted`, 'info');
  softRefresh();
}

async function toggleJobStatus(jobId, currentStatus) {
  const newStatus = currentStatus === 'active' ? 'inactive' : 'active';
  const job = await http.get('/jobs/' + jobId);
  job.status = newStatus;
  await JobsAPI.update(jobId, job);
  showToast(`Job ${newStatus === 'active' ? 'activated' : 'deactivated'}`, 'success');
  softRefresh();
}

function htmlEscape(str) {
  if (!str) return '';
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}



async function saveNotes(id) {
  await CandidatesAPI.update(id, { notes: document.getElementById('notes-field').value });
  showToast('Notes saved', 'success');
}

async function openUpdateScore(id) {
  const c = candidates.find(x => x.id === id);
  document.getElementById('modal-title').textContent = `Update Score: ${c?.name}`;
  document.getElementById('modal-body').innerHTML = `
  <div class="form-group"><label>Technical Score (0-100)</label><input type="number" id="us-score" min="0" max="100" value="${c?.score_tech || 0}"/></div>`;
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="submitUpdateScore(${id})">Save</button>`;
  openModal();
}

async function submitUpdateScore(id) {
  await CandidatesAPI.update(id, {
    score_tech: parseInt(document.getElementById('us-score').value) || 0, test_done: 1
  });
  closeModalDirect();
  showToast('Score updated', 'success');
  softRefresh();
}

function openGenerateOffer(id) {
  const c = candidates.find(x => x.id === id);
  document.getElementById('modal-title').textContent = `Generate Offer — ${c?.name}`;
  document.getElementById('modal-body').innerHTML = `
  <div class="form-row">
    <div class="form-group"><label>Candidate</label><input id="of-name" value="${esc(c?.name||'')}"/></div>
    <div class="form-group"><label>Position</label><input id="of-pos" value="${esc(c?.job_title||'')}"/></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Start Date</label><input id="of-start" type="date"/></div>
    <div class="form-group"><label>Gross Salary (EGP)</label><input id="of-salary" placeholder="e.g. 25,000"/></div>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Department</label><input id="of-dept" placeholder="e.g. Technology"/></div>
    <div class="form-group"><label>Reports To</label><input id="of-reports" placeholder="e.g. IT Manager"/></div>
  </div>
  <div class="form-group full"><label>Benefits & Terms</label><textarea id="of-terms" placeholder="Health insurance, bonus, transport..."></textarea></div>`;
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="generateOffer(${id})">📄 Generate & Open PDF</button>`;
  openModal();
}

async function generateOffer(id) {
  const name    = document.getElementById('of-name').value;
  const pos     = document.getElementById('of-pos').value;
  const start   = document.getElementById('of-start').value;
  const salary  = document.getElementById('of-salary').value;
  const dept    = document.getElementById('of-dept').value;
  const reports = document.getElementById('of-reports').value;
  const terms   = document.getElementById('of-terms').value;
  const today   = new Date().toLocaleDateString('en-GB', {day:'numeric',month:'long',year:'numeric'});
  await CandidatesAPI.createOffer(id, { position:pos, department:dept, salary, start_date:start, reports_to:reports, benefits:terms });
  const w = window.open('', '_blank');
  w.document.write(`<!DOCTYPE html><html><head><meta charset="UTF-8"/><style>body{font-family:Georgia,serif;max-width:700px;margin:40px auto;color:#111;line-height:1.7}h1{font-size:22px}.header{text-align:center;border-bottom:2px solid #1a1a2e;padding-bottom:20px;margin-bottom:30px}.co{font-size:13px;color:#555;letter-spacing:1px;text-transform:uppercase}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:20px}.item .lbl{font-size:11px;color:#777;text-transform:uppercase;letter-spacing:.5px}.item .val{font-size:15px;font-weight:bold}.footer{margin-top:60px;border-top:1px solid #ccc;padding-top:20px;display:grid;grid-template-columns:1fr 1fr;gap:40px}.sig{border-top:1px solid #999;margin-top:40px;padding-top:6px;font-size:12px;color:#777}@media print{body{margin:20px}}</style></head><body>
  <div class="header"><div class="co">Export Credit Guarantee — EGE</div><h1>Official Job Offer Letter</h1><p style="font-size:13px;color:#777">Date: ${esc(today)}</p></div>
  <p>Dear <strong>${esc(name)}</strong>,</p>
  <p>We are pleased to offer you the position of <strong>${esc(pos)}</strong> at Export Credit Guarantee (EGE). After a thorough selection process, we are confident that you will be a valuable addition to our team.</p>
  <div class="grid">
    <div class="item"><div class="lbl">Position</div><div class="val">${esc(pos)}</div></div>
    <div class="item"><div class="lbl">Department</div><div class="val">${esc(dept||'—')}</div></div>
    <div class="item"><div class="lbl">Start Date</div><div class="val">${esc(start||'To be confirmed')}</div></div>
    <div class="item"><div class="lbl">Reports To</div><div class="val">${esc(reports||'—')}</div></div>
    <div class="item"><div class="lbl">Monthly Gross Salary</div><div class="val">EGP ${esc(salary||'—')}</div></div>
    <div class="item"><div class="lbl">Employment Type</div><div class="val">Full-Time</div></div>
  </div>
  ${terms?`<p><strong>Benefits & Terms:</strong> ${esc(terms)}</p>`:''}
  <p>This offer is contingent upon successful completion of all pre-employment requirements. Please confirm your acceptance within 5 days.</p>
  <div class="footer"><div><div class="sig">HR Manager Signature & Date</div></div><div><div class="sig">Candidate Acceptance & Date</div></div></div>
  <script>window.print()<\/script></body></html>`);
  w.document.close();
  closeModalDirect();
  showToast('📄 Offer PDF opened — Print → Save as PDF', 'info');
  softRefresh();
}

// ── BULK SELECTION ────────────────────────────────────────
function toggleSelectAll(chk) {
  document.querySelectorAll('.row-chk').forEach(c => {
    c.checked = chk.checked;
    const id = parseInt(c.closest('tr').id.replace('row-',''));
    if (chk.checked) selectedIds.add(id); else selectedIds.delete(id);
  });
  updateBulkBar();
}
function toggleSelect(id, chk) {
  if (chk.checked) selectedIds.add(id); else selectedIds.delete(id);
  updateBulkBar();
}
function updateBulkBar() {
  const bar = document.getElementById('bulk-bar');
  const cnt = document.getElementById('bulk-count');
  if (!bar) return;
  if (selectedIds.size > 0) {
    bar.style.display = 'flex';
    cnt.textContent   = `${selectedIds.size} selected`;
  } else {
    bar.style.display = 'none';
  }
}

function openBulkMove() {
  if (!selectedIds.size) return;
  document.getElementById('modal-title').textContent = `Move ${selectedIds.size} Candidates`;
  document.getElementById('modal-body').innerHTML = `
  <p class="text-sm text-muted" style="margin-bottom:16px">Select the new stage for all ${selectedIds.size} selected candidates:</p>
  <div style="display:flex;flex-direction:column;gap:8px">
    ${STAGES.map(s => `<div class="candidate-card" style="cursor:pointer" onclick="executeBulkMove('${s.id}')">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:10px;height:10px;border-radius:50%;background:${s.color}"></div>
        <span class="bold text-sm">${s.name}</span>
      </div>
    </div>`).join('')}
    <div style="height:1px;background:var(--border);margin:4px 0"></div>
    <div class="candidate-card" style="cursor:pointer;border-color:var(--red)" onclick="executeBulkMove('rejected')">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:10px;height:10px;border-radius:50%;background:var(--red)"></div>
        <span class="bold text-sm" style="color:var(--red)">Reject All Selected</span>
      </div>
    </div>
  </div>`;
  document.getElementById('modal-footer').innerHTML = `<button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>`;
  openModal();
}

async function executeBulkMove(stage) {
  closeModalDirect();
  const ids = [...selectedIds];
  showToast(`Moving ${ids.length} candidates...`, 'info');
  await Promise.all(ids.map(id => CandidatesAPI.move(id, stage)));
  showToast(`✅ ${ids.length} candidates moved to ${STAGES.find(s=>s.id===stage)?.name||stage}`, 'success');
  softRefresh();
}

async function openBulkNotif() {
  if (!selectedIds.size) return;
  const names = [...selectedIds].map(id => candidates.find(c=>c.id===id)?.name||'').join(', ');
  // Ensure templates are loaded
  if (typeof _dbTemplates === 'undefined' || !_dbTemplates.length) {
    try {
      const res = await fetch('/api/templates', { credentials: 'include' });
      const j = await res.json();
      window._dbTemplates = j.success ? (j.data || []) : [];
    } catch(e) { window._dbTemplates = window._dbTemplates || []; }
  }
  // Build template options from DB
  const bulkKeys = ['reject','test','reminder','sms_reminder','wa_reminder'];
  let tmplOpts = '<option value="custom">Custom Message</option>';
  bulkKeys.forEach(k => {
    const t = (window._dbTemplates || []).find(dt => dt.key === k);
    if (t) tmplOpts += `<option value="${t.key}">${t.subject}</option>`;
  });
  document.getElementById('modal-title').textContent = `Notify ${selectedIds.size} Candidates`;
  document.getElementById('modal-body').innerHTML = `
  <div style="background:var(--surface2);border-radius:var(--r-sm);padding:10px 12px;margin-bottom:14px;font-size:12px;color:var(--text2)">
    Sending to: <strong>${esc(names)}</strong>
  </div>
  <div class="form-row">
    <div class="form-group"><label>Channel</label>
      <select id="bn-type"><option value="email">📧 Email</option><option value="sms">💬 SMS</option><option value="whatsapp">📱 WhatsApp</option></select>
    </div>
    <div class="form-group"><label>Template</label>
      <select id="bn-tmpl" onchange="fillBulkTemplate()">${tmplOpts}</select>
    </div>
  </div>
  <div class="form-group" style="margin-bottom:12px"><label>Subject</label><input id="bn-subject" value=""/></div>
  <div class="form-group"><label>Message (use [Name] for candidate name)</label>
    <textarea id="bn-body" rows="5">Dear [Name],</textarea>
  </div>`;
  document.getElementById('modal-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="executeBulkNotif()">Send to ${selectedIds.size} Candidates</button>`;
  openModal();
}

function fillBulkTemplate() {
  const t = document.getElementById('bn-tmpl').value;
  if (t === 'custom') {
    document.getElementById('bn-subject').value = '';
    document.getElementById('bn-body').value    = '';
    return;
  }
  const tpl = typeof _dbTemplates !== 'undefined' ? _dbTemplates.find(dt => dt.key === t) : null;
  if (tpl) {
    const vals = makeNotifFields();
    vals.name = '[Name]'; vals.position = '[Position]';
    document.getElementById('bn-subject').value = fillTemplate(tpl.subject, vals);
    document.getElementById('bn-body').value    = fillTemplate(tpl.body, vals);
  }
}

async function executeBulkNotif() {
  const channel = document.getElementById('bn-type').value;
  const title   = document.getElementById('bn-subject').value;
  const bodyTpl = document.getElementById('bn-body').value;
  if (!title) { showToast('Subject required', 'warning'); return; }
  const ids = [...selectedIds];
  closeModalDirect();
  showToast(`Sending to ${ids.length} candidates...`, 'info');
  await Promise.all(ids.map(id => {
    const c = candidates.find(x => x.id === id);
    const vals = makeNotifFields(c);
    let t = fillTemplate(title, vals);
    let b = fillTemplate(bodyTpl, vals);
    t = t.replace(/\[Name\]/g, esc(c?.name||'')).replace(/\[Position\]/g, esc(c?.job_title||'')).replace(/\[Company\]/g, 'Export Credit Guarantee (EGE)');
    b = b.replace(/\[Name\]/g, esc(c?.name||'')).replace(/\[Position\]/g, esc(c?.job_title||'')).replace(/\[Company\]/g, 'Export Credit Guarantee (EGE)');
    b = b.replace(/\[name\]/g, esc(c?.name||'')).replace(/\[position\]/g, esc(c?.job_title||''));
    return NotifAPI.send({candidate_id: id, channel, title: t, body: b, sent: true});
  }));
  showToast(`✅ Notifications sent to ${ids.length} candidates`, 'success');
  softRefresh();
}

function exportCandidates() {
  // Let the backend handle this
  location.href = `/api/export/candidates`;
}

function searchCandidates(v) { 
  clearTimeout(window.searchTimeout);
  window.searchTimeout = setTimeout(async () => {
    const url = new URL(location.href);
    url.searchParams.set('q', v);
    if(!v) url.searchParams.delete('q');
    history.replaceState(null, '', url.toString());
    await softRefresh();
  }, 500);
}

async function setFilter(s) { 
  const url = new URL(location.href);
  url.searchParams.set('stage', s);
  history.replaceState(null, '', url.toString());
  await softRefresh();
}

async function markSent(id) {
  await NotifAPI.markSent(id);
  showToast('Marked as sent', 'success');
  softRefresh();
}

async function sendQuickNotif() {
  const cand_id = parseInt(document.getElementById('qn-cand').value);
  const channel = document.getElementById('qn-type').value;
  const title   = document.getElementById('qn-subject').value.trim();
  const body    = document.getElementById('qn-body').value.trim();
  if (!title) { showToast('Subject is required', 'warning'); return; }
  await NotifAPI.send({ candidate_id: cand_id, channel, title, body, sent: true });
  showToast(`✅ ${channel.toUpperCase()} sent`, 'success');
  softRefresh();
}

boot();
