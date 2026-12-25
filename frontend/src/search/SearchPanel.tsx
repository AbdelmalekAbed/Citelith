import { useLayoutEffect, useRef, useState, type FormEvent } from 'react';
import type { Coverage, Hit, Mode, SearchProps } from '../Search';
import { Button, EmptyState } from '../ui';
import { EvidenceDiscovery } from './EvidenceDiscovery';
import { ResultCard } from './ResultCard';
import { SearchCoverage } from './SearchCoverage';
import s from './Search.module.css';

const modes = {
  lexical: 'Match keywords in indexed text.',
  semantic: 'Find related meanings, even across languages.',
  hybrid: 'Combine keyword and semantic rankings.',
};

type Props = Pick<SearchProps, 'loaded'> & {
  comparing: boolean; compare: (value: boolean) => void; onInspect: (hit: Hit) => void;
  discovery: boolean; mode: Mode; query: string; items: Hit[]; coverage: Coverage | null;
  busy: boolean; notice: string; submit: (event: FormEvent<HTMLFormElement>) => void;
  cancel: () => void; changeMode: (mode: Mode) => void; edit: (value: string) => void;
};

const exact = 'Exact reference in excerpt';
function classify(reference: string, excerpt: string) {
  // Fold ASCII only. Unicode case folding would equate K with K and S with ſ.
  const upper = (text: string) => text.replace(/[a-z]/g, letter => letter.toUpperCase());
  const wanted = upper(reference);
  const components = wanted.split('-');
  const tokens = upper(excerpt).split(/[^\p{L}\p{M}\p{N}_-]+/u);
  if (tokens.includes(wanted)) return exact;
  const partial = tokens.some(token => {
    const parts = token.split('-');
    return (parts.length > 1 && parts[0] === components[0] && parts.some(part => /^\d+$/.test(part))) ||
      parts.some(part => part.length >= 3 && components.slice(1).includes(part));
  });
  return partial ? 'Partial reference match' : 'Related result';
}

export function SearchPanel({ discovery, mode, query, items, coverage, loaded, busy, notice,
  submit, cancel, changeMode, edit, onInspect, comparing, compare }: Props) {
  const reference = query.trim();
  const matches = !discovery && mode === 'lexical' && /^[A-Za-z]{2,10}(?:-[0-9]+)+$/.test(reference)
    ? items.map(hit => classify(reference, hit.text)) : null;
  const input = useRef<HTMLInputElement>(null);
  const [clipped, setClipped] = useState(false);
  useLayoutEffect(() => {
    const field = input.current;
    if (!field || !items.length) return;
    const measure = () => setClipped(field.scrollWidth > field.clientWidth);
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure);
    observer.observe(field);
    return () => observer.disconnect();
  }, [items]);
  const field = {
    id: 'workspace-query', autoFocus: true, dir: 'auto', value: query, maxLength: 256,
    required: true, readOnly: busy, autoComplete: 'off', spellCheck: false,
  };
  return <section id="workspace-search" className={s.page} aria-label="Workspace search">
    {!comparing && <>
    <h1>{discovery ? 'Evidence Discovery' : 'Search'}</h1>
    <form className={discovery ? s.mint : s.panel} onSubmit={submit}>
      {discovery ? <div className={s.bar}>
        <label htmlFor="workspace-query">Question or query</label>
        <strong>Semantic · Up to 5 passages</strong>
      </div> : <div className={s.row}>
        <fieldset className={s.modes} aria-label="Search mode" aria-describedby="mode-help" disabled={busy}>
          {(['lexical','semantic','hybrid'] as const).map(value =>
            <label key={value}>
              <input type="radio" name="mode" value={value} autoComplete="off"
                checked={value === mode} onChange={() => changeMode(value)} />
              <span>{value[0].toUpperCase() + value.slice(1)}</span>
            </label>)}
        </fieldset>
        <span id="mode-help">{modes[mode]}</span>
      </div>}
      <div className={s.entry}>
        <div className={s.field}>
          <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>
          </svg>
          {discovery ? <textarea {...field} rows={2} aria-describedby="evidence-help search-status"
            placeholder="What are the payment terms?" onChange={event => edit(event.target.value)}
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                if (!busy && query.trim()) event.currentTarget.form?.requestSubmit();
              }
            }} /> :
            <input ref={input} {...field} aria-label="Search indexed passages" aria-describedby="mode-help search-status"
              placeholder="Search indexed passages" onChange={event => edit(event.target.value)} />}
        </div>
        <Button type="submit" disabled={busy || !query.trim()}>{discovery ? 'Find evidence' : 'Search passages'}</Button>
        {busy && <Button variant="secondary" onClick={cancel}>Cancel search</Button>}
      </div>
      <SearchCoverage {...{coverage, loaded, mode}} />
    </form>
    {discovery && <div id="evidence-help" className={s.help}>
      <strong>Retrieved passages from your documents. No synthesized answer has been generated.</strong>
      <div>Passages may be related without answering your question. Check each source in context.</div>
    </div>}
    {!discovery && clipped && items.length > 0 && <div className={s.question}>
      <strong>Submitted query</strong><div dir="auto">{query}</div>
    </div>}
    <div id="search-status" role="status" aria-atomic="true" className={s.status}>
      {notice && <div className={s.row}><h2>{notice}</h2>
        {!discovery && items.length > 0 && <span>{items.length} result{items.length === 1 ? '' : 's'}</span>}
      </div>}
      {matches && matches.length > 0 && !matches.includes(exact) &&
        <p><strong>No exact reference found in these passages. Related results are shown below.</strong></p>}
      {notice === 'No matching passages.' && <p>Try different words or check indexing. Relevant information may still exist.</p>}
    </div>
    {!notice && <EmptyState heading={discovery ? 'Review sources side by side' : 'Find a passage'}
      description={discovery ? 'Enter a question, then select two or more passages to compare.' :
        'Enter a query to see ranked excerpts and open their original sources.'} />}
    </>}
    {discovery ? items.length > 0 && <EvidenceDiscovery {...{items, onInspect, query, comparing, compare}} /> :
      items.length > 0 && <ol className={s.list}>{items.map((hit, i) =>
        <ResultCard key={hit.chunk_id} {...{hit, query, mode, onInspect}} referenceLabel={matches?.[i]} rank={i+1} />)}</ol>}
  </section>;
}
