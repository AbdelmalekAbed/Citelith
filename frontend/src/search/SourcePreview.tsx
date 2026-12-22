import { useEffect, useEffectEvent, useLayoutEffect, type RefObject, useRef, useState } from 'react';
import { original, successful } from '../api/documents';
import type { SessionClient } from '../api/session';
import { preview, run } from '../Extraction';
import { sourceLabel, validCitation, type Hit, type Mode, type SearchProps } from '../Search';
import { Button } from '../ui';
import { FormatBadge, Provenance } from './ResultCard';
import s from './SourcePreview.module.css';

type Segment = {label: string; text: string; start: unknown; end: unknown};
type Page = {parts: Segment[]; next: number | null; end: number};
type Props = Pick<SearchProps, 'session' | 'workspace'> & {
  hit: Hit; mode: Mode; discovery: boolean; comparing: boolean;
  back: () => void; denied: () => void;
};

async function readPage(session: SessionClient, workspace: string, hit: Hit, offset: number,
  current: () => boolean): Promise<Page> {
  const base = `/api/v1/workspaces/${workspace}/documents/${hit.document_id}`;
  const url = base + '/versions/' + hit.version_id + '/extraction';
  async function get(path: string, options?: RequestInit) {
    if (!current()) throw new Error('Cancelled');
    return await successful(await session.workspaceRequest(path, options)) as Record<string, unknown>;
  }
  const doc = original(await get(base), workspace);
  if (doc.status !== 'stored' || doc.id !== hit.document_id || doc.version_id !== hit.version_id ||
      doc.original_filename !== hit.original_filename || !validCitation(hit)) throw new Error('Source changed');
  const raw = await get(url);
  const state = run(raw, doc);
  if (state.status !== 'succeeded' || state.id !== hit.extraction_id || raw.generation !== hit.generation)
    throw new Error('Extraction changed');

  async function context(start: number) {
    const body = await get(url + '/preview?offset=' + start + '&limit=4096',
      start === hit.start ? {headers: {'X-Evidoc-Chunk': hit.chunk_id}} : {});
    const page = preview(body, doc);
    const end = body.end;
    if (page.run_id !== hit.extraction_id || body.span_id !== hit.span_id ||
        body.start !== start || body.offset_unit !== 'unicode_code_points' ||
        typeof end !== 'number' || !Number.isSafeInteger(end) || end <= start || end > start + 4096 ||
        (page.next_offset !== null && page.next_offset !== end)) throw new Error('Invalid context');
    const parts = page.locations ?? (page.lines ?? []).map(line => ({
      label: 'Line ' + line.number, text: line.text, start: line.preview_start, end: line.preview_end,
    }));
    return {parts, end, next: page.next_offset};
  }
  // The chunk header is valid only at the chunk start. Verify it before a
  // later representation or continuation, then fetch that page under its own authorization.
  const first = await context(hit.start);
  return offset === hit.start ? first : context(offset);
}

// Verify all visible coordinates together before marking any part of a page.
function reconstruct(page: Page, offset: number, hit: Hit, left: number, right: number) {
  let cursor = offset;
  const points = page.parts.flatMap(part => [...part.text]);
  for (const part of page.parts) {
    if (part.start !== cursor) return null;
    cursor += [...part.text].length;
    if (part.end !== cursor) return null;
  }
  const from = Math.max(offset, left), to = Math.min(page.end, right);
  if (cursor !== page.end || from >= to ||
      points.slice(from-offset, to-offset).join('') !== [...hit.text].slice(from-hit.start, to-hit.start).join('')) return null;
  return page.parts.map(part => {
    const chars = [...part.text];
    const a = Math.max(0, from - Number(part.start)), b = Math.min(chars.length, to - Number(part.start));
    return b <= a ? part.text : <>{chars.slice(0,a).join('')}<mark>{chars.slice(a,b).join('')}</mark>{chars.slice(b).join('')}</>;
  });
}

// DOM ranges use UTF-16 indices, independently of verified code-point offsets.
// Walk only the source text nodes so labels and markup cannot enter a match.
function occurrences(pre: HTMLPreElement, query: string) {
  const text = pre.textContent;
  if (!query || query.length > text.length) return [];
  const nodes: {node: Text; start: number}[] = [];
  const walker = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
  let offset = 0;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    nodes.push({node:node as Text, start:offset});
    offset += (node as Text).length;
  }
  const literal = new RegExp(query.replace(/[.*+?^\${}()|[\]\\]/g, '\\$&'), 'giu');
  const ranges: Range[] = [];
  let cursor = 0;
  for (const match of text.matchAll(literal)) {
    const range = document.createRange();
    const end = match.index + match[0].length;
    while (nodes[cursor+1]?.start <= match.index) cursor++;
    range.setStart(nodes[cursor].node, match.index - nodes[cursor].start);
    while (nodes[cursor+1]?.start < end) cursor++;
    range.setEnd(nodes[cursor].node, end - nodes[cursor].start);
    ranges.push(range);
  }
  return ranges;
}

