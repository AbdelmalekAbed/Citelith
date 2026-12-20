import { StrictMode } from 'react';
import { act, fireEvent, render, screen, waitFor, cleanup } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Authentication } from './App';
import { SessionClient } from './api/session';

const id = '10000000-0000-4000-8000-000000000001';
const token = 'c'.repeat(43);
const reply = (status: number, data?: unknown) => new Response(data === undefined ? null : JSON.stringify(data), { status });
const csrf = () => reply(200, { csrf_token: token });
const me = () => reply(200, { id });
function mock(...items: (Response | Error)[]) {
  const fetch = vi.fn(async () => {
    const next = items.shift();
    if (next instanceof Error) throw next;
    if (!next) throw new Error('Unexpected test request');
    return next;
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}
function mount() {
  const client = new SessionClient();
  render(<Authentication client={client} />);
  return client;
}
async function fill() {
  fireEvent.change(await screen.findByLabelText('Email address'), { target: { value: 'unit@example.com' } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'unit-only-input' } });
}
async function submit() { await fill(); fireEvent.submit(screen.getByRole('form', { name: 'Sign in' })); }
afterEach(cleanup);

describe('authentication components (mock HTTP)', () => {
  it('does not announce expiration on an initial StrictMode mount', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(401)));
    render(<StrictMode><Authentication client={new SessionClient()} /></StrictMode>);
    await screen.findByLabelText('Email address');
    expect(screen.queryByText('Your session has ended. Sign in to continue.')).not.toBeInTheDocument();
  });
  it('renders labeled native required fields and does not submit empty input', async () => {
    const fetch = mock(reply(401)); mount();
    expect(await screen.findByLabelText('Email address')).toHaveAttribute('autocomplete', 'username');
    expect(screen.getByLabelText('Password')).toHaveAttribute('autocomplete', 'current-password');
    fireEvent.submit(screen.getByRole('form', { name: 'Sign in' }));
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('Password')).toBeRequired();
  });
  it('supports a keyboard-focusable password visibility control', async () => {
    mock(reply(401)); mount();
    const input = await screen.findByLabelText('Password');
    const button = screen.getByRole('button', { name: 'Show password' });
    button.focus(); expect(button).toHaveFocus(); fireEvent.click(button);
    expect(input).toHaveAttribute('type', 'text');
    expect(button).toHaveAttribute('aria-pressed', 'true');
  });
  it('bootstraps, signs in, reads identity and rotates CSRF with cookies only', async () => {
    const fetch = mock(reply(401), csrf(), reply(204), me(), csrf()); mount();
    await submit(); expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch.mock.calls.map(call => String((call as unknown[])[0]))).toEqual([
      '/api/v1/auth/me', '/api/v1/auth/csrf', '/api/v1/auth/login', '/api/v1/auth/me', '/api/v1/auth/csrf',
    ]);
    expect(fetch).toHaveBeenCalledWith('/api/v1/auth/login', expect.objectContaining({
      credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': token },
    }));
  });
  it('gives generic invalid-credential feedback and erases the submitted password', async () => {
    mock(reply(401), csrf(), reply(401)); mount(); await submit();
    expect(await screen.findByRole('alert')).toHaveTextContent('Unable to sign in. Check your email and password.');
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(screen.queryByText(id)).not.toBeInTheDocument();
  });
  it('restores an identity without rotating CSRF on page refresh', async () => {
    const fetch = mock(me()); mount();
    expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it('signs out only after a confirmed server success', async () => {
    mock(me(), csrf(), reply(204)); mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Account' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }));
    expect(await screen.findByText('You have signed out.')).toBeInTheDocument();
    expect(screen.queryByText(id)).not.toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
  });
  it('conceals expired identity and returns to login after a real 401 contract', async () => {
    mock(me(), reply(401)); const client = mount(); await screen.findByText(id);
    await act(() => client.restore());
    expect(screen.queryByText(id)).not.toBeInTheDocument();
    expect(screen.getByText('Your session has ended. Sign in to continue.')).toBeInTheDocument();
  });
  it('retries a confirmed CSRF rejection once with a fresh bootstrap', async () => {
    const fetch = mock(reply(401), csrf(), reply(403), csrf(), reply(204), me(), csrf());
    mount(); await submit(); expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch.mock.calls.filter(call => (call as unknown[])[0] === '/api/v1/auth/login')).toHaveLength(2);
  });
  it('stops after a second CSRF rejection without an infinite loop', async () => {
    const fetch = mock(reply(401), csrf(), reply(403), csrf(), reply(403));
    mount(); await submit(); expect(await screen.findByRole('alert')).toHaveTextContent('Sign-in was rejected.');
    expect(fetch).toHaveBeenCalledTimes(5);
  });
  it('recovers a confirmed invalid cookie with one safe bootstrap GET retry', async () => {
    const fetch = mock(reply(401), reply(401), csrf(), reply(204), me(), csrf());
    mount(); await submit(); expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch.mock.calls.filter(call => (call as unknown[])[0] === '/api/v1/auth/login')).toHaveLength(1);
  });
  it('does not replay login after an ambiguous network failure', async () => {
    const fetch = mock(reply(401), csrf(), new TypeError('offline'), me());
    mount(); await submit(); expect(await screen.findByRole('alert')).toHaveTextContent('Sign-in could not be confirmed');
    expect(screen.queryByText(id)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Check session' }));
    expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch.mock.calls.filter(call => (call as unknown[])[0] === '/api/v1/auth/login')).toHaveLength(1);
  });
  it('does not claim logout after network failure and rechecks before retry', async () => {
    const fetch = mock(me(), csrf(), new TypeError('offline'), me()); mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Account' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Sign out' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Your session may still be active');
    expect(screen.queryByText('You have signed out.')).not.toBeInTheDocument();
    expect(screen.queryByText(id)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Check session' }));
    expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch.mock.calls.filter(call => (call as unknown[])[0] === '/api/v1/auth/logout')).toHaveLength(1);
  });
  it('does not retry a 5xx mutation automatically', async () => {
    const fetch = mock(reply(401), csrf(), reply(500)); mount(); await submit();
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be confirmed');
    expect(fetch).toHaveBeenCalledTimes(3);
  });
  it('handles initial failure and explicit session retry', async () => {
    mock(new TypeError('offline'), reply(401)); mount();
    expect(await screen.findByRole('alert')).toHaveTextContent('could not check your session');
    fireEvent.click(screen.getByRole('button', { name: 'Check session' }));
    expect(await screen.findByLabelText('Email address')).toBeInTheDocument();
  });
  it('bounds duplicate submissions while login is pending', async () => {
    let resolve: (value: Response) => void = () => {};
    const pending = new Promise<Response>(done => { resolve = done; });
    const fetch = vi.fn().mockResolvedValueOnce(reply(401)).mockResolvedValueOnce(csrf())
      .mockReturnValueOnce(pending).mockResolvedValueOnce(me()).mockResolvedValueOnce(csrf());
    vi.stubGlobal('fetch', fetch); mount(); await fill();
    const form = screen.getByRole('form', { name: 'Sign in' });
    fireEvent.submit(form); fireEvent.submit(form);
    expect(screen.getByRole('button', { name: 'Signing in…' })).toBeDisabled();
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(3));
    await act(async () => resolve(reply(204)));
    expect(await screen.findByText(id)).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(5);
  });
  it('never persists credentials or CSRF in browser storage', async () => {
    const storage = vi.spyOn(Storage.prototype, 'setItem');
    mock(reply(401), csrf(), reply(204), me(), csrf()); mount(); await submit();
    await screen.findByText(id); expect(storage).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
  });
  it('does not expose internal malformed identity data', async () => {
    mock(reply(200, { id: '<script>private details</script>' })); mount();
    expect(await screen.findByRole('alert')).toHaveTextContent('could not check your session');
    expect(screen.queryByText(/private details/)).not.toBeInTheDocument();
  });
});

