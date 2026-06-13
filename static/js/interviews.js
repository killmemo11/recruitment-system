let interviews = [];
let currentEvalInterviewId = null;

async function boot() {
  await loadInterviews();
}

async function loadInterviews() {
  try {
    interviews = await InterviewsAPI.upcoming();
  } catch(e) {
    interviews = [];
  }
  renderInterviews('all');
}

function renderInterviews(filter) {
  const el = document.getElementById('interviews-list');
  const filtered = filter === 'all' ? interviews : interviews.filter(i => i.stage === filter);
  if (!filtered.length) {
    el.innerHTML = '<div class="empty-state" style="margin-top:40px"><div class="icon">🗓️</div><p>No interviews found</p></div>';
    return;
  }
  el.innerHTML = filtered.map(i => {
    const statusLabel = i.status === 'completed' ? '✓ Completed' : i.status === 'cancelled' ? '✕ Cancelled' : '📅 Scheduled';
    const statusColor = i.status === 'completed' ? 'var(--green)' : i.status === 'cancelled' ? 'var(--red)' : 'var(--accent)';
    const isPast = i.status !== 'scheduled';
    return `<div class="card" style="padding:16px;margin-bottom:10px;border-left:4px solid ${stageColor(i.stage)};opacity:${isPast?'.7':'1'}">
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">${esc(i.candidate_name)}</div>
          <div style="font-size:12px;color:var(--text3)">${esc(i.job_title)}</div>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span class="chip chip-blue">${stageLabel(i.stage)}</span>
          <span class="chip ${i.type==='online'?'chip-green':'chip-amber'}">${i.type==='online'?'🌐 Online':'🏢 In-person'}</span>
          <span style="font-size:13px;font-weight:500">${i.date}</span>
          <span style="font-size:13px">${i.time.substring(0,5)}</span>
          <span style="font-size:12px;color:var(--text3)">${i.duration} min</span>
          <span style="font-size:12px;font-weight:500;color:${statusColor}">${statusLabel}</span>
          ${i.candidate_status === 'accepted' ? `<span class="chip chip-green">✅ Attending</span>` : ''}
          ${i.candidate_status === 'declined' ? `<span class="chip" style="background:#fee2e2;color:#ef4444">❌ Declined</span>` : ''}
          ${(!i.candidate_status && i.status === 'scheduled') ? `<span class="chip chip-blue">⏳ Awaiting</span>` : ''}
        </div>
        <div style="display:flex;gap:6px">
          ${i.status === 'scheduled' ? `<button class="btn btn-ghost btn-sm" onclick="openEvalModal(${i.id}, ${i.candidate_id})">📋 Evaluate</button>` : ''}
          ${i.status === 'scheduled' ? `<button class="btn btn-ghost btn-sm" onclick="cancelInterview(${i.id})">✕ Cancel</button>` : ''}
        </div>
      </div>
      ${i.meeting_link ? `<div style="margin-top:8px;font-size:12px"><span style="color:var(--text3)">Link:</span> <a href="${esc(i.meeting_link)}" target="_blank">${esc(i.meeting_link)}</a></div>` : ''}
      ${i.address ? `<div style="margin-top:8px;font-size:12px"><span style="color:var(--text3)">Address:</span> ${esc(i.address)}${i.dress_code ? ` · Dress Code: <strong>${esc(i.dress_code)}</strong>` : ''}</div>` : ''}
      ${i.notes ? `<div style="margin-top:6px;font-size:12px;color:var(--text3);font-style:italic">${esc(i.notes)}</div>` : ''}
    </div>`;
  }).join('');
}

function stageLabel(s) {
  return {phone:'Phone Int.',first:'1st Interview',second:'2nd Interview',third:'3rd Interview'}[s]||s;
}

function stageColor(s) {
  return {phone:'#a78bfa',first:'#4f8ef7',second:'#f5a623',third:'#7eb5ff'}[s]||'#22d3ee';
}

function setInterviewFilter(f) {
  document.querySelectorAll('#filter-tabs .filter-btn').forEach(b => b.classList.toggle('active', b.dataset.filter === f));
  renderInterviews(f);
}

async function cancelInterview(iid) {
  if (!confirm('Cancel this interview?')) return;
  try {
    await InterviewsAPI.setStatus(iid, 'cancelled');
    showToast('Interview cancelled', 'info');
    await loadInterviews();
  } catch(e) {
    showToast('Error: ' + e.message, 'error');
  }
}

