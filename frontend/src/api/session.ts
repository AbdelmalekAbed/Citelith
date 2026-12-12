/** In-memory session controller. HttpOnly bearer cookies are handled only by the browser. */
export type Identity = Readonly<{ id: string }>;
export type SessionView = Readonly<{
  phase: 'checking' | 'anonymous' | 'authenticated' | 'uncertain';
  identity: Identity | null;
  busy: boolean;
  notice: string;
  error: boolean;
}>;
export class HttpFailure extends Error {
  constructor(readonly status: number) { super('Authentication request failed'); }
}
const initial: SessionView = { phase: 'checking', identity: null, busy: false, notice: '', error: false };
const changed = 'Your session changed. Checking your access…';
type RestoreReason = 'initial' | 'focus' | 'poll' | 'change' | 'retry';

export class SessionClient {
  private view = initial;
  private listeners = new Set<() => void>();
  private channel: BroadcastChannel | null = null;
  private csrf: string | null = null;
  private epoch = 0;
  private running = false;
  private interval: ReturnType<typeof setInterval> | undefined;
  private checking = false;
  private pendingRestore: RestoreReason | null = null;
  private workspaceListeners = new Set<() => void>();
  subscribeWorkspaceChanges = (listener: () => void): (() => void) => {
    this.workspaceListeners.add(listener);
    return () => this.workspaceListeners.delete(listener);
  };
  announceWorkspaceChange(): void { this.announce('workspaces'); }
  private revalidationListeners = new Set<() => void>();
  /** Fires after a successful background (focus/poll) recheck, so dependants can reauthorize without blanking. */
  subscribeRevalidation = (listener: () => void): (() => void) => {
    this.revalidationListeners.add(listener);
    return () => this.revalidationListeners.delete(listener);
  };
  getSnapshot = (): SessionView => this.view;
  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
  private set(view: SessionView): void {
    const current = this.view;
    // A recheck that confirms the same state is not a change: republishing it would make
    // dependants reload and remount, discarding in-progress input such as a selected file.
    if (view.phase === current.phase && view.identity?.id === current.identity?.id && view.busy === current.busy
      && view.notice === current.notice && view.error === current.error) return;
    this.view = view;
    for (const listener of this.listeners) listener();
  }
  private announce(type: 'session' | 'csrf' | 'workspaces'): void { this.channel?.postMessage({ type }); }
  private receive = (event: MessageEvent<unknown>): void => {
    if (!event.data || typeof event.data !== 'object' || !('type' in event.data)) return;
    if (event.data.type === 'workspaces') { for (const listener of this.workspaceListeners) listener(); return; }
    if (event.data.type === 'csrf') { this.csrf = null; return; }
    if (event.data.type !== 'session') return;
    ++this.epoch;
    this.csrf = null;
    this.set({ ...initial, notice: changed }); // conceal identity before any asynchronous recheck
    void this.restore('change');
  };
  private focus = (): void => {
    if (document.visibilityState === 'visible' && !this.view.busy) void this.restore('focus');
  };
  start(): void {
    this.running = true;
    if (typeof BroadcastChannel !== 'undefined') {
      this.channel = new BroadcastChannel('evidoc-session');
      this.channel.addEventListener('message', this.receive);
    }
    window.addEventListener('focus', this.focus);
    document.addEventListener('visibilitychange', this.focus);
    this.interval = setInterval(() => {
      if (document.visibilityState === 'visible' && !this.view.busy) void this.restore('poll');
    }, 30000);
    void this.restore('initial');
  }
  stop(): void {
    this.running = false;
    ++this.epoch;
    this.csrf = null;
    this.channel?.close();
    this.channel = null;
    clearInterval(this.interval);
    window.removeEventListener('focus', this.focus);
    document.removeEventListener('visibilitychange', this.focus);
  }
  private async locked<T>(action: () => Promise<T>): Promise<T> {
    if (!navigator.locks) return action();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    try { return await navigator.locks.request('evidoc-auth', { signal: controller.signal }, action); }
    finally { clearTimeout(timeout); }
  }
  private request(path: string, options: RequestInit = {}): Promise<Response> {
    return this.boundedRequest(`/api/v1/auth/${path}`, options);
  }
  private async boundedRequest(url: string, options: RequestInit = {}): Promise<Response> {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(url, {
        ...options, credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
      });
      if (response.ok && response.status !== 204) {
        // Keep the deadline active through body delivery, not just response headers.
        return new Response(await response.arrayBuffer(), { status: response.status, headers: response.headers });
      }
      return response;
    } finally { clearTimeout(timeout); }
  }
  private async identity(): Promise<Identity> {
    const response = await this.request('me');
    if (!response.ok) throw new HttpFailure(response.status);
    const value: unknown = await response.json();
    if (!value || typeof value !== 'object' || !('id' in value) || typeof value.id !== 'string'
      || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value.id)) throw new Error('Invalid identity');
    return { id: value.id };
  }
  private async bootstrap(): Promise<string> {
    let response = await this.request('csrf');
    // Confirmed invalid cookie is expired by the server. GET is safe to repeat once.
    if (response.status === 401) response = await this.request('csrf');
    if (!response.ok) throw new HttpFailure(response.status);
    const data: unknown = await response.json();
    if (!data || typeof data !== 'object' || !('csrf_token' in data)
      || typeof data.csrf_token !== 'string' || !/^[\w-]{43}$/.test(data.csrf_token)) throw new Error('Invalid CSRF');
    this.csrf = data.csrf_token;
    this.announce('csrf'); // never transmit the token, identity or password across tabs
    return this.csrf;
  }
  private async mutate(path: 'login' | 'logout', body?: URLSearchParams): Promise<void> {
    for (let attempt = 0; attempt < 2; ++attempt) {
      const token = await this.bootstrap();
      const response = await this.request(path, {
        method: 'POST', headers: { 'X-CSRF-Token': token }, ...(body ? { body } : {}),
      });
      // A received 403 from these routes proves rejection before the action was applied.
      if (response.status === 403 && attempt === 0) { this.csrf = null; continue; }
      if (response.status !== 204) throw new HttpFailure(response.status);
      return;
    }
  }
  async workspaceRequest(path: string, options: RequestInit = {}): Promise<Response> {
    const documentPath = /^\/api\/v1\/workspaces\/[0-9a-f-]{36}\/documents(?:\?(?:limit|after)=[a-zA-Z0-9=&%-]+|\/[0-9a-f-]{36}(?:\/versions\/[0-9a-f-]{36}\/(?:source|index|embeddings(?:\/(?:retry|cancel))?|extraction(?:\/preview(?:\?(?:offset|limit)=[a-zA-Z0-9=&%-]+)?)?))?)?$/.test(path);
    const searchPath = /^\/api\/v1\/workspaces\/[0-9a-f-]{36}\/search$/.test(path);
    if (!documentPath && !searchPath && !/^\/api\/v1\/workspaces(?:\?[a-zA-Z0-9=&%-]+|\/[0-9a-f-]{36})?$/.test(path)) throw new Error('Invalid resource selector');
    const mutation = options.method === 'POST' || options.method === 'DELETE';
    const epoch = this.epoch, owner = this.view.identity?.id;
    const valid = () => Boolean(owner) && this.running && this.epoch === epoch && this.view.phase === 'authenticated' && !this.view.busy && this.view.identity?.id === owner;
    if (!valid()) throw new Error('Session changed');
    return this.locked(async () => {
      if (!valid()) throw new Error('Session changed');
      let response: Response;
      for (let attempt = 0; ; ++attempt) {
        let headers = options.headers;
        if (mutation) headers = { ...headers, 'X-CSRF-Token': await this.bootstrap() };
        if (!valid()) throw new Error('Session changed');
        response = await this.boundedRequest(path, { ...options, headers });
        if (response.status !== 403 || options.method !== 'POST' || documentPath || searchPath || attempt === 1) break;
        this.csrf = null;
      }
      if (!valid()) throw new Error('Session changed');
      if (response.status === 401) {
        this.csrf = null;
        ++this.epoch;
        this.set({ phase: 'anonymous', identity: null, busy: false, notice: 'Your session has ended. Sign in to continue.', error: false });
        this.announce('session');
      }
      return response;
    });
  }
  async restore(reason: RestoreReason = 'retry'): Promise<void> {
    if (this.checking) {
      if (reason === 'change' || this.pendingRestore === null) this.pendingRestore = reason;
      return;
    }
    this.pendingRestore = null;
    this.checking = true;
    const epoch = this.epoch;
    const hadIdentity = this.view.identity !== null;
    // Focus (including returning from a native file picker) rechecks in the background like poll;
    // a 401/failure still conceals the identity below, and cross-tab 'change' still conceals immediately.
    if (reason !== 'poll' && reason !== 'focus') this.set({ ...initial, notice: reason === 'change' ? changed : '' });
    try {
      await this.locked(async () => {
        if (!this.running || epoch !== this.epoch) return;
        try {
          const identity = await this.identity();
          if (this.running && epoch === this.epoch) {
            this.set({ phase: 'authenticated', identity, busy: false, notice: '', error: false });
            if (reason === 'focus' || reason === 'poll') for (const listener of this.revalidationListeners) listener();
          }
        } catch (error) {
          if (!this.running || epoch !== this.epoch) return;
          if (error instanceof HttpFailure && error.status === 401) {
            this.csrf = null;
            this.set({ phase: 'anonymous', identity: null, busy: false,
              notice: hadIdentity || reason === 'change' ? 'Your session has ended. Sign in to continue.' : '', error: false });
          } else this.set({ phase: 'uncertain', identity: null, busy: false,
            notice: 'We could not check your session. Check your connection and try again.', error: true });
        }
      });
    } catch {
      if (this.running && epoch === this.epoch) this.set({ phase: 'uncertain', identity: null, busy: false,
        notice: 'We could not check your session. Please try again.', error: true });
    } finally {
      this.checking = false;
      if (this.running && (epoch !== this.epoch || this.pendingRestore !== null)) {
        const next = this.pendingRestore ?? 'change';
        this.pendingRestore = null;
        void this.restore(next);
      }
    }
  }
  async login(email: string, password: string): Promise<void> {
    if (this.view.busy || this.view.phase !== 'anonymous') return;
    const epoch = this.epoch;
    this.set({ ...this.view, busy: true, notice: '', error: false });
    try {
      await this.locked(async () => {
        if (!this.running || epoch !== this.epoch) return;
        await this.mutate('login', new URLSearchParams({ username: email, password }));
        // Notify immediately: even an ambiguous follow-up must conceal old identity in peers.
        this.announce('session');
        const identity = await this.identity();
        await this.bootstrap(); // rotate anonymous CSRF into authenticated session state
        if (this.running && epoch === this.epoch) this.set({ phase: 'authenticated', identity, busy: false, notice: '', error: false });
      });
    } catch (error) {
      if (!this.running || epoch !== this.epoch) return;
      if (error instanceof HttpFailure && error.status === 401) {
        this.set({ phase: 'anonymous', identity: null, busy: false,
          notice: 'Unable to sign in. Check your email and password.', error: true });
      } else if (error instanceof HttpFailure && (error.status === 403 || error.status === 429 || error.status === 422)) {
        this.set({ phase: 'anonymous', identity: null, busy: false, notice: error.status === 429
          ? 'Too many attempts. Please wait a minute before trying again.' : 'Sign-in was rejected. Please try again.', error: true });
      } else {
        this.csrf = null;
        this.announce('session');
        this.set({ phase: 'uncertain', identity: null, busy: false,
          notice: 'Sign-in could not be confirmed. Check your session before trying again.', error: true });
      }
    }
  }
  async logout(): Promise<void> {
    if (this.view.busy || this.view.phase !== 'authenticated') return;
    const epoch = this.epoch;
    this.set({ ...this.view, busy: true, notice: '', error: false });
    try {
      await this.locked(async () => {
        if (!this.running || epoch !== this.epoch) return;
        await this.mutate('logout');
        this.csrf = null;
        this.announce('session');
        if (this.running && epoch === this.epoch) this.set({ phase: 'anonymous', identity: null, busy: false,
          notice: 'You have signed out.', error: false });
      });
    } catch (error) {
      if (!this.running || epoch !== this.epoch) return;
      this.csrf = null;
      this.announce('session');
      if (error instanceof HttpFailure && error.status === 401) {
        this.set({ phase: 'anonymous', identity: null, busy: false,
          notice: 'Your session has ended. Sign in to continue.', error: false });
      } else this.set({ phase: 'uncertain', identity: null, busy: false,
        notice: 'Sign-out could not be confirmed. Your session may still be active. Check your session.', error: true });
    }
  }
}
