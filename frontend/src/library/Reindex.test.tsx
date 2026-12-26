import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { Documents } from '../Documents';
import { IndexPanel } from '../Indexing';
import type { Original } from '../api/documents';
import { HttpFailure, SessionClient } from '../api/session';
import { Reindex } from './Reindex';

// HTTP is mocked in every test of this file.
const id = (n: number) => '10000000-0000-4000-8000-' + String(n).padStart(12, '0');
const workspace = { id: id(1), name: 'Cedar Studio', status: 'active', role: 'admin', created_at: '2026-01-01' } as const;
const original = (n: number): Original => ({ id: id(n), version_id: id(n + 10), workspace_id: workspace.id, ordinal: 1,
  uploaded_by: id(9), original_filename: 'Report ' + n + '.txt', content_type: 'text/plain', byte_size: 800,
  sha256: 'a'.repeat(64), created_at: '2026-01-0' + n, status: 'stored' });
const reply = (status: number, body?: unknown) => body ? Response.json(body, { status }) : new Response(null, { status });

function client(answer: (path: string, method: string) => Response | Promise<Response>) {
  const session = new SessionClient();
  const auth = { phase: 'authenticated', identity: { id: id(9) }, busy: false, notice: '', error: false } as const;
  vi.spyOn(session, 'getSnapshot').mockReturnValue(auth as unknown as ReturnType<SessionClient['getSnapshot']>);
  const request = vi.spyOn(session, 'workspaceRequest')
    .mockImplementation(async (path, init) => answer(path, init?.method ?? 'GET'));
  const posts = () => request.mock.calls.filter(([, init]) => init?.method === 'POST')
    .map(([path]) => path.split('/').slice(-4).filter((_, n) => n !== 1 && n !== 2).join(' '));
  return { session, request, posts };
}

afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

it('re-indexes each document, then asks for its embeddings, with one key per request', async () => {
  const { session, request, posts } = client(path => reply(path.endsWith('/index') ? 201 : 202));
  const denied = vi.fn();
  const view = (items: Original[]) => <Reindex session={session} workspace={workspace} items={items} writer onDenied={denied} />;
  const { rerender } = render(view([original(2), original(3)]));
  expect(screen.getByText('2 documents need re-indexing.')).toBeVisible();
  expect(request).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Re-index 2 documents' }));
  expect(await screen.findByText(/^2 documents re-indexed and available/)).toHaveTextContent(
    'Semantic search is being prepared for 2 documents.');
  expect(posts()).toEqual([`${id(2)} index`, `${id(3)} index`, `${id(2)} embeddings`, `${id(3)} embeddings`]);
  const keys = request.mock.calls.map(([, init]) => new Headers(init?.headers).get('Idempotency-Key'));
  expect(new Set(keys).size).toBe(4);
  rerender(view([]));
  expect(screen.getByRole('status')).toHaveTextContent(/re-indexed/);
  expect(screen.queryByRole('button', { name: /Re-index/ })).toBeNull();
  expect(denied).not.toHaveBeenCalled();
});

it('says when semantic search is ready, and lets the message be closed', async () => {
  vi.useFakeTimers();
  const states: Record<string, string[]> = { [id(2)]: ['running', 'succeeded'], [id(3)]: ['queued', 'succeeded', 'failed'], [id(4)]: ['succeeded'] };
  const { session, posts } = client((path, method) => {
    if (method === 'POST') return reply(path.endsWith('/index') ? 201 : 202);
    return reply(200, { status: states[path.split('/').at(-4)!].shift() });
  });
  const view = (items: Original[]) => <Reindex session={session} workspace={workspace} items={items} writer onDenied={vi.fn()} />;
  const { container, rerender } = render(view([original(2), original(4)]));
  fireEvent.click(screen.getByRole('button'));
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(screen.getByRole('status')).toHaveTextContent('2 documents re-indexed and available to keyword search. Semantic search is being prepared for 2 documents.');
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(screen.getByRole('status')).toHaveTextContent('Semantic search is being prepared for 1 document.');
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(screen.getByRole('status')).toHaveTextContent(/^2 documents re-indexed and available to keyword and semantic search\.$/);
  rerender(view([]));
  fireEvent.click(screen.getByRole('button', { name: 'Close re-indexing message' }));
  expect(container).toBeEmptyDOMElement();
  // A new run starts a new message, and a failure is not reported as ready.
  states[id(3)] = ['failed'];
  rerender(view([original(3)]));
  fireEvent.click(screen.getByRole('button'));
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(screen.getByRole('status')).toHaveTextContent('still needs embeddings for 1 document');
  expect(posts()).toHaveLength(6);
});

