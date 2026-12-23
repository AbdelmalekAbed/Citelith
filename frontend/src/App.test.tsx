import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App as FullApp, ServiceConnection as App } from './App';

describe('foundation connectivity', () => {
  it('announces pending state while a request is unresolved', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    expect(screen.getByRole('status')).toHaveTextContent('Checking connection');
    expect(screen.getByRole('button', { name: 'Checking…' })).toBeDisabled();
  });

  it('connects through the same-origin API and can retry after disconnection', async () => {
    const fetchMock = vi.fn().mockRejectedValueOnce(new TypeError('network'))
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ status: 'ready' }) });
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);
    expect(await screen.findByText('Unable to connect')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Check again' }));
    expect(await screen.findByText('Service available')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenLastCalledWith('/api/v1/health/ready', expect.objectContaining({ cache: 'no-store' }));
  });

  it('distinguishes a reachable but unready service from a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 503, json: async () => ({ status: 'not_ready' }) }));
    render(<App />);
    expect(await screen.findByText('Service not ready')).toBeInTheDocument();
  });

  it('reports an unexpected response without claiming readiness', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ status: 'unexpected' }) }));
    render(<App />);
    expect(await screen.findByText('Connection check failed')).toBeInTheDocument();
  });

  it('treats malformed service data as an error, not a disconnected network', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => { throw new SyntaxError('invalid JSON'); } }));
    render(<App />);
    expect(await screen.findByText('Connection check failed')).toBeInTheDocument();
  });
});

describe('selected file survives a background session recheck (mock HTTP)', () => {
  const user = '10000000-0000-4000-8000-000000000001';
  const space = { id: '20000000-0000-4000-8000-000000000001', name: 'Workspace A', status: 'active', role: 'owner', created_at: '2026-12-01T00:00:00Z' };
  const json = (status: number, data?: unknown) => new Response(data === undefined ? null : JSON.stringify(data), { status });
  let revoked = false;
  function route(me: () => Response) {
    revoked = false;
    const fetch = vi.fn(async (url: string): Promise<Response> => {
      if (revoked && url === `/api/v1/workspaces/${space.id}`) return json(404);
      if (revoked && url === '/api/v1/workspaces') return json(200, { items: [], next_cursor: null });
      if (url === '/api/v1/health/ready') return json(200, { status: 'ready' });
      if (url === '/api/v1/auth/me') return me();
      if (url === `/api/v1/workspaces/${space.id}/documents`) return json(200, { items: [], next_cursor: null });
      if (url === `/api/v1/workspaces/${space.id}`) return json(200, space);
      if (url === '/api/v1/workspaces') return json(200, { items: [space], next_cursor: null });
      throw new Error('Unexpected request ' + url);
    });
    vi.stubGlobal('fetch', fetch);
    return fetch;
  }
  const meCalls = (fetch: ReturnType<typeof route>) => fetch.mock.calls.filter(call => call[0] === '/api/v1/auth/me').length;
  async function chooseFile() {
    history.replaceState(null, '', `/#account=${user}&workspace=${space.id}`);
    render(<FullApp />);
    await screen.findByText('No accessible documents yet.');
    fireEvent.click(screen.getByRole('button',{name:'Upload document'}));
    fireEvent.change(await screen.findByLabelText('Choose a document'), { target: { files: [new File(['hello'], 'notes.md', { type: 'text/markdown' })] } });
    expect(screen.getByRole('button', { name: 'Upload original' })).toBeEnabled();
  }
  afterEach(() => { cleanup(); history.replaceState(null, '', '/'); });

  it('keeps the chosen file when focus returns from the native file picker', async () => {
    const fetch = route(() => json(200, { id: user }));
    await chooseFile();
    const before = meCalls(fetch);
    await act(async () => { window.dispatchEvent(new Event('focus')); });
    await waitFor(() => expect(meCalls(fetch)).toBe(before + 1));
    await act(async () => { await Promise.resolve(); });
    expect(screen.getByRole('button', { name: 'Upload original' })).toBeEnabled();
    expect((screen.getByLabelText('Choose a document') as HTMLInputElement).files?.[0]?.name).toBe('notes.md');
    expect(fetch.mock.calls.filter(call => call[0] === `/api/v1/workspaces/${space.id}`).length).toBeGreaterThan(1); // still reauthorized
  });

  it('still removes a workspace whose access was revoked when focus returns', async () => {
    route(() => json(200, { id: user }));
    await chooseFile();
    revoked = true;
    await act(async () => { window.dispatchEvent(new Event('focus')); });
    expect(await screen.findByText('That workspace is no longer available. Choose another workspace.')).toBeInTheDocument();
    expect(screen.queryByLabelText('Choose a document')).not.toBeInTheDocument();
  });

  it('still conceals workspace documents when the focus recheck finds the session ended', async () => {
    let status = 200;
    route(() => status === 200 ? json(200, { id: user }) : json(401));
    await chooseFile();
    status = 401;
    await act(async () => { window.dispatchEvent(new Event('focus')); });
    expect(await screen.findByText('Your session has ended. Sign in to continue.')).toBeInTheDocument();
    expect(screen.queryByLabelText('Choose a document')).not.toBeInTheDocument();
    expect(screen.getByText('Sign in to continue to Citelith.')).toBeVisible();
    expect(screen.queryByText(space.name)).not.toBeInTheDocument();
  });
});