describe('tab coordination and transport boundaries (unit)', () => {
  it('uses the origin-wide Web Lock for a complete auth operation', async () => {
    const request = vi.fn(async (_name: string, _options: unknown, action: () => Promise<unknown>) => action());
    vi.stubGlobal('navigator', { locks: { request } });
    mock(reply(401)); mount(); await screen.findByLabelText('Email address');
    expect(request).toHaveBeenCalledWith('evidoc-auth', expect.objectContaining({ signal: expect.any(AbortSignal) }), expect.any(Function));
  });
  it('conceals identity on a session notification before pending revalidation finishes', async () => {
    let receive: (event: MessageEvent) => void = () => {};
    const sent: unknown[] = [];
    vi.stubGlobal('BroadcastChannel', class {
      addEventListener(_type: string, listener: (event: MessageEvent) => void) { receive = listener; }
      postMessage(value: unknown) { sent.push(value); }
      close() {}
    });
    let release: (value: Response) => void = () => {};
    const fetch = vi.fn().mockResolvedValueOnce(me()).mockReturnValueOnce(new Promise<Response>(resolve => { release = resolve; }));
    vi.stubGlobal('fetch', fetch); mount(); await screen.findByText(id);
    act(() => receive(new MessageEvent('message', { data: { type: 'session' } })));
    expect(screen.queryByText(id)).not.toBeInTheDocument();
    await act(async () => release(reply(401)));
    expect(await screen.findByLabelText('Email address')).toBeInTheDocument();
    expect(sent).toEqual([]); // receiving state never rebroadcasts or creates a notification loop
  });
  it('sends only invalidation types across tabs, never credential material', async () => {
    const post = vi.fn();
    vi.stubGlobal('BroadcastChannel', class {
      addEventListener() {}
      postMessage = post;
      close() {}
    });
    mock(reply(401), csrf(), reply(204), me(), csrf()); mount(); await submit(); await screen.findByText(id);
    expect(post.mock.calls.map(call => call[0])).toEqual([{ type: 'csrf' }, { type: 'session' }, { type: 'csrf' }]);
  });
  it('rejects malformed CSRF data without sending a password request', async () => {
    const fetch = mock(reply(401), reply(200, { csrf_token: 'invalid' })); mount(); await submit();
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be confirmed');
    expect(fetch).toHaveBeenCalledTimes(2);
  });
});

describe('response delivery deadline', () => {
  it('times out a stalled identity body instead of holding the tab lock indefinitely', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn(async (_url: string, options: RequestInit) => new Response(
      new ReadableStream({ start(controller) {
        options.signal?.addEventListener('abort', () => controller.error(new Error('timeout')));
      } }), { status: 200 },
    )));
    try {
      mount();
      await act(async () => { await vi.advanceTimersByTimeAsync(8001); });
      expect(screen.getByRole('alert')).toHaveTextContent('could not check your session');
    } finally { cleanup(); vi.useRealTimers(); }
  });
});
