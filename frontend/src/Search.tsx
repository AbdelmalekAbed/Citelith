import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { validID } from './api/documents';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';

import type { SearchDestination } from './shell/Shell';
import { SourcePreview } from './search/SourcePreview';
import { SearchPanel } from './search/SearchPanel';

type Location = Record<string, unknown>;
export type Mode = 'lexical' | 'semantic' | 'hybrid';
export type Coverage = { lexical_documents: number; semantic_documents: number };
export type Citation = {
  chunk_id: string; extraction_id: string; span_id: string; generation: number;
};
export type Hit = Citation & {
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
      !Array.isArray(row.locations) || !row.locations.length || row.locations.length > 1024) throw new Error('Invalid search result');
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

export function validCitation(hit: Hit): boolean {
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

export type SearchProps = {
  session: SessionClient; workspace: Workspace;
  destination?: SearchDestination;
  loaded?: {total: number; indexed: number};
  onDenied?: () => void;
  revision: number;
};

export function WorkspaceSearch(props: SearchProps) {
  const { session, workspace, revision, destination = 'Search' } = props;
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  if (auth.phase !== 'authenticated' || auth.busy || !auth.identity) return null;
  const account = auth.identity.id;
  return <SearchSession key={[account, workspace.id, revision, destination].join(':')}
    {...props} account={account} discovery={destination === 'Evidence Discovery'} />;
}

function SearchSession({ session, workspace, onDenied, loaded, account, discovery }:
  SearchProps & {account: string; discovery: boolean}) {
  const [query, setQuery] = useState(''), [items, setItems] = useState<Hit[]>([]);
  const [mode, setMode] = useState<Mode>(discovery ? 'semantic' : 'lexical'), [coverage, setCoverage] = useState<Coverage | null>(null);
  const [busy, setBusy] = useState(false), [notice, setNotice] = useState('');
  const [source, inspect] = useState<Hit | null>(null);
  const [comparing, compare] = useState(false);
  const returning = useRef<string | null>(null);
  useEffect(() => {
    if (!source && returning.current) {
      document.getElementById(returning.current)?.focus();
      returning.current = null;
    }
  }, [source]);
  function clearResults() {
    inspect(null); compare(false);
    setItems([]); setCoverage(null); setNotice('');
  }
  const generation = useRef(0), working = useRef(false);
  function cancel() {
    clearResults();
    ++generation.current;
    working.current = false;
    setBusy(false);
    setNotice('Search cancelled.');
    document.getElementById('workspace-query')?.focus();
  }
  const valid = (ticket: number) => generation.current === ticket &&
    session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy &&
    session.getSnapshot().identity?.id === account;
  useEffect(() => () => { ++generation.current; }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (working.current || !query.trim()) return;
    document.getElementById('workspace-query')?.focus();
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
          error instanceof HttpFailure && error.status === 429 ? 'Too many requests. Please wait before searching again.' :
          discovery && error instanceof HttpFailure && error.status === 422 ? 'Try a shorter question or query.' :
          'Search access could not be verified. Check again.');
      }
    } finally {
      if (valid(ticket)) { setBusy(false); working.current = false; }
    }
  }
  return <>
    <div hidden={!!source}>
      <SearchPanel {...{discovery, mode, query, items, coverage, loaded, busy, notice, submit, cancel, comparing, compare}}
        onInspect={inspect}
        changeMode={next => { setMode(next); clearResults(); }}
        edit={value => { setQuery(value); clearResults(); }} />
    </div>
    {source && <SourcePreview key={source.chunk_id} hit={source} {...{session, workspace, discovery, comparing, mode, query}}
      back={() => { returning.current = 'passage-' + source.chunk_id; inspect(null); }}
      denied={() => { clearResults(); setNotice('Workspace or source access is no longer available.'); onDenied?.(); }} />}
  </>;
}
