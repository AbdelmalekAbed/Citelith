export type Connection = 'ready' | 'unavailable' | 'disconnected' | 'error';

const API_BASE = '/api/v1';

export async function checkReadiness(signal: AbortSignal): Promise<Connection> {
  const response = await fetch(`${API_BASE}/health/ready`, { signal, cache: 'no-store' });
  let data: unknown;
  try { data = await response.json(); }
  catch { return 'error'; }
  if (!data || typeof data !== 'object' || !('status' in data)) return 'error';
  if (response.ok && data.status === 'ready') return 'ready';
  if (response.status === 503 && data.status === 'not_ready') return 'unavailable';
  return 'error';
}
