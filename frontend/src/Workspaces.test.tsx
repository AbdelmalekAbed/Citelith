import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SessionClient } from './api/session';
import { WorkspacesClient } from './api/workspaces';
import { Workspaces } from './Workspaces';
const user = '10000000-0000-4000-8000-000000000001';
const other = '10000000-0000-4000-8000-000000000002';
const a = { id: '20000000-0000-4000-8000-000000000001', name: 'Workspace A', status: 'active', role: 'owner', created_at: '2026-12-01T00:00:00Z' };
const b = { ...a, id: '20000000-0000-4000-8000-000000000002', name: 'Workspace B', role: 'member' };
const response = (status: number, data?: unknown) => new Response(data === undefined ? null : JSON.stringify(data), { status });
const page = (items: unknown[], next_cursor: string | null = null) => response(200, { items, next_cursor });
const csrf = () => response(200, { csrf_token: 'c'.repeat(43) });
const instances: [SessionClient, WorkspacesClient][] = [];
function setup(...responses: (Response | Error | Promise<Response>)[]) {
  const fetch = vi.fn(async (_url: string, _options?: RequestInit): Promise<Response> => {
    const item = responses.shift();
    if (item instanceof Error) throw item;
    if (!item) throw new Error('Unexpected request');
    return item;
  });
  vi.stubGlobal('fetch', fetch);
  const session = new SessionClient(), client = new WorkspacesClient(session);
  instances.push([session, client]); session.start(); client.start(); render(<Workspaces client={client} />);
  return { fetch, session, client };
}
const me = () => response(200, { id: user });
async function create(name = 'Workspace A') {
  fireEvent.click(await screen.findByRole('button', { name: 'Create workspace' }));
  fireEvent.change(screen.getByLabelText('Workspace name'), { target: { value: name } });
  fireEvent.submit(screen.getByRole('form', { name: 'Create workspace' }));
}
const posts = (fetch: ReturnType<typeof vi.fn>) => fetch.mock.calls.filter(call => (call[1] as RequestInit)?.method === 'POST');
afterEach(() => { cleanup(); for (const [session, client] of instances.splice(0)) { client.stop(); session.stop(); } history.replaceState(null, '', '/'); });

