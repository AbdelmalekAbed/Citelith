import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { Documents } from './Documents';
import { SessionClient } from './api/session';
import type { Destination } from './shell/Shell';

// HTTP is mocked in every test of this file.
const id = (n: number) => '10000000-0000-4000-8000-' + String(n).padStart(12, '0');
const workspace = { id: id(1), name: 'Cedar Studio', status: 'active', role: 'admin', created_at: '2026-01-01' } as const;
const original = (n: number) => ({ id: id(n), version_id: id(n + 10), workspace_id: workspace.id, ordinal: 1,
  uploaded_by: id(9), original_filename: 'Report ' + n + '.txt', content_type: 'text/plain', byte_size: 800,
  sha256: 'a'.repeat(64), created_at: '2026-01-0' + n, status: 'stored' });
const text = 'The keeper checks the harbor pump.';
const hit = { workspace_id: workspace.id, document_id: id(2), version_id: id(12), chunk_id: id(22), start: 0, end: text.length,
  text, original_filename: 'Report 2.txt', score: 0.5, locations: [{ kind: 'line', number: 1 }] };

function open(active: Destination) {
  const server = { items: [original(2), original(3)], status: 200, reads: 0 };
  const session = new SessionClient();
  const auth = { phase: 'authenticated', identity: { id: id(9) }, busy: false, notice: '', error: false } as const;
  vi.spyOn(session, 'getSnapshot').mockReturnValue(auth);
  vi.spyOn(session, 'workspaceRequest').mockImplementation(async path => {
    if (path.endsWith('/documents')) {
      server.reads++;
      return Response.json({ items: server.items, next_cursor: null }, { status: server.status });
    }
    if (path.endsWith('/search')) return Response.json({ items: [hit] });
    const item = [original(2), original(3)].find(row => path.includes(row.id))!;
    return Response.json({ workspace_id: workspace.id, document_id: item.id, version_id: item.version_id,
      status: 'succeeded', chunk_count: 1, outdated: false });
  });
  render(<Documents session={session} workspace={workspace} navigation={{ active, navigate: vi.fn() }} />);
  return server;
}
async function search() {
  const field = await screen.findByLabelText('Search indexed passages');
  fireEvent.change(field, { target: { value: 'harbor pump' } });
  fireEvent.click(screen.getByText('Search passages'));
  await screen.findByRole('button', { name: 'Open source Report 2.txt' });
  return field;
}
async function focus(server: { reads: number }) {
  const before = server.reads;
  await act(async () => { window.dispatchEvent(new Event('focus')); });
  await waitFor(() => expect(server.reads).toBe(before + 1));
}
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it('keeps the question and its results when the window regains focus', async () => {
  const server = open('Search');
  const field = await search();
  await focus(server);
  expect(field).toBeInTheDocument();
  expect(field).toHaveValue('harbor pump');
  expect(screen.getByRole('button', { name: 'Open source Report 2.txt' })).toBeVisible();
  expect(screen.queryByText('Loading documents…')).toBeNull();
});

it('drops the results when a document was deleted in the meantime', async () => {
  const server = open('Search');
  await search();
  server.items = [original(3)];
  await focus(server);
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Open source Report 2.txt' })).toBeNull());
  expect(screen.queryByText(text)).toBeNull();
});

it.each([404, 500])('conceals everything when access is not confirmed (%i)', async status => {
  const server = open('Search');
  await search();
  server.status = status;
  await focus(server);
  await waitFor(() => expect(screen.queryByText(text)).toBeNull());
  expect(screen.queryByLabelText('Search indexed passages')).toBeNull();
  expect(screen.getByText('Document access could not be verified. Refresh before continuing.')).toBeVisible();
});

it('updates the list on focus without a loading state', async () => {
  const server = open('Documents');
  await screen.findByText('Report 2.txt');
  server.items = [original(3), original(4)];
  await focus(server);
  expect(await screen.findByText('Report 4.txt')).toBeVisible();
  expect(screen.queryByText('Report 2.txt')).toBeNull();
});
