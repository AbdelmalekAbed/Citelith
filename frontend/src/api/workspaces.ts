import { HttpFailure, SessionClient } from './session';

export type Workspace = Readonly<{ id: string; name: string; status: 'active'; role: 'owner' | 'admin' | 'member'; created_at: string }>;
type Intent = { key: string; name: string | null; state: 'unresolved' | 'rejected' | 'conflict' };
export type WorkspaceView = Readonly<{
  phase: 'idle' | 'loading' | 'ready' | 'uncertain';
  items: readonly Workspace[];
  selected: Workspace | null;
  next: string | null;
  busy: boolean;
  notice: string;
  error: boolean;
  pending: Readonly<{ name: string | null; state: Intent['state'] }> | null;
}>;
const empty: WorkspaceView = { phase: 'idle', items: [], selected: null, next: null, busy: false, notice: '', error: false, pending: null };
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
function validID(value: unknown): value is string { return typeof value === 'string' && uuid.test(value); }
function workspace(value: unknown): Workspace {
  if (!value || typeof value !== 'object' || !('id' in value) || !validID(value.id)
    || !('name' in value) || typeof value.name !== 'string' || !value.name.trim() || value.name.length > 320
    || !('status' in value) || value.status !== 'active' || !('role' in value)
    || typeof value.role !== 'string' || !['owner', 'admin', 'member'].includes(value.role) || !('created_at' in value)
    || typeof value.created_at !== 'string' || !Number.isFinite(Date.parse(value.created_at))) throw new Error('Invalid workspace response');
  return { id: value.id, name: value.name, status: 'active', role: value.role as Workspace['role'], created_at: value.created_at };
}
async function successful(response: Response): Promise<unknown> {
  if (!response.ok) throw new HttpFailure(response.status);
  return response.json();
}

