import { sourceLabel, type Hit, type Mode, type SearchProps } from '../Search';
import { Button, FileTypeIcon } from '../ui';
import s from './Search.module.css';

const scores = {lexical: 'Lexical score', semantic: 'Cosine similarity', hybrid: 'Reciprocal rank score'};

export function ResultCard({hit, rank, mode, onInspect, checked, toggle}: {
  hit: Hit; rank: number; mode: Mode; onInspect: SearchProps['onInspect'];
  checked?: boolean; toggle?: () => void;
}) {
  const evidence = checked !== undefined;
  const format = hit.original_filename.split('.').at(-1)?.toUpperCase();
  const match = hit.representation;
  function open() {
    if (evidence) onInspect(hit.document_id, hit.version_id, hit.start, {
      chunk_id: hit.chunk_id, extraction_id: hit.extraction_id, span_id: hit.span_id, generation: hit.generation,
    });
    else onInspect(hit.document_id, hit.version_id, match?.start ?? hit.start);
  }
  return <li className={evidence ? s.evidence : s.result} data-selected={checked}>
    <div className={s.bar}>
      <div className={s.row}>
        <span className={s.rank}>Rank {rank}</span>
        {(format === 'PDF' || format === 'DOCX' || format === 'TXT' || format === 'MD') &&
          <FileTypeIcon format={format} />}
        <h3><bdi>{hit.original_filename}</bdi></h3>
      </div>
      {toggle && <label className={s.pick}>
        <input type="checkbox" autoComplete="off" checked={checked}
          aria-label={`Select rank ${rank} for comparison`} onChange={toggle} /> Compare
      </label>}
    </div>
    {hit.locations.length > 0 && <div className={s.location}>Source · {sourceLabel(hit.locations[0])}
      {hit.locations.length > 1 && <> – {sourceLabel(hit.locations.at(-1)!)}</>}</div>}
    <pre dir="auto">{hit.text}</pre>
    <div className={s.bar}>
      <details>
        <summary>Source locations</summary>
        <div>{scores[mode]} {hit.score.toFixed(4)}</div>
        <div>Canonical code points [{hit.start}, {hit.end})</div>
        <ul>{hit.locations.map((loc,i) => <li key={i}>{sourceLabel(loc)}</li>)}</ul>
        {match && <div>Matched interval {match.start}–{match.end}
          {match.locations.map((loc,i) => <span key={i}> · {sourceLabel(loc)}</span>)}</div>}
      </details>
      <Button variant="ghost" id={`passage-${hit.chunk_id}`} onClick={open}
        aria-label={evidence ? `Open source rank ${rank}` : `Open source ${hit.original_filename}`}>Open source ↗</Button>
    </div>
  </li>;
}