function FindPassage({reader}: {reader: RefObject<HTMLElement | null>}) {
  const [query, setQuery] = useState('');
  const [ranges, setRanges] = useState<Range[]>([]);
  const [index, setIndex] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const current = ranges[index];
  function search(value: string) {
    setQuery(value);
    setIndex(0);
    // Keep each location separate so a range can never include a source label.
    const parts = reader.current?.querySelectorAll('pre') ?? [];
    setRanges(Array.from(parts).flatMap(pre => occurrences(pre, value)));
  }
  useLayoutEffect(() => {
    if (!current) return;
    if (typeof Highlight !== 'undefined') {
      CSS.highlights.set('passage-find', new Highlight(...ranges));
      const active = new Highlight(current);
      active.priority = 1;
      CSS.highlights.set('passage-current', active);
    }
    const box = current.getBoundingClientRect?.();
    if (box && (box.top < 230 || box.bottom > innerHeight - 30)) {
      window.scrollBy({top:box.top - innerHeight * 0.55, behavior:'instant'});
    }
    return () => {
      if (typeof Highlight !== 'undefined') {
        CSS.highlights.delete('passage-find');
        CSS.highlights.delete('passage-current');
      }
    };
  }, [current, ranges]);
  function step(direction: number) {
    if (ranges.length) setIndex(i => (i + direction + ranges.length) % ranges.length);
  }
  return <div className={s.find} role="search" aria-label="Loaded preview">
    <label htmlFor="passage-find">Find in passage</label>
    <span id="find-scope">Only the loaded preview page</span>
    <input id="passage-find" ref={input} aria-describedby="find-scope" autoComplete="off"
      value={query} onChange={event => search(event.target.value)}
      onKeyDown={event => {
        if (event.key === 'Enter' && !event.nativeEvent.isComposing) step(event.shiftKey ? -1 : 1);
      }} />
    <span role="status">{query && (current ? (index+1) + ' of ' + ranges.length : 'No matches')}</span>
    <Button variant="ghost" aria-label="Previous occurrence" disabled={!current} onClick={() => step(-1)}>↑</Button>
    <Button variant="ghost" aria-label="Next occurrence" disabled={!current} onClick={() => step(1)}>↓</Button>
    <Button variant="ghost" disabled={!query} onClick={() => { search(''); input.current?.focus(); }}>Clear</Button>
  </div>;
}

export function SourcePreview({session, workspace, hit, discovery, comparing, mode, back, denied}: Props) {
  const target = discovery ? hit : hit.representation ?? hit;
  const [offset, move] = useState(target.start);
  const [page, show] = useState<Page | null>(null);
  const reader = useRef<HTMLElement>(null);
  const unavailable = useEffectEvent(denied);
  useEffect(() => {
    let active = true;
    const owner = session.getSnapshot().identity?.id;
    function current() {
      const auth = session.getSnapshot();
      return active && !!owner && !auth.busy && auth.phase === 'authenticated' && auth.identity?.id === owner;
    }
    void readPage(session, workspace.id, hit, offset, current).then(
      result => { if (current()) show(result); },
      () => { if (current()) unavailable(); },
    );
    return () => { active = false; };
  }, [session, workspace.id, hit, offset]);
  useEffect(() => { if (page) reader.current?.focus(); }, [page]);

  const marked = page && reconstruct(page, offset, hit, target.start, target.end);
  const locations = target.locations.length ? target.locations : hit.locations;
  return <section className={s.preview} aria-label="Source preview"
    onKeyDown={event => { if (event.key === 'Escape') back(); }}>
    <div className={s.bar}>
      <Button variant="ghost" autoFocus onClick={back}>← Back to {comparing ? 'comparison' : discovery ? 'Evidence Discovery' : 'search'}</Button>
      <span>Extracted-text preview</span>
    </div>
    <div className={s.paper}>
      <header>
        <div className={s.title}><FormatBadge hit={hit} /><h1><bdi>{hit.original_filename}</bdi></h1></div>
        <div className={s.location}>Source · {sourceLabel(locations[0])}
          {locations.length > 1 && <> – {sourceLabel(locations.at(-1)!)}</>}</div>
      </header>
      {!page ? <p role="status">Checking source access…</p> : <>
        <FindPassage key={offset} reader={reader} />
        <article tabIndex={-1} aria-label="Extracted plain text" ref={reader}>
          {page.parts.map((part, i) => <div key={i} className={s.part}>
            <strong>{part.label}</strong>
            <pre dir="auto">{marked?.[i] ?? part.text}</pre>
          </div>)}
        </article>
        <div className={s.bar}>
          <span role="status">{marked ? 'Highlight verified against the passage' : 'Extracted text · No highlight on this page'}</span>
          {page.next !== null && <Button variant="secondary" onClick={() => {
            show(null); move(page.next!);
          }}>Continue text</Button>}
        </div>
        <Provenance hit={hit} mode={mode} technical />
      </>}
    </div>
  </section>;
}
