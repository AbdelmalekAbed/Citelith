import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { App } from './App';

// The whole application with mocked HTTP. Search results are on screen when access changes.
const uuid = (n: number) => '30000000-0000-4000-8000-' + String(n).padStart(12, '0');
const first = uuid(1), second = uuid(2);
const space = { id: uuid(3), name: 'Cedar Studio', status: 'active', role: 'member', created_at: '2026-01-01T00:00:00Z' };
const doc = { id: uuid(4), version_id: uuid(5), workspace_id: space.id, ordinal: 1, uploaded_by: first,
  original_filename: 'Report.txt', content_type: 'text/plain', byte_size: 800, sha256: 'a'.repeat(64),
  created_at: '2026-01-02', status: 'stored' };
const secret = 'The keeper checks the harbor pump.';
const question = 'harbor pump';
const hit = { workspace_id: space.id, document_id: doc.id, version_id: doc.version_id, chunk_id: uuid(6), start: 0,
  end: secret.length, text: secret, original_filename: 'Report.txt', score: 0.5, locations: [{ kind: 'line', number: 1 }] };
const json = (status: number, data?: unknown) => new Response(data === undefined ? null : JSON.stringify(data), { status });

type Answer = () => Response | Promise<Response>;
let answers: Record<'me' | 'space' | 'documents' | 'search', Answer>;
let calls: string[];
let peer: BroadcastChannel;

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn(); // missing in jsdom
  calls = [];
  answers = {
    me: () => json(200, { id: first }),
    space: () => json(200, space),
    documents: () => json(200, { items: [doc], next_cursor: null }),
    search: () => json(200, { items: [hit] }),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    calls.push(url);
    const base = '/api/v1/workspaces/' + space.id;
    if (url === '/api/v1/health/ready') return json(200, { status: 'ready' });
    if (url === '/api/v1/auth/me') return answers.me();
    if (url === '/api/v1/auth/csrf') return json(200, { csrf_token: 'c'.repeat(43) });
    if (url === '/api/v1/workspaces') {
      const detail = await answers.space();
      return json(200, { items: detail.ok ? [space] : [], next_cursor: null });
    }
    if (url === base) return answers.space();
    if (url === base + '/documents') return answers.documents();
    if (url === base + '/search') return answers.search();
    return json(200, { workspace_id: space.id, document_id: doc.id, version_id: doc.version_id,
      status: 'succeeded', chunk_count: 1, outdated: false });
  }));
  peer = new BroadcastChannel('evidoc-session');
});
afterEach(() => { cleanup(); peer.close(); vi.unstubAllGlobals(); history.replaceState(null, '', '/'); });

const field = () => screen.queryByLabelText('Search indexed passages');
async function openSearch() {
  await waitFor(() => expect(screen.getByRole('button', { name: 'Search' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Search' }));
  return screen.findByLabelText('Search indexed passages');
}
async function searched() {
  history.replaceState(null, '', `/#account=${first}&workspace=${space.id}`);
  render(<App />);
  fireEvent.change(await openSearch(), { target: { value: question } });
  fireEvent.click(screen.getByRole('button', { name: 'Search passages' }));
}
async function shown() {
  await searched();
  await screen.findByRole('button', { name: 'Open source Report.txt' });
}
const focus = () => act(async () => { window.dispatchEvent(new Event('focus')); });
const settle = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 30)); });
function cleared() {
  expect(document.body.textContent).not.toContain(secret);
  expect(screen.queryByDisplayValue(question)).toBeNull();
}
function hidden() {
  cleared();
  expect(screen.queryByText('Report.txt')).toBeNull();
}
function held() {
  let release!: (value: Response) => void;
  const answer = new Promise<Response>(resolve => { release = resolve; });
  return { answer: () => answer, release };
}

it('keeps the results when the same account is confirmed', async () => {
  await shown();
  const before = calls.length;
  await focus(); await settle();
  expect(calls.slice(before)).toEqual(expect.arrayContaining(['/api/v1/auth/me', `/api/v1/workspaces/${space.id}/documents`]));
  expect(field()).toHaveValue(question);
  expect(document.body.textContent).toContain(secret);
});

it('removes the results when membership was revoked while the window was inactive', async () => {
  await shown();
  answers.space = answers.documents = () => json(404);
  await focus();
  await screen.findByText('That workspace is no longer available. Choose another workspace.');
  hidden();
});

it('removes the results at once when another tab signs out, before the server answers', async () => {
  await shown();
  const me = held(); answers.me = me.answer;
  peer.postMessage({ type: 'session' });
  await waitFor(hidden);
  await act(async () => { me.release(json(401)); });
  await screen.findByText('Your session has ended. Sign in to continue.');
  hidden();
});

it('removes the results when the session expired and no message was received', async () => {
  await shown();
  answers.me = answers.space = answers.documents = () => json(401);
  await focus();
  await screen.findByText('Your session has ended. Sign in to continue.');
  hidden();
});

it.each(['message', 'focus'])('never shows them to another account that has the same workspace (%s)', async notice => {
  await shown();
  // The access check of the first account is still open when the second one signs in.
  const check = held(), list = answers.documents;
  answers.documents = () => { answers.documents = list; return check.answer(); };
  if (notice === 'message') await focus();
  answers.me = () => json(200, { id: second });
  if (notice === 'message') peer.postMessage({ type: 'session' }); else await focus();
  await waitFor(cleared); // the second account may see the same document, but not this search
  await act(async () => { check.release(json(200, { items: [doc], next_cursor: null })); });
  expect(await openSearch()).toHaveValue('');
  await settle();
  expect(document.body.textContent).not.toContain(secret);
});

it.each(['me', 'space', 'documents'] as const)('removes the results when the %s check fails on the network', async name => {
  await shown();
  answers[name] = () => Promise.reject(new TypeError('offline'));
  await focus();
  await waitFor(hidden);
  await settle();
  hidden();
});

it.each(['revoked', 'another account'])('ignores search results that arrive late (%s)', async change => {
  const search = held(); answers.search = search.answer;
  await searched();
  await waitFor(() => expect(calls).toContain(`/api/v1/workspaces/${space.id}/search`));
  if (change === 'revoked') answers.space = answers.documents = () => json(404);
  else answers.me = () => json(200, { id: second });
  await focus();
  await waitFor(() => expect(screen.queryByDisplayValue(question)).toBeNull());
  await act(async () => { search.release(json(200, { items: [hit] })); });
  await settle();
  if (change === 'revoked') hidden(); else cleared();
  expect(calls.filter(url => url.endsWith('/search'))).toHaveLength(1);
});
