/**
 * RecruitFlow — Auth & Session
 */

let currentUser = null;

async function requireLogin() {
  console.log('[AUTH] requireLogin() called — checking /api/auth/me');
  try {
    const r = await fetch('/api/auth/me', {
      credentials: 'include',
      cache: 'no-store',
      headers: { 'Cache-Control': 'no-cache' }
    });

    console.log('[AUTH] /api/auth/me status:', r.status);

    if (r.status === 401) {
      console.warn('[AUTH] 401 — not logged in, redirecting to /');
      if (!location.pathname.includes('login') && !location.pathname.endsWith('/')) {
        location.replace('/');
      }
      return null;
    }

    const j = await r.json();
    console.log('[AUTH] /api/auth/me response:', j);

    if (!j.success) {
      console.warn('[AUTH] success=false, redirecting to /');
      location.replace('/');
      return null;
    }
    currentUser = j.data;
    console.log('[AUTH] Logged in as:', currentUser.username, '(', currentUser.role, ')');
    return j.data;
  } catch(e) {
    console.error('[AUTH] /api/auth/me EXCEPTION:', e.message, e);
    // Show error on page instead of silently failing
    const area = document.getElementById('content-area');
    if (area) {
      area.innerHTML = `<div style="text-align:center;padding:80px;color:#f05252">
        <div style="font-size:32px">⚠️</div>
        <div style="margin-top:12px;font-size:15px;font-weight:600">Network Error</div>
        <div style="margin-top:8px;font-size:12px;color:#9ba3b8">${e.message}</div>
        <button onclick="location.reload()" style="margin-top:20px;padding:10px 20px;background:#4f8ef7;color:#fff;border:none;border-radius:8px;cursor:pointer">↻ Retry</button>
      </div>`;
    }
    return null;
  }
}

async function doLogout() {
  try { await AuthAPI.logout(); } catch {}
  location.replace('/');
}

const canEdit   = () => currentUser?.role === 'admin' || currentUser?.user_type === 'hr';
const isAdmin   = () => currentUser?.role === 'admin';
const isManager = () => currentUser?.role !== 'admin' && currentUser?.user_type === 'manager';

function canManageStage(stageKey) {
  if (canEdit()) return true;
  const stages = currentUser?.manage_stages;
  return Array.isArray(stages) && stages.includes(stageKey);
}

function applyRoleUI() {
  if (!currentUser) return;
  const nameEl = document.querySelector('.user-name');
  const roleEl = document.querySelector('.user-role');
  const avatEl = document.querySelector('.avatar');
  if (nameEl) nameEl.textContent = currentUser.name || currentUser.username;
  const label = currentUser.role === 'admin' ? 'ADMIN' : (currentUser.user_type === 'manager' ? 'MANAGER' : 'HR');
  if (roleEl) roleEl.textContent = label;
  if (avatEl) avatEl.textContent = (currentUser.name || currentUser.username).charAt(0).toUpperCase();
  if (isManager()) {
    document.querySelectorAll('.hr-only').forEach(el => el.style.display = 'none');
  }
}

function log(section, msg) {
  const colors = { AUTH: '#a78bfa', DB: '#4f8ef7', BOOT: '#2ec97e', NAV: '#22d3ee', ACTION: '#f5a623', ERROR: '#f05252' };
  const color = colors[section] || '#9ba3b8';
  const time  = new Date().toLocaleTimeString('en-GB');
  console.log(`%c[${time}][${section}] ${msg}`, `color:${color};font-weight:600`);
}
