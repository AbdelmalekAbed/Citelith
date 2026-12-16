import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { validID } from './api/documents';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';

type Location = Record<string, unknown>;
type Mode = 'lexical' | 'semantic' | 'hybrid';
type Coverage = { lexical_documents: number; semantic_documents: number };
const modeLabels: Record<Mode, string> = { lexical: 'Lexical', semantic: 'Semantic', hybrid: 'Hybrid' };
export type Citation = {
  chunk_id: string; extraction_id: string; span_id: string; generation: number;
};
type Hit = Citation & {
  index_id: string; sha256: string; offset_unit: string;
  document_id: string; version_id: string; start: number; end: number;
  text: string; score: number; original_filename: string; locations: Location[];
  representation?: {start: number; end: number; locations: Location[]};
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

function results(value: unknown, workspace: string, mode: Mode): Hit[] {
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
      [...row.text].length > 1000 || typeof row.score !== 'number' || !Number.isFinite(row.score) || row.score < (mode === 'semantic' ? -1 : 0) ||
      typeof row.original_filename !== 'string' || row.original_filename.length > 160 ||
      !Array.isArray(row.locations) || row.locations.length > 1024) throw new Error('Invalid search result');
    for (const loc of row.locations) {
      if (!loc || typeof loc !== 'object') throw new Error('Invalid source location');
      sourceLabel(loc as Location);
    }
    if (row.representation !== undefined) {
      const match = row.representation as Record<string, unknown> | null;
      if (mode === 'lexical' || !match || !Number.isInteger(match.start) || !Number.isInteger(match.end) ||
          (match.start as number) < (row.start as number) || (match.end as number) > (row.end as number) ||
          (match.end as number) <= (match.start as number) || !Array.isArray(match.locations) ||
          match.locations.length > 1024) throw new Error('Invalid representation location');
      for (const loc of match.locations) {
        if (!loc || typeof loc !== 'object') throw new Error('Invalid representation location');
        sourceLabel(loc as Location);
      }
    } else if (mode === 'semantic') throw new Error('Missing representation location');
    return row as unknown as Hit;
  });
}

function validCitation(hit: Hit): boolean {
  return validID(hit.extraction_id) && validID(hit.index_id) && validID(hit.span_id) &&
    Number.isSafeInteger(hit.generation) && hit.generation > 0 &&
    hit.offset_unit === 'unicode_code_points' && /^[0-9a-f]{64}$/.test(hit.sha256) &&
    hit.locations.length > 0 && hit.locations.every(loc => {
      const { start, end, intersection_start: left, intersection_end: right } = loc;
      return typeof start === 'number' && typeof end === 'number' &&
        Number.isInteger(start) && Number.isInteger(end) && start >= 0 &&
        left === Math.max(start, hit.start) && right === Math.min(end, hit.end) && left < right;
    });
}

function responseCoverage(value: unknown, mode: Mode): {coverage: Coverage | null; noIndex: boolean} {
  if (typeof value !== 'object' || value === null) throw new Error('Invalid search status');
  const result = value as Record<string, unknown>;
  if (mode === 'lexical' && result.coverage === undefined) return {coverage: null, noIndex: false};
  const raw = result.coverage as Record<string, unknown> | null;
  const noIndex = result.state === 'no_semantic_index';
  if (result.requested_mode !== mode || result.executed_mode !== (noIndex ? null : mode) ||
      (result.state !== 'searched' && !noIndex) || !raw ||
      !Number.isInteger(raw.lexical_documents) || !Number.isInteger(raw.semantic_documents) ||
      (raw.semantic_documents as number) < 0 ||
      (raw.semantic_documents as number) > (raw.lexical_documents as number) ||
      (noIndex && (raw.semantic_documents !== 0 || mode === 'lexical'))) throw new Error('Invalid search status');
  return {coverage: raw as unknown as Coverage, noIndex};
}

type SearchProps = {
  session: SessionClient; workspace: Workspace;
  onDenied?: () => void;
  onInspect: (document: string, version: string, offset: number, citation?: Citation) => void; revision: number;
};

