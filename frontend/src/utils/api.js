/**
 * api.js — typed wrappers around all backend REST endpoints.
 * Base URL is read from the Vite env variable VITE_API_BASE_URL,
 * defaulting to localhost:8000 for development.
 */

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function post(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}

async function get(path, params = {}) {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null)
  ).toString();
  const url = qs ? `${BASE}${path}?${qs}` : `${BASE}${path}`;
  const res = await fetch(url);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}

export const api = {
  health: () => get('/api/health'),

  niftyData: (startDate, endDate) =>
    get('/api/nifty-data', { start_date: startDate, end_date: endDate }),

  simulateSip: (payload) => post('/api/simulate/sip', payload),

  simulateLumpsumVsSip: (payload) => post('/api/simulate/lumpsum-vs-sip', payload),

  simulateMonteCarlo: (payload) => post('/api/simulate/monte-carlo', payload),

  goalPlanner: (payload) => post('/api/goal-planner', payload),

  saveScenario:   (payload)     => post('/api/scenarios', payload),
  listScenarios:  ()            => get('/api/scenarios'),
  getScenario:    (id)          => get(`/api/scenarios/${id}`),
  deleteScenario: async (id) => {
    const res = await fetch(`${BASE}/api/scenarios/${id}`, { method: 'DELETE' });
    if (!res.ok && res.status !== 204) throw new Error('Delete failed');
  },
};