it('tells members who can re-index and offers them no control', () => {
  const { session } = client(() => reply(500));
  const { container, rerender } = render(<Reindex session={session} workspace={workspace} items={[original(2)]} writer={false} onDenied={vi.fn()} />);
  expect(screen.getByText(/Ask a workspace owner or admin/)).toBeVisible();
  expect(screen.getByText('1 document needs re-indexing.')).toBeVisible();
  expect(screen.queryByRole('button')).toBeNull();
  rerender(<Reindex key="none" session={session} workspace={workspace} items={[]} writer onDenied={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});

it('waits for a full queue only while the worker is running', async () => {
  vi.useFakeTimers();
  let tries = 0, worker = 'ready';
  const { session, posts } = client((path, method) => {
    if (method === 'GET') return reply(200, { worker });
    if (path.endsWith('/index')) return reply(200);
    tries++;
    return reply(path.includes(id(2)) && tries > 2 ? 202 : 429);
  });
  render(<Reindex session={session} workspace={workspace} items={[original(2), original(3), original(4)]} writer onDenied={vi.fn()} />);
  fireEvent.click(screen.getByRole('button'));
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(tries).toBe(2);
  worker = 'ready';
  await act(() => vi.advanceTimersByTimeAsync(3000));
  worker = 'stopped';
  await act(() => vi.advanceTimersByTimeAsync(6000));
  const result = screen.getByText(/re-indexed and available/);
  expect(result).toHaveTextContent('Semantic search is being prepared for 1 document.');
  expect(result).toHaveTextContent('still needs embeddings for 2 documents. Check that the embedding worker is running');
  expect(posts().filter(post => post === `${id(4)} embeddings`)).toHaveLength(1);
});

it('slows down after ten requests and retries one that got no token', async () => {
  vi.useFakeTimers();
  let refuse = 0;
  const { session, request, posts } = client(path => {
    if (refuse-- > 0) throw new HttpFailure(429);
    return reply(path.endsWith('/index') ? 201 : 202);
  });
  const items = [2, 3, 4, 5, 6, 7].map(original);
  render(<Reindex session={session} workspace={workspace} items={items} writer onDenied={vi.fn()} />);
  fireEvent.click(screen.getByRole('button'));
  await act(() => vi.advanceTimersByTimeAsync(100));
  expect(posts()).toHaveLength(10);
  refuse = 1;
  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(posts()).toHaveLength(11);
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(posts()).toHaveLength(13);
  expect(posts()[10]).toBe(posts()[11]);
  const key = (n: number) => new Headers(request.mock.calls[n][1]?.headers).get('Idempotency-Key');
  expect(key(10)).toBe(key(11));
  expect(screen.getByRole('status')).toHaveTextContent('Semantic search is being prepared for 6 documents.');
});

it('waits for a slow document and for a busy server before it calls anything a failure', async () => {
  vi.useFakeTimers();
  const states: Record<string, string[]> = { [id(2)]: ['running', 'running', 'succeeded'], [id(3)]: ['not_requested'], [id(4)]: ['failed'], [id(5)]: ['not_requested'] };
  let busy = 1;
  const { session, posts } = client((path, method) => {
    const item = path.split('/').at(-4)!;
    if (method === 'GET') return reply(200, { status: states[item].shift() });
    if (path.endsWith('/embeddings')) return reply(202);
    if (item === id(3)) return reply(busy-- > 0 ? 429 : 201); // the server was busy with another document
    if (item === id(4)) return reply(429); // the workspace is full, so its run failed
    throw new Error('no answer'); // the browser stopped waiting
  });
  render(<Reindex session={session} workspace={workspace} items={[2, 3, 4, 5].map(original)} writer onDenied={vi.fn()} />);
  fireEvent.click(screen.getByRole('button'));
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(posts()).toEqual([`${id(2)} index`]);
  await act(() => vi.advanceTimersByTimeAsync(12000));
  expect(posts()).toEqual([`${id(2)} index`, `${id(3)} index`, `${id(3)} index`, `${id(4)} index`, `${id(5)} index`,
    `${id(2)} embeddings`, `${id(3)} embeddings`]);
  const result = screen.getByText(/re-indexed and available/);
  expect(result).toHaveTextContent('2 documents re-indexed');
  expect(result).toHaveTextContent('2 documents could not be re-indexed');
});

it('reports a document that could not be re-indexed and continues with the others', async () => {
  const { session, posts } = client(path => path.endsWith('/index') ? reply(path.includes(id(2)) ? 503 : 201) : reply(202));
  render(<Reindex session={session} workspace={workspace} items={[original(2), original(3)]} writer onDenied={vi.fn()} />);
  fireEvent.click(screen.getByRole('button'));
  expect(await screen.findByText(/1 document could not be re-indexed/)).toHaveTextContent(/^1 document re-indexed/);
  expect(posts()).toEqual([`${id(2)} index`, `${id(3)} index`, `${id(3)} embeddings`]);
});

it.each([403, 404])('stops and conceals sources when access is lost (%i)', async status => {
  const { session, posts } = client(() => reply(status));
  const denied = vi.fn();
  render(<Reindex session={session} workspace={workspace} items={[original(2), original(3)]} writer onDenied={denied} />);
  fireEvent.click(screen.getByRole('button'));
  await waitFor(() => expect(denied).toHaveBeenCalledOnce());
  expect(posts()).toHaveLength(1);
});

it('marks an outdated document in the library and accepts the largest passage count', async () => {
  const items = [original(2), original(3), original(4)];
  const { session } = client(path => {
    if (path.endsWith('/documents')) return reply(200, { items, next_cursor: null });
    const item = items.find(row => path.includes(row.id))!;
    const bound = { workspace_id: workspace.id, document_id: item.id, version_id: item.version_id };
    if (path.endsWith('/extraction')) return reply(200, { ...bound, status: 'succeeded' });
    if (item === items[0]) return reply(200, { ...bound, status: 'not_requested', chunk_count: null, outdated: true });
    return reply(200, { ...bound, status: 'succeeded', chunk_count: item === items[1] ? 2100 : 2101, outdated: false });
  });
  render(<Documents session={session} workspace={workspace} navigation={{ active: 'Documents', navigate: vi.fn() }} />);
  expect(await screen.findByRole('button', { name: 'Re-index 1 document' })).toBeEnabled();
  const table = within(screen.getByRole('table'));
  await waitFor(() => expect(table.getByText('Unknown')).toBeVisible());
  expect(table.getByText('Needs re-indexing')).toBeVisible();
  expect(table.getByText('Searchable')).toBeVisible();
});

it('explains an outdated index in the document panel', async () => {
  const item = original(2);
  const { session, posts } = client((_, method) => reply(method === 'POST' ? 201 : 200, {
    workspace_id: workspace.id, document_id: item.id, version_id: item.version_id,
    status: method === 'POST' ? 'succeeded' : 'not_requested', chunk_count: method === 'POST' ? 7 : null, outdated: method !== 'POST' }));
  render(<IndexPanel session={session} workspace={workspace} document={item} revision={0} />);
  expect(await screen.findByText(/Indexed by an earlier version of Citelith/)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Re-index document' }));
  expect(await screen.findByText('7 indexed passages')).toBeVisible();
  expect(posts()).toHaveLength(1);
});
