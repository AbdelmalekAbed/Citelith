import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { validID } from './api/documents';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';

type Location = Record<string, unknown>;
type Hit = {
  chunk_id: string; document_id: string; version_id: string; start: number; end: number;
  text: string; score: number; original_filename: string; locations: Location[];
};

export function sourceLabel(location: Location): string {
  const positive = (value: unknown) => Number.isInteger(value) && (value as number) > 0;
  if (location.kind === 'line' && positive(location.number)) return `Line ${location.number}`;
  if (location.kind === 'page' && positive(location.page)) return `Physical page ${location.page}`;
  if ((location.kind === 'paragraph' || location.kind === 'heading') && positive(location.paragraph) && positive(location.block)) {
    return `${location.kind === 'heading' ? 'Heading' : 'Paragraph'} ${location.paragraph} · Block ${location.block}`;
  }
  if (location.kind === 'cell' && [location.table, location.row, location.cell, location.paragraph].every(positive)) {
    return `Table ${location.table} · Row ${location.row} · Cell ${location.cell} · Paragraph ${location.paragraph}`;
  }
  throw new Error('Invalid source location');
}

function results(value: unknown, workspace: string): Hit[] {
  if (!value || typeof value !== 'object' || !('items' in value) || !Array.isArray(value.items) || value.items.length > 10) {
    throw new Error('Invalid search results');
  }
  return value.items.map((entry: unknown) => {
    if (!entry || typeof entry !== 'object') throw new Error('Invalid search result');
    const row = entry as Record<string, unknown>;
    if (row.workspace_id !== workspace || !validID(row.chunk_id) || !validID(row.document_id) ||
      !validID(row.version_id) || !Number.isInteger(row.start) || !Number.isInteger(row.end) ||
      (row.start as number) < 0 || (row.end as number) > 1048576 || (row.end as number) <= (row.start as number) ||
      typeof row.text !== 'string' || [...row.text].length !== (row.end as number) - (row.start as number) ||
      [...row.text].length > 1000 || typeof row.score !== 'number' || !Number.isFinite(row.score) || row.score < 0 ||
      typeof row.original_filename !== 'string' || row.original_filename.length > 160 ||
      !Array.isArray(row.locations) || row.locations.length > 1024) throw new Error('Invalid search result');
    for (const loc of row.locations) {
      if (!loc || typeof loc !== 'object') throw new Error('Invalid source location');
      sourceLabel(loc as Location);
    }
    return row as unknown as Hit;
  });
}

export function WorkspaceSearch({ session, workspace, onInspect, revision }: {
  session: SessionClient; workspace: Workspace;
  onInspect: (document: string, version: string, offset: number) => void; revision: number;
}) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [query, setQuery] = useState(''), [items, setItems] = useState<Hit[]>([]);
  const [busy, setBusy] = useState(false), [notice, setNotice] = useState('');
  const generation = useRef(0), working = useRef(false), boundAccount = useRef(account);
  const boundWorkspace = useRef(workspace.id), boundRevision = useRef(revision);
  const valid = (ticket: number) => generation.current === ticket &&
    session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy &&
    session.getSnapshot().identity?.id === account;
  useEffect(() => {
    boundAccount.current = account; boundWorkspace.current = workspace.id; boundRevision.current = revision;
    setItems([]); setNotice(''); setQuery(''); setBusy(false); working.current = false;
    return () => { ++generation.current; working.current = false; };
  }, [account, workspace.id, revision]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (working.current) return;
    working.current = true; setBusy(true); setItems([]); setNotice('Searching…');
    const ticket = ++generation.current;
    try {
      const result = await session.workspaceRequest(`/api/v1/workspaces/${workspace.id}/search`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query, limit: 5 }),
      });
      if (!result.ok) throw new HttpFailure(result.status);
      const hits = results(await result.json(), workspace.id);
      if (valid(ticket)) { setItems(hits); setNotice(hits.length ? 'Ranked lexical passages' : 'No matching passages.'); }
    } catch {
      if (valid(ticket)) { setItems([]); setNotice('Search access could not be verified. Check again.'); }
    } finally {
      if (valid(ticket)) { setBusy(false); working.current = false; }
    }
  }
  if (auth.phase !== 'authenticated' || auth.busy || account !== boundAccount.current ||
      workspace.id !== boundWorkspace.current || revision !== boundRevision.current) return null;
  return <section className="workspace-search" aria-label="Workspace search" aria-busy={busy}>
    <h2>Search workspace</h2>
    <form onSubmit={event => void submit(event)}>
      <label htmlFor="workspace-query">Search indexed passages</label>
      <input id="workspace-query" value={query} maxLength={256} required disabled={busy}
        autoComplete="off" onChange={event => setQuery(event.target.value)} />
      <button className="primary-button" type="submit" disabled={busy || !query.trim()}>Search passages</button>
    </form>
    <p role="status">{notice}</p>
    <ol>{items.map(hit => <li key={hit.chunk_id}>
      <h3>{hit.original_filename}</h3>
      <p>Lexical score {hit.score.toFixed(4)}</p><pre>{hit.text}</pre>
      <details><summary>Source locations</summary>
        <ul>{hit.locations.map((location, i) => <li key={i}>{sourceLabel(location)}</li>)}</ul>
      </details>
      <button className="secondary-button" type="button" onClick={() => onInspect(hit.document_id, hit.version_id, hit.start)}>Inspect source {hit.original_filename}</button>
    </li>)}</ol>
  </section>;
}
