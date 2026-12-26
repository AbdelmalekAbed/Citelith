import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { MAX_PASSAGES, validID, type Original } from './api/documents';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';

const states = ['not_requested', 'queued', 'running', 'succeeded', 'failed', 'cancelled'] as const;
type State = typeof states[number];
type Job = {
  status: State;
  worker: 'ready' | 'stopped' | 'unavailable';
  attempt: number;
  completed_chunks?: number;
  total_chunks?: number;
};
type Intent = { action: 'enqueue' | 'retry'; key: string };
type Action = Intent['action'] | 'cancel';

const fragmentKeys = ['embedding_enqueue', 'embedding_retry', 'embedding_document', 'embedding_version'];

function readIntent(account: string, workspace: string, doc: Original): Intent | null {
  const params = new URLSearchParams(location.hash.slice(1));
  if (params.get('account') !== account || params.get('workspace') !== workspace ||
    params.get('embedding_document') !== doc.id || params.get('embedding_version') !== doc.version_id) {
    return null;
  }
  for (const action of ['enqueue', 'retry'] as const) {
    const key = params.get('embedding_' + action);
    if (validID(key)) return { action, key };
  }
  return null;
}

function saveIntent(account: string, workspace: string, doc: Original, value: Intent | null) {
  const params = new URLSearchParams(location.hash.slice(1));
  for (const name of fragmentKeys) params.delete(name);
  if (value) {
    params.set('account', account);
    params.set('workspace', workspace);
    params.set('embedding_document', doc.id);
    params.set('embedding_version', doc.version_id);
    params.set('embedding_' + value.action, value.key);
  }
  const hash = params.toString();
  history.replaceState(null, '', location.pathname + location.search + (hash ? '#' + hash : ''));
}

