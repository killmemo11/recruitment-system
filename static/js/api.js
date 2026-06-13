/**
 * RecruitFlow — API Client
 * Core HTTP wrapper used by all pages.
 */

async function apiFetch(method, path, body) {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
  const opts = {
    method,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(csrfToken && method !== 'GET' ? { 'X-CSRFToken': csrfToken } : {})
    },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);
  const r = await fetch('/api' + path, opts);
  let j;
  try { j = await r.json(); } catch { throw new Error(`Server error (${r.status})`); }
  if (!j.success) throw new Error(j.error || 'Request failed');
  return j.data;
}

const http = {
  get:  (path)       => apiFetch('GET',    path),
  post: (path, body) => apiFetch('POST',   path, body),
  put:  (path, body) => apiFetch('PUT',    path, body),
  del:  (path)       => apiFetch('DELETE', path),
};

const CandidatesAPI = {
  // Unwrap .data because backend returns { data: [...], pagination: {...} }
  list:        (p={})     => { const q=new URLSearchParams(p).toString(); return apiFetch('GET','/candidates'+(q?'?'+q:'')).then(r => Array.isArray(r) ? r : (r.data || r)); },
  get:         (id)       => http.get(`/candidates/${id}`),
  add:         (d)        => http.post('/candidates', d),
  update:      (id,d)     => http.put(`/candidates/${id}`, d),
  delete:      (id)       => http.del(`/candidates/${id}`),
  move:        (id,s,n)   => http.post(`/candidates/${id}/move`, {stage:s,note:n}),
  scorecard:   (id,d)     => http.post(`/candidates/${id}/scorecards`, d),
  submitTest:  (id,d)     => http.post(`/candidates/${id}/test`, d),
  createOffer: (id,d)     => http.post(`/candidates/${id}/offer`, d),
  attachCV:    (id,d)     => http.post(`/candidates/${id}/cv`, d),
};

const JobsAPI = {
  // Unwrap .data because backend returns { data: [...], pagination: {...} }
  list:    ()                  => http.get('/jobs').then(r => Array.isArray(r) ? r : (r.data || r)),
  add:     (d)                 => http.post('/jobs', d),
  update:  (id,d)              => http.put(`/jobs/${id}`,d),
  delete:  (id)                => http.del(`/jobs/${id}`),
  toggleStatus: (id, status)   => http.put(`/jobs/${id}`, {status}),
};

const NotifAPI = {
  // Unwrap .data because backend returns { data: [...], pagination: {...} }
  list:     ()    => http.get('/notifications').then(r => Array.isArray(r) ? r : (r.data || r)),
  send:     (d)   => http.post('/notifications', d),
  markSent: (id)  => http.post(`/notifications/${id}/sent`, {}),
};

const AnalyticsAPI = {
  overview:  () => http.get('/analytics/overview'),
  pipeline:  () => http.get('/analytics/pipeline'),
  positions: () => http.get('/analytics/positions'),
};

const PublicAPI = {
  apply:     (d)   => http.post('/apply', d),
  track:     (em)  => apiFetch('GET', `/track/${encodeURIComponent(em)}`).then(r => Array.isArray(r) ? r : (r.data || r)),
  questions: (cat) => apiFetch('GET', `/questions?category=${cat}`),
};

const AuthAPI = {
  login:  (u,p) => http.post('/auth/login', {username:u,password:p}),
  logout: ()    => http.post('/auth/logout', {}),
  me:     ()    => http.get('/auth/me'),
  users:  ()    => http.get('/auth/users'),
  addUser:(d)   => http.post('/auth/users', d),
  changePw:(d)  => http.post('/auth/change-password', d),
};

const InterviewsAPI = {
  schedule:    (d)        => http.post('/interviews/schedule', d),
  upcoming:    ()         => http.get('/interviews/upcoming'),
  forCandidate:(cid)      => http.get(`/interviews/candidate/${cid}`),
  setStatus:   (iid, s)   => http.put(`/interviews/${iid}/status`, {status: s}),
};