/** Names/roles exist only in fresh server snapshots. URL UUIDs are untrusted preferences. */
export class WorkspacesClient {
  private view = empty;
  private listeners = new Set<() => void>();
  private owner: string | null = null;
  private intent: Intent | null = null;
  private selection: string | null = null;
  private generation = 0;
  private active = false;
  private unavailable = false;
  private locationChanged = (): void => {
    if (!this.active || this.session.getSnapshot().phase !== 'authenticated') return;
    this.selection = null;
    this.restorePreference();
    void this.refresh();
  };
  private unsubscribe: (() => void) | undefined;
  private unsubscribeChanges: (() => void) | undefined;
  private unsubscribeRevalidation: (() => void) | undefined;
  constructor(private session: SessionClient) {}
  getSnapshot = (): WorkspaceView => this.view;
  subscribe = (listener: () => void): (() => void) => { this.listeners.add(listener); return () => this.listeners.delete(listener); };
  private set(view: WorkspaceView): void { this.view = view; for (const listener of this.listeners) listener(); }
  private pending(): WorkspaceView['pending'] { return this.intent ? { name: this.intent.name, state: this.intent.state } : null; }
  private current(generation: number): boolean {
    const auth = this.session.getSnapshot();
    return this.active && generation === this.generation && auth.phase === 'authenticated' && !auth.busy && auth.identity?.id === this.owner;
  }
  private preference(): void {
    const previous = new URLSearchParams(location.hash.slice(1));
    const params = new URLSearchParams();
    if (this.owner && (this.selection || this.intent)) {
      params.set('account', this.owner);
      if (this.selection) params.set('workspace', this.selection);
      if (this.intent) params.set('request', this.intent.key);
      if (previous.get('account') === this.owner && previous.get('workspace') === this.selection) {
        for (const name of ['document_request', 'delete_document', 'extraction_request', 'extraction_document', 'extraction_version', 'index_request', 'index_document', 'index_version', 'embedding_enqueue', 'embedding_retry', 'embedding_document', 'embedding_version']) {
          const id = previous.get(name); if (validID(id)) params.set(name, id);
        }
      }
    }
    const fragment = params.size ? '#' + params.toString() : '';
    history.replaceState(null, '', location.pathname + location.search + fragment);
  }
  private restorePreference(): void {
    const params = new URLSearchParams(location.hash.slice(1));
    if (params.get('account') !== this.owner) { this.preference(); return; }
    const selected = params.get('workspace'), request = params.get('request');
    this.selection = validID(selected) ? selected.toLowerCase() : null;
    if (!this.intent && validID(request)) this.intent = { key: request.toLowerCase(), name: null, state: 'unresolved' };
    this.preference();
  }
  start(): void {
    this.active = true;
    this.unsubscribe = this.session.subscribe(this.sessionChanged);
    this.unsubscribeChanges = this.session.subscribeWorkspaceChanges(() => { void this.refresh(); });
    this.unsubscribeRevalidation = this.session.subscribeRevalidation(() => { void this.refresh(true); });
    window.addEventListener('hashchange', this.locationChanged);
    this.sessionChanged();
  }
  stop(): void { this.active = false; ++this.generation; this.unsubscribe?.(); this.unsubscribeChanges?.(); this.unsubscribeRevalidation?.(); window.removeEventListener('hashchange', this.locationChanged); }
  private sessionChanged = (): void => {
    const auth = this.session.getSnapshot();
    if (auth.phase !== 'authenticated' || auth.busy || !auth.identity) {
      ++this.generation;
      if (auth.phase === 'anonymous') { this.owner = null; this.intent = null; this.selection = null; this.unavailable = false; this.preference(); }
      this.set(empty); // never leave protected names/roles visible during session uncertainty
      return;
    }
    if (this.owner !== auth.identity.id) {
      this.owner = auth.identity.id; this.intent = null; this.selection = null; this.unavailable = false;
      this.restorePreference();
    }
    void this.refresh();
  };
  private async page(after?: string): Promise<{ items: Workspace[]; next: string | null }> {
    const data = await successful(await this.session.workspaceRequest('/api/v1/workspaces' + (after ? '?after=' + encodeURIComponent(after) : '')));
    if (!data || typeof data !== 'object' || !('items' in data) || !Array.isArray(data.items)
      || !('next_cursor' in data) || (data.next_cursor !== null && !validID(data.next_cursor))) throw new Error('Invalid workspace page');
    return { items: data.items.map(workspace), next: data.next_cursor };
  }
  private async detail(id: string): Promise<Workspace> {
    const result = workspace(await successful(await this.session.workspaceRequest('/api/v1/workspaces/' + id)));
    if (result.id !== id) throw new Error('Mismatched resource selector');
    return result;
  }
  /**
   * quiet: background reauthorization (focus/poll). Fetches the same fresh server data but keeps the
   * verified view on screen meanwhile and republishes only if access actually changed, so dependants
   * (e.g. a selected upload file) are not remounted. Failures still conceal exactly like a full refresh.
   */
  async refresh(quiet = false): Promise<void> {
    if (!this.active || this.session.getSnapshot().phase !== 'authenticated' || this.session.getSnapshot().busy) return;
    if (quiet && this.view.busy) return; // an in-flight operation will publish fresh server data itself
    if (quiet && this.view.phase !== 'ready') quiet = false;
    const generation = ++this.generation;
    if (!quiet) this.set({ ...empty, phase: 'loading', busy: true, pending: this.pending() });
    try {
      const page = await this.page();
      if (!this.current(generation)) return;
      let selected: Workspace | null = null, notice = this.unavailable ? 'That workspace is no longer available. Choose another workspace.' : '';
      const id = this.selection ?? (page.items.length === 1 && page.next === null ? page.items[0].id : null);
      if (id) {
        try { const verified = await this.detail(id); if (!this.current(generation)) return; selected = verified; this.unavailable = false; notice = ''; }
        catch (error) {
          if (!this.current(generation)) return;
          if (!(error instanceof HttpFailure) || error.status !== 404) throw error;
          this.selection = null; this.unavailable = true; notice = 'That workspace is no longer available. Choose another workspace.';
          const fresh = await this.page(); page.items = fresh.items; page.next = fresh.next;
        }
      }
      if (!this.current(generation)) return;
      this.selection = selected?.id ?? null; this.preference();
      const fresh: WorkspaceView = { phase: 'ready', items: page.items, next: page.next, selected, busy: false, notice, error: false, pending: this.pending() };
      if (quiet && JSON.stringify(fresh) === JSON.stringify(this.view)) return;
      this.set(fresh);
    } catch {
      if (this.current(generation)) this.set({ ...empty, phase: 'uncertain', notice: 'We could not verify your workspaces. Check your connection and try again.', error: true, pending: this.pending() });
    }
  }
  async more(): Promise<void> {
    if (this.view.busy || !this.view.next) return;
    const generation = this.generation, cursor = this.view.next;
    this.set({ ...this.view, busy: true });
    try {
      const page = await this.page(cursor);
      if (page.next === cursor) throw new Error('Repeated cursor');
      if (this.current(generation)) this.set({ ...this.view, busy: false, next: page.next,
        items: [...new Map([...this.view.items, ...page.items].map(item => [item.id, item])).values()] });
    } catch {
      if (this.current(generation)) this.set({ ...empty, phase: 'uncertain', notice: 'We could not verify more workspaces. Refresh to try again.', error: true, pending: this.pending() });
    }
  }
  async select(id: string): Promise<void> {
    if (this.view.busy || !validID(id)) return;
    const generation = ++this.generation;
    this.selection = id; this.preference();
    this.set({ ...this.view, selected: null, busy: true, notice: 'Checking workspace access…', error: false });
    try {
      const selected = await this.detail(id);
      if (this.current(generation)) { this.unavailable = false; this.set({ ...this.view, phase: 'ready', selected, busy: false, notice: '', error: false }); }
    } catch (error) {
      if (!this.current(generation)) return;
      if (error instanceof HttpFailure && error.status === 404) {
        this.selection = null; this.preference();
        await this.refresh();
        if (this.active && this.session.getSnapshot().identity?.id === this.owner) this.set({ ...this.view, notice: 'That workspace is no longer available. Choose another workspace.' });
      } else this.set({ ...empty, phase: 'uncertain', notice: 'Workspace access could not be confirmed. Refresh before continuing.', error: true, pending: this.pending() });
    }
  }
  async create(name: string): Promise<boolean> {
    if (this.view.busy || this.intent) return false;
    return this.performCreate(name, crypto.randomUUID());
  }
  async retryCreation(name?: string): Promise<boolean> {
    if (this.view.busy || !this.intent) return false;
    return this.performCreate(this.intent.name ?? name ?? '', this.intent.key);
  }
  private async performCreate(rawName: string, key: string): Promise<boolean> {
    const name = rawName.trim();
    if (!name || [...name].length > 160 || /[\u0000-\u001f]/.test(name)) {
      this.set({ ...this.view, notice: 'Enter a workspace name between 1 and 160 characters.', error: true }); return false;
    }
    const generation = ++this.generation;
    this.intent = { key, name, state: 'unresolved' };
    this.selection = null; this.preference();
    this.set({ ...this.view, selected: null, busy: true, notice: '', error: false, pending: this.pending() });
    let confirmed = false;
    try {
      const response = await this.session.workspaceRequest('/api/v1/workspaces', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({ name }),
      });
      if (response.status !== 200 && response.status !== 201) throw new HttpFailure(response.status);
      const created = workspace(await response.json());
      if (!this.current(generation)) return false;
      confirmed = true; this.intent = null; this.selection = created.id; this.preference();
      this.session.announceWorkspaceChange();
      await this.refresh(); // details must still be independently authorized before display
      if (this.active && this.session.getSnapshot().identity?.id === this.owner) this.set({ ...this.view, notice: this.view.phase === 'ready' && this.view.selected ? 'Workspace created and selected.' : 'Workspace created. Its selection could not be confirmed; refresh your workspaces.' });
      return true;
    } catch (error) {
      if (!this.current(generation)) return confirmed;
      if (this.intent && error instanceof HttpFailure && [403, 409, 422].includes(error.status)) {
        this.intent.state = error.status === 409 ? 'conflict' : 'rejected';
        this.set({ ...empty, phase: 'uncertain', pending: this.pending(), error: true, notice: error.status === 409
          ? 'This creation request could not be reconciled. Check your workspaces before starting a separate request.'
          : 'Workspace creation was rejected. Check the name and refresh your workspaces.' });
      } else this.set({ ...empty, phase: 'uncertain', pending: this.pending(), error: true,
        notice: 'Creation could not be confirmed. Check your workspaces or retry the same request. A new request could create another workspace.' });
      return false;
    }
  }
  startSeparateCreation(): void {
    if (this.view.busy) return;
    this.intent = null; this.preference(); this.set({ ...this.view, pending: null, notice: '', error: false });
  }
}