// ── EVALUATION MODAL ─────────────────────────────────────

function openEvalModal(iid, cid) {
  currentEvalInterviewId = iid;
  const interview = interviews.find(i => i.id === iid);
  if (!interview) return;
  document.getElementById('eval-title').textContent = `📋 Evaluate — ${esc(interview.candidate_name)}`;
  document.getElementById('eval-body').innerHTML = `
    <p style="font-size:13px;color:var(--text3);margin-bottom:16px">${stageLabel(interview.stage)} · ${interview.date}</p>
    <div class="form-row">
      <div class="form-group"><label>Communication (0-100)</label>
        <input type="range" id="ev-comm" min="0" max="100" value="70" oninput="document.getElementById('ev-comm-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="ev-comm-val">70%</div>
      </div>
      <div class="form-group"><label>English Level (0-100)</label>
        <input type="range" id="ev-eng" min="0" max="100" value="70" oninput="document.getElementById('ev-eng-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="ev-eng-val">70%</div>
      </div>
    </div>
    <div class="form-row">
      <div class="form-group"><label>Experience (0-100)</label>
        <input type="range" id="ev-exp" min="0" max="100" value="70" oninput="document.getElementById('ev-exp-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="ev-exp-val">70%</div>
      </div>
      <div class="form-group"><label>Confidence (0-100)</label>
        <input type="range" id="ev-conf" min="0" max="100" value="70" oninput="document.getElementById('ev-conf-val').textContent=this.value+'%'"/>
        <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="ev-conf-val">70%</div>
      </div>
    </div>
    <div class="form-group"><label>Overall Score (0-100)</label>
      <input type="range" id="ev-overall" min="0" max="100" value="70" oninput="document.getElementById('ev-overall-val').textContent=this.value+'%'"/>
      <div style="font-size:11px;color:var(--accent);text-align:center;margin-top:2px" id="ev-overall-val">70%</div>
    </div>
    <div class="form-group"><label>Decision</label>
      <select id="ev-decision">
        <option value="pass">✅ Pass</option>
        <option value="fail">❌ Fail</option>
        <option value="pending">⏳ Pending</option>
      </select>
    </div>
    <div class="form-group"><label>Notes</label><textarea id="ev-notes" rows="3" placeholder="Strengths, weaknesses, observations..."></textarea></div>`;
  document.getElementById('eval-footer').innerHTML = `
    <button class="btn btn-ghost" onclick="closeEvalModalDirect()">Cancel</button>
    <button class="btn btn-primary" onclick="submitEvaluation(${cid})">💾 Save Evaluation</button>`;
  openEvalModal();
}

function openEvalModal() {
  document.getElementById('eval-overlay').classList.add('open');
}

function closeEvalModal(e) {
  if (e.target === document.getElementById('eval-overlay')) closeEvalModalDirect();
}

function closeEvalModalDirect() {
  document.getElementById('eval-overlay').classList.remove('open');
}

async function submitEvaluation(cid) {
  const iid = currentEvalInterviewId;
  const comm = parseInt(document.getElementById('ev-comm').value) || 0;
  const eng = parseInt(document.getElementById('ev-eng').value) || 0;
  const exp = parseInt(document.getElementById('ev-exp').value) || 0;
  const conf = parseInt(document.getElementById('ev-conf').value) || 0;
  const overall = parseInt(document.getElementById('ev-overall').value) || 0;
  const decision = document.getElementById('ev-decision').value;
  const notes = document.getElementById('ev-notes').value;
  const userName = (typeof currentUser !== 'undefined' && currentUser) ? (currentUser.name || currentUser.username) : 'HR';
  try {
    const interview = interviews.find(i => i.id === iid);
    const stageLabel = {phone:'Phone Interview',first:'1st Interview',second:'2nd Interview',third:'3rd Interview'}[interview?.stage] || 'Interview';
    await CandidatesAPI.scorecard(cid, {
      interview: stageLabel, decision, comm,
      technical: Math.round((exp+overall)/2),
      fit: Math.round((conf+eng)/2),
      overall: Math.round((comm+eng+exp+conf+overall)/5),
      notes, interviewer: userName
    });
    await InterviewsAPI.setStatus(iid, 'completed');
    showToast('✅ Evaluation saved!', 'success');
    closeEvalModalDirect();
    await loadInterviews();
  } catch(e) {
    showToast('Error: ' + e.message, 'error');
  }
}

boot();
