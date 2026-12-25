import { sourceLabel, type Hit } from '../Search';
import { Button } from '../ui';
import { Marked, MatchNote, passageMatches } from './Marked';
import { FormatBadge, Provenance } from './ResultCard';
import s from './Search.module.css';

export function SourceComparison({query, passages, back, onInspect}: {
  query: string; passages: {hit: Hit; rank: number}[];
  back: () => void; onInspect: (hit: Hit) => void;
}) {
  return <div className={s.page} onKeyDown={event => { if (event.key === 'Escape') back(); }}>
    <div className={s.bar}>
      <Button variant="ghost" autoFocus onClick={back}>← Back to Evidence Discovery</Button>
      <span>{passages.length} selected passages</span>
    </div>
    <h1>Source comparison</h1>
    <div className={s.question}><strong>Question or query</strong><div dir="auto">{query}</div></div>
    <ol className={s.comparing} aria-label="Compared passages">
      {passages.map(({hit, rank}, index) => {
        const matches = passageMatches(query, hit, 'semantic');
        return <li className={s.sheet} tabIndex={-1} id={'compared-' + hit.chunk_id} key={hit.chunk_id}>
        <div role="navigation" className={s.jump} aria-label={'Source ' + (index+1) + ' of ' + passages.length}>
          <strong>Source {index+1} of {passages.length}</strong>
          {passages.map(({hit: other}, i) => i !== index &&
            <Button key={other.chunk_id} variant="ghost" onClick={() => {
              const card = document.getElementById('compared-' + other.chunk_id);
              card?.focus({preventScroll:true});
              card?.scrollIntoView({block:'start'});
            }}><span>Go to {i+1} ·</span> <bdi>{other.original_filename}</bdi></Button>)}
        </div>
        <div className={s.bar}><span className={s.rank}>Rank {rank}</span><FormatBadge hit={hit} /></div>
        <h2><bdi>{hit.original_filename}</bdi></h2>
        <div className={s.location}>{sourceLabel(hit.locations[0])}
          {hit.locations.length > 1 && <> – {sourceLabel(hit.locations.at(-1)!)}</>}</div>
        <MatchNote {...{matches, hit}} mode="semantic" />
        <pre dir="auto"><Marked points={[...hit.text]} found={matches.found} /></pre>
        <Provenance hit={hit} mode="semantic" technical />
        <Button variant="secondary" id={'passage-' + hit.chunk_id} onClick={() => onInspect(hit)}
          aria-label={'Open source rank ' + rank}>Open source ↗</Button>
      </li>;
      })}
    </ol>
  </div>;
}