export function WorkspaceSearch({ session, workspace, onInspect, onDenied, revision }: SearchProps) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [query, setQuery] = useState(''), [items, setItems] = useState<Hit[]>([]);
  const [discovery, setDiscovery] = useState(false);
  const [mode, setMode] = useState<Mode>('lexical'), [coverage, setCoverage] = useState<Coverage | null>(null);
  const [busy, setBusy] = useState(false), [notice, setNotice] = useState('');
  function clearResults() {
    setItems([]); setCoverage(null); setNotice('');
  }
  const generation = useRef(0), working = useRef(false), boundAccount = useRef(account);
  const boundWorkspace = useRef(workspace.id), boundRevision = useRef(revision);
  const valid = (ticket: number) => generation.current === ticket &&
    session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy &&
    session.getSnapshot().identity?.id === account;
  useEffect(() => {
    boundAccount.current = account; boundWorkspace.current = workspace.id; boundRevision.current = revision;
    clearResults(); setQuery(''); setBusy(false); working.current = false;
    return () => { ++generation.current; working.current = false; };
  }, [account, workspace.id, revision]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (working.current) return;
    working.current = true; setBusy(true); clearResults(); setNotice('Searching…');
    const ticket = ++generation.current;
    try {
      const result = await session.workspaceRequest(`/api/v1/workspaces/${workspace.id}/search`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query, limit: 5, ...(mode === 'lexical' ? {} : {mode}) }),
      });
      if (!result.ok) {
        if ([403, 404].includes(result.status) && (discovery || onDenied)) {
          if (valid(ticket)) { setNotice('Workspace or source access is no longer available.'); onDenied?.(); }
          return;
        }
        if (result.status === 503) {
          const problem: unknown = await result.json();
          const code = typeof problem === 'object' && problem !== null && 'code' in problem ? problem.code : '';
          if (valid(ticket) && code === 'source_unavailable') onDenied?.();
          if (valid(ticket)) setNotice(code === 'source_unavailable' ? 'Source verification failed. Refresh documents.' :
            discovery && code === 'model_unavailable' ? 'The local model or embedding worker is unavailable.' :
            code === 'model_unavailable' ? 'The local search model is unavailable.' :
            code === 'query_inference_deadline' || code === 'query_deadline' ? 'Search timed out. Try again.' :
            'Search could not be completed.');
          return;
        }
        throw new HttpFailure(result.status);
      }
      const body: unknown = await result.json();
      const status = responseCoverage(body, mode);
      const hits = results(body, workspace.id, mode);
      if (discovery && (hits.length > 5 || hits.some(hit => !validCitation(hit)) || new Set(hits.map(hit => hit.chunk_id)).size !== hits.length)) {
        throw new Error('Invalid citation');
      }
      if (status.noIndex && hits.length) throw new Error('Invalid empty-index response');
      if (valid(ticket)) {
        setItems(hits); setCoverage(status.coverage);
        setNotice(status.noIndex ? 'No documents have completed semantic indexing.' :
          hits.length && discovery ? `${hits.length} ranked passage${hits.length === 1 ? '' : 's'}` :
          hits.length ? `Ranked ${mode} passages` : 'No matching passages.');
      }
    } catch (error) {
      if (valid(ticket)) {
        setItems([]);
        setNotice(error instanceof Error && error.name === 'AbortError' ? 'Search timed out. Try again.' :
          discovery && error instanceof HttpFailure && error.status === 429 ? 'Too many requests. Wait before searching again.' :
          discovery && error instanceof HttpFailure && error.status === 422 ? 'Try a shorter question or query.' :
          'Search access could not be verified. Check again.');
      }
    } finally {
      if (valid(ticket)) { setBusy(false); working.current = false; }
    }
  }
  if (auth.phase !== 'authenticated' || auth.busy || account !== boundAccount.current ||
      workspace.id !== boundWorkspace.current || revision !== boundRevision.current) return null;
  return <section className="workspace-search" aria-label="Workspace search" aria-busy={busy}>
    <div className="search-switch" role="group" aria-label="Search experience">
      {['Search workspace', 'Evidence discovery'].map((label, i) =>
        <button key={label} type="button" disabled={busy} aria-pressed={discovery === Boolean(i)}
          onClick={() => {
            if (discovery === Boolean(i)) return;
            clearResults(); setDiscovery(Boolean(i)); setMode(i ? 'semantic' : 'lexical');
          }}>{label}</button>)}
    </div>
    <h2>{discovery ? 'Evidence discovery' : 'Search workspace'}</h2>
    {discovery && <p>These passages are retrieved from your documents. No synthesized answer has been generated.</p>}
    <form onSubmit={event => void submit(event)}>
      {!discovery && <><label htmlFor="workspace-search-mode">Search mode</label>
      <select id="workspace-search-mode" value={mode} disabled={busy} onChange={event => {
        setMode(event.target.value as Mode); setItems([]); setCoverage(null); setNotice('');
      }}>
        {Object.entries(modeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></>}
      <label htmlFor="workspace-query">{discovery ? 'Question or query' : 'Search indexed passages'}</label>
      <input id="workspace-query" value={query} maxLength={256} required disabled={busy}
        autoComplete="off" spellCheck={false} onChange={event => { setQuery(event.target.value); if (discovery) clearResults(); }} />
      <button className="primary-button" type="submit" disabled={busy || !query.trim()}>{discovery ? 'Find evidence' : 'Search passages'}</button>
    </form>
    <p role="status">{notice}</p>
    {coverage && <p>Semantic indexing covers {coverage.semantic_documents} of {coverage.lexical_documents} indexed documents.</p>}
    {discovery && coverage && coverage.semantic_documents < coverage.lexical_documents &&
      <p className="notice">Partial coverage. Only documents with completed embeddings can appear.</p>}
    {discovery ? items.length > 0 && <EvidenceCards items={items} onInspect={onInspect} /> : <ol>{items.map(hit => <li key={hit.chunk_id}>
      <h3>{hit.original_filename}</h3>
      <p>{mode === 'semantic' ? 'Cosine similarity' : mode === 'hybrid' ? 'Reciprocal rank score' : 'Lexical score'} {hit.score.toFixed(4)}</p><pre>{hit.text}</pre>
      <details><summary>Source locations</summary>
        <ul>{hit.locations.map((location, i) => <li key={i}>{sourceLabel(location)}</li>)}</ul>
      </details>
      {hit.representation && <p>Matched interval {hit.representation.start}–{hit.representation.end}
        {hit.representation.locations.map((location, i) => <span key={i}> · {sourceLabel(location)}</span>)}</p>}
      <button className="secondary-button" type="button" onClick={() => onInspect(hit.document_id, hit.version_id, hit.representation?.start ?? hit.start)}>Inspect source {hit.original_filename}</button>
    </li>)}</ol>}
  </section>;
}


function EvidenceCards({ items, onInspect }: { items: Hit[]; onInspect: SearchProps['onInspect'] }) {
  const [selected, select] = useState<string[]>([]);
  const [comparing, compare] = useState(false);
  return <>
    <div className="comparison-bar">
      <span>Semantic · Up to 5 passages</span>
      <button type="button" className="secondary-button" disabled={selected.length < 2}
        onClick={() => compare(!comparing)}>{comparing ? 'All passages' : `Compare selected (${selected.length})`}</button>
    </div>
    <p className="evidence-help">Check each source for context and relevance. Selections clear on a new search.</p>
    <ol className={comparing ? 'evidence-grid comparing' : 'evidence-grid'}>
      {items.map((hit, index) => {
        const checked = selected.includes(hit.chunk_id);
        if (comparing && !checked) return null;
        const last = hit.locations.at(-1)!;
        return <li key={hit.chunk_id} className={checked ? 'picked' : ''}>
          <details key={String(comparing)} open={comparing || index === 0}>
            <summary><bdi>{hit.original_filename}</bdi>
              <span>Rank {index + 1} · {sourceLabel(hit.locations[0])}
                {hit.locations.length > 1 && <> – {sourceLabel(last)}</>}</span>
            </summary>
            <pre dir="auto">{hit.text}</pre>
            {hit.locations.length > 2 && <details><summary>All source locations</summary>
              <ul>{hit.locations.map((loc,i) => <li key={i}>{sourceLabel(loc)}</li>)}</ul>
            </details>}
            <small>Canonical code points [{hit.start}, {hit.end})</small>
          </details>
          <div className="evidence-actions">
            {!comparing && <label className="check-label">
              <input type="checkbox" autoComplete="off" checked={checked}
                aria-label={`Select rank ${index+1} for comparison`}
                onChange={() => select(checked ? selected.filter(id => id !== hit.chunk_id) : [...selected, hit.chunk_id])} />
              Compare</label>}
            <button type="button" className="text-button" id={`passage-${hit.chunk_id}`} aria-label={`Open source rank ${index+1}`}
              onClick={() => onInspect(hit.document_id, hit.version_id, hit.start,
                {chunk_id: hit.chunk_id, extraction_id: hit.extraction_id,
                  span_id: hit.span_id, generation: hit.generation})}>Open source ↑</button>
          </div>
        </li>;
      })}
    </ol>
  </>;
}