describe('workspace client/UI (mock HTTP)', () => {
  it('shows a verified empty list without inventing workspaces', async () => {
    setup(me(), page([]));
    expect(await screen.findByText('Your first workspace starts here.')).toBeInTheDocument();
    expect(screen.queryByLabelText('Selected workspace')).not.toBeInTheDocument();
  });
  it('renders multiple workspaces and verifies selection and switching', async () => {
    setup(me(), page([a, b]), response(200, a), response(200, b));
    fireEvent.click(await screen.findByRole('button', { name: 'Select workspace Workspace A' }));
    expect(await screen.findByRole('heading', { name: a.name })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Switch workspace' }));
    expect(screen.getByRole('group', { name: 'Available workspaces' })).toHaveFocus();
    fireEvent.click(screen.getByRole('button', { name: 'Select workspace Workspace B' }));
    expect(await screen.findByRole('heading', { name: b.name })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: a.name })).not.toBeInTheDocument();
  });
  it('conceals malformed workspace/role data behind a generic error', async () => {
    setup(me(), page([{ ...a, role: ['owner'] }]));
    expect(await screen.findByRole('alert')).toHaveTextContent('could not verify your workspaces');
    expect(screen.queryByText(a.name)).not.toBeInTheDocument();
  });
  it('uses server detail before restoring a matching-identity URL preference', async () => {
    history.replaceState(null, '', `/#account=${user}&workspace=${b.id}`);
    const { fetch } = setup(me(), page([a, b]), response(200, b));
    expect(await screen.findByRole('heading', { name: b.name })).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith('/api/v1/workspaces/' + b.id, expect.any(Object));
  });
  it('rejects another identity preference without requesting its details', async () => {
    history.replaceState(null, '', `/#account=${other}&workspace=${b.id}`);
    const { fetch } = setup(me(), page([]));
    await screen.findByText('Your first workspace starts here.');
    expect(fetch).not.toHaveBeenCalledWith('/api/v1/workspaces/' + b.id, expect.anything());
    expect(location.hash).toBe('');
  });
  it('reauthorizes same-document URL selectors and never trusts their account/role claims', async () => {
    setup(me(), page([a,b]), page([]), response(404), page([]));
    await screen.findByRole('button', { name: 'Select workspace Workspace A' });
    history.replaceState(null, '', `/#account=${user}&workspace=${a.id}`);
    act(() => window.dispatchEvent(new HashChangeEvent('hashchange')));
    expect(await screen.findByText(/no longer available/)).toBeInTheDocument();
    expect(screen.queryByText(a.name)).not.toBeInTheDocument();
  });
  it('refreshes a rejected CSRF once while preserving the creation key and body', async () => {
    const { fetch } = setup(me(), page([]), csrf(), response(403), csrf(), response(201,a), page([a]), response(200,a));
    await screen.findByText('Your first workspace starts here.'); await create();
    await screen.findByRole('heading', { name: a.name });
    const attempts = posts(fetch).map(call => call[1] as RequestInit);
    expect(attempts).toHaveLength(2); expect(attempts[0].headers).toEqual(attempts[1].headers); expect(attempts[0].body).toBe(attempts[1].body);
  });
  it('validates native required name and client whitespace before creating', async () => {
    const { fetch } = setup(me(), page([])); await screen.findByText('Your first workspace starts here.');
    fireEvent.click(screen.getByRole('button', { name: 'Create workspace' }));
    const field = screen.getByLabelText('Workspace name'); field.focus(); expect(field).toHaveFocus(); expect(field).toBeRequired();
    fireEvent.submit(screen.getByRole('form', { name: 'Create workspace' }));
    fireEvent.change(field, { target: { value: '   ' } }); fireEvent.submit(screen.getByRole('form', { name: 'Create workspace' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter a workspace name'); expect(posts(fetch)).toHaveLength(0);
  });
  it('creates with UUID/key/CSRF and verifies selection from the server', async () => {
    const { fetch } = setup(me(), page([]), csrf(), response(201, a), page([a]), response(200, a));
    await screen.findByText('Your first workspace starts here.'); await create();
    expect(await screen.findByRole('heading', { name: a.name })).toBeInTheDocument();
    const options = posts(fetch)[0][1] as RequestInit;
    expect((options.headers as Record<string,string>)['Idempotency-Key']).toMatch(/^[0-9a-f-]{36}$/);
    expect((options.headers as Record<string,string>)['X-CSRF-Token']).toBe('c'.repeat(43));
    expect(options.body).toBe(JSON.stringify({ name: a.name }));
    expect(location.hash).not.toContain('request=');
  });
  it('keeps the original key/body across a lost response and an explicit retry', async () => {
    const { fetch } = setup(me(), page([]), csrf(), new TypeError('lost'), csrf(), response(200, a), page([a]), response(200, a));
    await screen.findByText('Your first workspace starts here.'); await create();
    expect(await screen.findByRole('alert')).toHaveTextContent('Creation could not be confirmed');
    expect(posts(fetch)).toHaveLength(1); expect(location.hash).toContain('request=');
    fireEvent.click(screen.getByRole('button', { name: 'Retry original creation' }));
    await screen.findByRole('heading', { name: a.name });
    const calls = posts(fetch).map(call => call[1] as RequestInit);
    expect(calls).toHaveLength(2); expect(calls[0].headers).toEqual(calls[1].headers); expect(calls[0].body).toBe(calls[1].body);
  });
  it('retains the same key over refresh without storing a name or role', async () => {
    const key = crypto.randomUUID(); history.replaceState(null, '', `/#account=${user}&request=${key}`);
    const { fetch } = setup(me(), page([]), csrf(), response(200, a), page([a]), response(200, a));
    await screen.findByRole('heading', { name: 'Review your previous creation' });
    fireEvent.change(screen.getByLabelText('Original workspace name'), { target: { value: a.name } });
    fireEvent.submit(screen.getByRole('form', { name: 'Retry workspace creation' }));
    await screen.findByRole('heading', { name: a.name });
    expect(((posts(fetch)[0][1] as RequestInit).headers as Record<string,string>)['Idempotency-Key']).toBe(key);
    expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
    expect(location.hash).not.toContain(a.name); expect(location.hash).not.toContain('owner');
  });
  it('checks available workspaces after ambiguity without replaying POST', async () => {
    const { fetch } = setup(me(), page([]), csrf(), new Error('network'), page([]));
    await screen.findByText('Your first workspace starts here.'); await create(); await screen.findByRole('alert');
    const key = location.hash;
    fireEvent.click(screen.getByRole('button', { name: 'Check available workspaces' }));
    await screen.findByText('Your first workspace starts here.'); expect(posts(fetch)).toHaveLength(1); expect(location.hash).toBe(key);
  });
  it.each([403, 409, 422, 500])('handles creation HTTP %i without a fresh-key replay', async status => {
    const remaining = status === 403 ? [csrf(), response(403)] : [];
    const { fetch } = setup(me(), page([]), csrf(), response(status), ...remaining);
    await screen.findByText('Your first workspace starts here.'); await create(); await screen.findByRole('alert');
    expect(screen.queryByRole('heading', { name: a.name })).not.toBeInTheDocument();
    expect(posts(fetch)).toHaveLength(status === 403 ? 2 : 1);
    if (status === 403) expect((posts(fetch)[0][1] as RequestInit).body).toBe((posts(fetch)[1][1] as RequestInit).body);
  });
  it('creates a new key only after an explicit separate-intent confirmation', async () => {
    const { fetch } = setup(me(), page([]), csrf(), new Error('lost'), csrf(), response(201, a), page([a]), response(200, a));
    await screen.findByText('Your first workspace starts here.'); await create(); await screen.findByRole('alert');
    const start = screen.getByRole('button', { name: 'Start separate creation' }); expect(start).toBeDisabled();
    fireEvent.click(screen.getByLabelText('I intend to create a separate workspace')); fireEvent.click(start);
    fireEvent.change(screen.getByLabelText('Workspace name'), { target: { value: a.name } }); fireEvent.submit(screen.getByRole('form', { name: 'Create workspace' }));
    await screen.findByRole('heading', { name: a.name });
    expect(((posts(fetch)[0][1] as RequestInit).headers as Record<string,string>)['Idempotency-Key']).not.toBe(((posts(fetch)[1][1] as RequestInit).headers as Record<string,string>)['Idempotency-Key']);
  });
  it('prevents duplicate submissions while a creation is unresolved', async () => {
    let release: (value: Response) => void = () => {};
    const pending = new Promise<Response>(resolve => { release = resolve; });
    const { fetch, client } = setup(me(), page([]), csrf(), pending, page([a]), response(200, a));
    await screen.findByText('Your first workspace starts here.');
    let first: Promise<boolean> = Promise.resolve(false);
    act(() => { first = client.create(a.name); void client.create(a.name); });
    await waitFor(() => expect(posts(fetch)).toHaveLength(1));
    await act(async () => { release(response(201, a)); await first; });
    expect(posts(fetch)).toHaveLength(1);
  });
  it('clears revoked detail, refreshes list, and conceals previous names', async () => {
    const { client } = setup(me(), page([a]), response(200, a), page([a]), response(404), page([]));
    await screen.findByRole('heading', { name: a.name });
    await act(() => client.refresh());
    expect(screen.queryByRole('heading', { name: a.name })).not.toBeInTheDocument();
    expect(screen.queryByText(a.name)).not.toBeInTheDocument(); expect(location.hash).toBe('');
    expect(screen.getByText(/no longer available/)).toBeInTheDocument();
  });
  it('handles selection network failure without claiming selection succeeded', async () => {
    setup(me(), page([a,b]), new Error('offline'));
    fireEvent.click(await screen.findByRole('button', { name: 'Select workspace Workspace A' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be confirmed');
    expect(screen.queryByRole('heading', { name: a.name })).not.toBeInTheDocument();
  });
  it('loads cursor pages without losing or inventing authorized entries', async () => {
    const { fetch } = setup(me(), page([a], a.id), page([b]));
    fireEvent.click(await screen.findByRole('button', { name: 'Load more workspaces' }));
    await screen.findByRole('button', { name: 'Select workspace Workspace B' });
    expect(fetch).toHaveBeenCalledWith('/api/v1/workspaces?after=' + a.id, expect.any(Object));
  });
  it('clears workspace information immediately on logout then identity change', async () => {
    const { session } = setup(me(), page([a]), response(200, a), csrf(), response(204), response(200,{id:other}), page([]));
    await screen.findByRole('heading', { name: a.name });
    let done: Promise<void> = Promise.resolve(); act(() => { done = session.logout(); });
    expect(screen.queryByText(a.name)).not.toBeInTheDocument();
    await act(() => done); expect(location.hash).toBe('');
    await act(() => session.restore()); await screen.findByText('Your first workspace starts here.');
    expect(screen.queryByText(a.name)).not.toBeInTheDocument();
  });
  it('does not publish a stale selection response after the session has changed', async () => {
    let release: (value: Response) => void = () => {};
    const pending = new Promise<Response>(resolve => { release=resolve; });
    const { session, client } = setup(me(), page([a,b]), pending, response(401));
    await screen.findByRole('button', { name: 'Select workspace Workspace A' });
    let selection: Promise<void> = Promise.resolve(); act(() => { selection=client.select(a.id); });
    let restore: Promise<void> = Promise.resolve(); act(() => { restore=session.restore(); });
    await act(async () => { release(response(200,a)); await selection; await restore; });
    expect(screen.queryByText(a.name)).not.toBeInTheDocument(); expect(location.hash).toBe('');
  });
});
