import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { EmbeddingPanel } from './Embedding';
import { type Original } from './api/documents';
import { SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';

const account = '10000000-0000-4000-8000-000000000001';
const workspace: Workspace = {
  id: '20000000-0000-4000-8000-000000000001', name: 'Fictional', role: 'owner',
  status: 'active', created_at: '2026-12-12T00:00:00Z',
};
const doc: Original = {
  id: '30000000-0000-4000-8000-000000000001', workspace_id: workspace.id,
  version_id: '40000000-0000-4000-8000-000000000001', ordinal: 1, original_filename: 'notes.txt',
  content_type: 'text/plain', byte_size: 10, sha256: 'a'.repeat(64), uploaded_by: account,
  status: 'stored', created_at: '2026-12-12T00:00:00Z',
};
const respond = (status: number, payload?: unknown) =>
  new Response(payload ? JSON.stringify(payload) : null, { status });
const job = (status: string, worker = 'ready') => ({
  workspace_id: workspace.id, document_id: doc.id, version_id: doc.version_id,
  id: '50000000-0000-4000-8000-000000000001', status, worker, attempt: 1,
  completed_chunks: 2, total_chunks: 3,
});
const clients: SessionClient[] = [];

async function setup(get: () => Promise<Response> | Response,
  post = () => respond(202, job('queued')), role = workspace.role) {
  const calls: RequestInit[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith('/me')) return respond(200, { id: account });
    if (url.endsWith('/csrf')) return respond(200, { csrf_token: 'c'.repeat(43) });
    if (init?.method === 'POST') { calls.push(init); return post(); }
    return get();
  }));
  const session = new SessionClient();
  clients.push(session);
  session.start();
  await waitFor(() => expect(session.getSnapshot().phase).toBe('authenticated'));
  return { calls, ...render(<EmbeddingPanel session={session} workspace={{ ...workspace, role }} document={doc} />) };
}

afterEach(() => {
  cleanup();
  for (const session of clients.splice(0)) session.stop();
  vi.unstubAllGlobals();
  history.replaceState(null, '', '/');
});

it('restores job status and shows measured progress and offline availability', async () => {
  const result = await setup(() => respond(200, job('running', 'stopped')), undefined, 'member');
  await screen.findByText('Embedding job running. 2 of 3 chunks processed.');
  await screen.findByText('The embedding worker is offline.');
  expect(result.calls).toHaveLength(0);
  expect(screen.queryByRole('button', { name: 'Cancel embedding job' })).toBeNull();
});

it('replays an ambiguous request only after explicit action with the same scoped key', async () => {
  let count = 0;
  const { calls } = await setup(() => respond(200, job(count === 0 ? 'not_requested' : 'queued')),
    () => {
      count += 1;
      if (count === 1) throw new Error('Connection interrupted');
      return respond(202, job('queued'));
    });
  fireEvent.click(await screen.findByRole('button', { name: 'Generate embeddings' }));
  await screen.findByText(/outcome is unconfirmed/);
  expect(calls).toHaveLength(1);
  expect(location.hash).toContain('embedding_enqueue');
  fireEvent.click(screen.getByRole('button', { name: 'Retry same embedding request' }));
  await screen.findByText('Embedding job queued.');
  expect(calls).toHaveLength(2);
  expect(calls[0].headers).toEqual(calls[1].headers);
  expect(location.hash).not.toContain('embedding_enqueue');
});

it('discards a status response that arrives after the source panel unmounts', async () => {
  let complete: (value: Response) => void = () => {};
  const { unmount } = await setup(() => new Promise(resolve => { complete = resolve; }));
  unmount();
  await act(async () => complete(respond(200, job('succeeded'))));
  expect(screen.queryByText('Embedding job completed.')).toBeNull();
});