export function EmbeddingPanel({ session, workspace, document: doc, onDenied }: {
  session: SessionClient; workspace: Workspace; document: Original; onDenied?: () => void;
}) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [job, setJob] = useState<Job | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<Intent | null>(null);
  const sequence = useRef(0), acting = useRef(false);
  const boundAccount = useRef(account);
  const url = `/api/v1/workspaces/${workspace.id}/documents/${doc.id}/versions/${doc.version_id}/embeddings`;
  const allowed = auth.phase === 'authenticated' && !auth.busy && Boolean(account);
  const canWrite = workspace.role === 'owner' || workspace.role === 'admin';
  const valid = (ticket: number) => {
    const current = session.getSnapshot();
    return ticket === sequence.current && current.phase === 'authenticated' &&
      !current.busy && current.identity?.id === account;
  };
  function parse(raw: unknown): Job {
    if (!raw || typeof raw !== 'object') throw new Error('Invalid embedding status');
    const row = raw as Record<string, unknown>;
    if (row.workspace_id !== workspace.id || row.document_id !== doc.id ||
        row.version_id !== doc.version_id || !states.includes(row.status as State) ||
        !['ready', 'stopped', 'unavailable'].includes(String(row.worker)) ||
        !Number.isInteger(row.attempt) || Number(row.attempt) < 0 || Number(row.attempt) > 3) {
      throw new Error('Invalid embedding status');
    }
    if (row.status !== 'not_requested') {
      const total = Number(row.total_chunks), done = Number(row.completed_chunks);
      if (!validID(row.id) || !Number.isInteger(row.total_chunks) || total < 1 || total > MAX_PASSAGES ||
          !Number.isInteger(row.completed_chunks) || done < 0 || done > total) {
        throw new Error('Invalid embedding progress');
      }
    }
    return row as unknown as Job;
  }
  async function check(ticket: number) {
    try {
      const response = await session.workspaceRequest(url);
      if (!response.ok) throw new HttpFailure(response.status);
      const current = parse(await response.json());
      if (valid(ticket)) setJob(current);
      return current;
    } catch (error) {
      if (valid(ticket)) {
        if (error instanceof HttpFailure && [403, 404].includes(error.status)) onDenied?.();
        setJob(null);
        setMessage('Embedding status is unavailable. Check again.');
      }
      return null;
    }
  }
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    boundAccount.current = account;
    setJob(null);
    setMessage('');
    setBusy(false);
    acting.current = false;
    setPending(readIntent(account, workspace.id, doc));
    const ticket = ++sequence.current;
    let timeout: ReturnType<typeof setTimeout> | undefined;
    let delay = 1250;
    async function poll() {
      if (acting.current || !valid(ticket)) return;
      const result = await check(ticket);
      if (valid(ticket) && (result?.status === 'queued' || result?.status === 'running')) {
        timeout = setTimeout(() => void poll(), delay);
        delay = Math.min(delay * 1.5, 8000);
      }
    }
    if (allowed) void poll();
    return () => { ++sequence.current; clearTimeout(timeout); };
  }, [session, url, account, allowed, refresh]);

  async function act(action: Action) {
    if (!canWrite || !allowed || acting.current || (pending && action !== pending.action)) return;
    const params = new URLSearchParams(location.hash.slice(1));
    if (action !== 'cancel' && !pending &&
      (validID(params.get('embedding_enqueue')) || validID(params.get('embedding_retry')))) {
      setMessage('Review the other embedding request before starting a new one.');
      return;
    }
    acting.current = true;
    const ticket = ++sequence.current;
    setBusy(true);
    setMessage('');
    const intent: Intent | null = action === 'cancel' ? null :
      pending ?? { action, key: crypto.randomUUID() };
    if (intent) {
      setPending(intent);
      saveIntent(account, workspace.id, doc, intent);
    }
    try {
      const response = await session.workspaceRequest(url + (action === 'enqueue' ? '' : '/' + action), {
        method: 'POST', headers: intent ? { 'Idempotency-Key': intent.key } : {},
      });
      if (!response.ok) throw new HttpFailure(response.status);
      const current = parse(await response.json());
      if (valid(ticket)) {
        setJob(current);
        setPending(null);
        if (intent) saveIntent(account, workspace.id, doc, null);
        setRefresh(value => value + 1);
      }
    } catch (error) {
      if (valid(ticket)) {
        if (error instanceof HttpFailure && [401, 403, 404].includes(error.status)) { setJob(null); onDenied?.(); }
        setMessage(error instanceof HttpFailure && error.status === 429 ?
          'The embedding queue is full. Check status before retrying.' :
          'Request outcome is unconfirmed. Check status or retry explicitly.');
      }
    } finally {
      if (valid(ticket)) { acting.current = false; setBusy(false); }
    }
  }
  if (!allowed || boundAccount.current !== account) return null;
  const active = job?.status === 'queued' || job?.status === 'running';
  const retryable = job && (job.status === 'failed' || job.status === 'cancelled') && job.attempt < 3;
  return <section className="text-extraction" aria-label="Document embeddings" aria-busy={busy}>
    <h3>Document embeddings</h3>
    {job?.status === 'not_requested' && <p>Prepare this document for semantic search and Evidence Discovery.</p>}
    {job && <p role="status" data-active={active}>{
      job.status === 'not_requested' ? 'Embedding generation has not started.' :
      job.status === 'queued' ? 'Embedding job queued.' :
      job.status === 'running' ? `Embedding job running. ${job.completed_chunks} of ${job.total_chunks} chunks processed.` :
      job.status === 'succeeded' ? 'Embedding job completed.' :
      job.status === 'cancelled' ? 'Embedding job cancelled.' : 'Embedding job failed.'
    }</p>}
    {job && job.worker !== 'ready' && <p>{job.worker === 'unavailable' ?
      'The local model is unavailable.' : 'The embedding worker is offline.'}</p>}
    {message && <p role="status">{message}</p>}
    <button type="button" className="secondary-button" disabled={busy}
      onClick={() => setRefresh(value => value + 1)}>Check embeddings</button>
    {canWrite && pending && <button type="button" className="secondary-button" disabled={busy}
      data-primary onClick={() => void act(pending.action)}>Retry same embedding request</button>}
    {canWrite && pending && job && <details><summary>Review pending request</summary>
      <button type="button" className="secondary-button" disabled={busy} onClick={() => {
        saveIntent(account, workspace.id, doc, null);
        setPending(null);
        setMessage('');
      }}>Clear reviewed embedding request</button>
    </details>}
    {canWrite && !pending && job?.status === 'not_requested' &&
      <button type="button" className="secondary-button" disabled={busy}
        data-primary onClick={() => void act('enqueue')}>Generate embeddings</button>}
    {canWrite && !pending && active && <button type="button" className="secondary-button"
      disabled={busy} onClick={() => void act('cancel')}>Cancel embedding job</button>}
    {canWrite && !pending && retryable && <button type="button" className="secondary-button"
      disabled={busy} data-primary onClick={() => void act('retry')}>Retry embedding job</button>}
  </section>;
}
