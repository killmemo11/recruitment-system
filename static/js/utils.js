/**
 * RecruitFlow — Utilities
 * Connection check.
 */

// ── Connection check ───────────────────────────────────────
async function checkConnection() {
  try {
    const r = await fetch('/api/jobs', { cache: 'no-store' });
    return r.status !== 0;
  } catch {
    return false;
  }
}
