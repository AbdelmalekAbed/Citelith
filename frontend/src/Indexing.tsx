import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { MAX_PASSAGES, validID, type Original } from './api/documents';
import { HttpFailure, SessionClient } from './api/session';
import { EmbeddingPanel } from './Embedding';
import { type Workspace } from './api/workspaces';

type IndexState = { status: 'not_requested' | 'running' | 'failed' | 'succeeded'; chunk_count: number | null; outdated?: boolean };

function intent(account: string, workspace: string, doc: Original): string | null {
  const params = new URLSearchParams(location.hash.slice(1));
  const key = params.get('index_request');
  return params.get('account') === account && params.get('workspace') === workspace &&
    params.get('index_document') === doc.id && params.get('index_version') === doc.version_id &&
    validID(key) ? key : null;
}

function remember(account: string, workspace: string, doc: Original, key: string | null) {
  const params = new URLSearchParams(location.hash.slice(1));
  params.set('account', account);
  params.set('workspace', workspace);
  for (const name of ['index_request', 'index_document', 'index_version']) params.delete(name);
  if (key) {
    params.set('index_request', key);
    params.set('index_document', doc.id);
    params.set('index_version', doc.version_id);
  }
  history.replaceState(null, '', location.pathname + location.search + '#' + params.toString());
}

export function IndexPanel({ session, workspace, document: doc, revision, onDenied, showEmbeddings = false }: {
  session: SessionClient; workspace: Workspace; document: Original; revision: number; showEmbeddings?: boolean; onDenied?: () => void;
}) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [state, setState] = useState<IndexState | null>(null);
  const [notice, setNotice] = useState('Checking index…');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(() => intent(account, workspace.id, doc));
  const [reviewed, setReviewed] = useState(false);
  const epoch = useRef(0), working = useRef(false), boundAccount = useRef(account);
  const url = `/api/v1/workspaces/${workspace.id}/documents/${doc.id}/versions/${doc.version_id}/index`;
  const valid = (ticket: number) => ticket === epoch.current &&
    session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy &&
    session.getSnapshot().identity?.id === account;
  function parse(value: unknown): IndexState {
    if (!value || typeof value !== 'object') throw new Error('Invalid index');
    const row = value as Record<string, unknown>;
    if (row.workspace_id !== workspace.id || row.document_id !== doc.id || row.version_id !== doc.version_id ||
      typeof row.status !== 'string' || !['not_requested', 'running', 'failed', 'succeeded'].includes(row.status) ||
      (row.chunk_count !== null && (!Number.isInteger(row.chunk_count) || (row.chunk_count as number) < 1 ||
       (row.chunk_count as number) > MAX_PASSAGES))) throw new Error('Invalid index');
    return row as unknown as IndexState;
  }
  async function check() {
    if (working.current) return;
    const ticket = epoch.current;
    working.current = true;
    setBusy(true);
    setState(null);
    try {
      const result = await session.workspaceRequest(url);
      if (!result.ok) throw new HttpFailure(result.status);
      const data = parse(await result.json());
      if (valid(ticket)) {
        setState(data);
        setNotice(data.status === 'succeeded' ? 'Document available for lexical search.' :
          data.status === 'running' ? 'Indexing is pending. Check before retrying.' :
          data.status === 'failed' ? 'Indexing did not complete. Retry explicitly when permitted.' :
          data.outdated === true ? 'Indexed by an earlier version of Citelith. Index it again to include it in search.' :
          'Document has not been indexed.');
      }
    } catch (error) {
      if (valid(ticket) && error instanceof HttpFailure && [403, 404].includes(error.status)) onDenied?.();
      if (valid(ticket)) setNotice(error instanceof HttpFailure && error.status === 409 ?
        'Extract text before indexing this document.' : 'Index access could not be verified. Check again.');
    } finally {
      if (valid(ticket)) { working.current = false; setBusy(false); }
    }
  }
  useEffect(() => {
    boundAccount.current = account;
    setPending(intent(account, workspace.id, doc));
    void check();
    return () => { ++epoch.current; working.current = false; };
  }, [session, account, workspace.id, doc.id, doc.version_id, revision]);

  async function publish() {
    if (working.current || workspace.role === 'member') return;
    const params = new URLSearchParams(location.hash.slice(1));
    if (validID(params.get('index_request')) && !pending) {
      setNotice('Review the other pending index request first.');
      return;
    }
    const key = pending ?? crypto.randomUUID();
    remember(account, workspace.id, doc, key);
    setPending(key);
    const ticket = epoch.current;
    working.current = true;
    setBusy(true);
    setNotice('Indexing document…');
    try {
      const result = await session.workspaceRequest(url, { method: 'POST', headers: { 'Idempotency-Key': key } });
      if (!result.ok) throw new HttpFailure(result.status);
      const data = parse(await result.json());
      if (valid(ticket)) {
        setState(data);
        setPending(null);
        remember(account, workspace.id, doc, null);
        setNotice('Document available for lexical search.');
      }
    } catch (error) {
      if (valid(ticket) && error instanceof HttpFailure && [403, 404].includes(error.status)) onDenied?.();
      if (valid(ticket)) setNotice('Indexing could not be confirmed. Check status or retry the same request.');
    } finally {
      if (valid(ticket)) { working.current = false; setBusy(false); }
    }
  }
  if (auth.phase !== 'authenticated' || auth.busy || account !== boundAccount.current) return null;
  return <>
  <section className="text-extraction" aria-label="Document index" aria-busy={busy}>
    <h3>Document index</h3><p role="status">{notice}</p>
    {state?.chunk_count && <p>{state.chunk_count} indexed {state.chunk_count === 1 ? 'passage' : 'passages'}</p>}
    <button className="secondary-button" type="button" disabled={busy} onClick={() => void check()}>Check index</button>
    {workspace.role !== 'member' && (pending || (state && state.status !== 'succeeded')) &&
      <button data-primary className="secondary-button" type="button" disabled={busy} onClick={() => void publish()}>
        {pending ? 'Retry same indexing' : state?.outdated === true ? 'Re-index document' : 'Index document'}
      </button>}
    {pending && <details><summary>Review pending indexing</summary>
      <label className="check-label"><input type="checkbox" checked={reviewed}
        onChange={event => setReviewed(event.target.checked)} />I have checked the index outcome</label>
      <button type="button" disabled={busy || !reviewed} onClick={() => {
        remember(account, workspace.id, doc, null); setPending(null); setReviewed(false);
      }}>Clear reviewed indexing</button>
    </details>}
  </section>
    {showEmbeddings && state?.status === 'succeeded' && <EmbeddingPanel session={session} workspace={workspace} document={doc} onDenied={onDenied} />}
  </>;
}
