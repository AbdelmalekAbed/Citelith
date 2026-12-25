import { useState } from 'react';
import { sourceLabel, type Hit, type Mode } from '../Search';
import { Button, FileTypeIcon } from '../ui';
import { Marked, MatchNote, passageMatches } from './Marked';
import { excerpt, type Match } from './matching';
import s from './Search.module.css';

const scores = {lexical: 'Lexical score', semantic: 'Cosine similarity', hybrid: 'Reciprocal rank score'};

function Excerpt({hit, found}: {hit: Hit; found: Match[]}) {
  const [expanded, setExpanded] = useState(false);
  const points = [...hit.text];
  const {start, end} = excerpt(points, found);
  if (!start && end === points.length) return <pre dir="auto"><Marked {...{points, found}} /></pre>;
  const id = 'excerpt-' + hit.chunk_id;
  return <>
    <pre dir="auto" id={id} data-before={!expanded && start > 0} data-after={!expanded && end < points.length}>
      {start > 0 && <span hidden={!expanded}><Marked {...{points, found}} end={start} /></span>}
      <Marked {...{points, found, start, end}} />
      {end < points.length && <span hidden={!expanded}><Marked {...{points, found}} start={end} /></span>}
    </pre>
    <Button variant="ghost" aria-controls={id} aria-expanded={expanded}
      onClick={() => setExpanded(!expanded)}>{expanded ? 'Show less' : 'Show more'}</Button>
  </>;
}

export function ResultCard({hit, query, rank, mode, onInspect, checked, toggle, referenceLabel}: {
  hit: Hit; query: string; rank: number; mode: Mode; onInspect: (hit: Hit) => void;
  referenceLabel?: string; checked?: boolean; toggle?: () => void;
}) {
  const evidence = checked !== undefined;
  const matches = passageMatches(query, hit, mode);
  return <li className={evidence ? s.evidence : s.result} data-selected={checked}>
    <div className={s.bar}>
      <div className={s.row}>
        <span className={s.rank}>Rank {rank}</span>
        <FormatBadge hit={hit} />
        <h3><bdi>{hit.original_filename}</bdi></h3>
      </div>
      {toggle && <label className={s.pick}>
        <input type="checkbox" autoComplete="off" checked={checked}
          aria-label={`Select rank ${rank} for comparison`} onChange={toggle} /> Compare
      </label>}
    </div>
    {hit.locations.length > 0 && <div className={s.location}>Source · {sourceLabel(hit.locations[0])}
      {hit.locations.length > 1 && <> – {sourceLabel(hit.locations.at(-1)!)}</>}</div>}
    {referenceLabel && <strong>{referenceLabel}</strong>}
    <MatchNote {...{matches, hit, mode}} />
    <Excerpt hit={hit} found={matches.found} />
    <div className={s.bar}>
      <Provenance {...{hit, mode}} />
      <Button variant="ghost" id={`passage-${hit.chunk_id}`} onClick={() => onInspect(hit)}
        aria-label={evidence ? `Open source rank ${rank}` : `Open source ${hit.original_filename}`}>Open source ↗</Button>
    </div>
  </li>;
}

export function Provenance({hit, mode, technical = false}: {hit: Hit; mode: Mode; technical?: boolean}) {
  const match = hit.representation;
  return (
    <details>
      <summary>{technical ? 'Technical provenance' : 'Source locations'}</summary>
      <div>{scores[mode]} {hit.score.toFixed(4)}</div>
      <div>Canonical code points [{hit.start}, {hit.end})</div>
      <ul>{hit.locations.map((loc,i) => <li key={i}>{sourceLabel(loc)}</li>)}</ul>
      {match && <div>Matched interval {match.start}–{match.end}
        {match.locations.map((loc,i) => <span key={i}> · {sourceLabel(loc)}</span>)}</div>}
      {technical && <>
        <div>Chunk · {hit.chunk_id}</div>
        <div>Version · {hit.version_id}</div>
        <div>Extraction · {hit.extraction_id}</div>
        <div>Span · {hit.span_id}</div>
        <div>SHA-256 · {hit.sha256}</div>
      </>}
    </details>
  );
}

export function FormatBadge({hit}: {hit: Hit}) {
  const format = hit.original_filename.split('.').at(-1)?.toUpperCase();
  return format === 'PDF' || format === 'DOCX' || format === 'TXT' || format === 'MD'
    ? <FileTypeIcon format={format} /> : null;
}
