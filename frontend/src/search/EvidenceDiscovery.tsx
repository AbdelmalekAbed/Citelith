import { useState } from 'react';
import type { Hit, SearchProps } from '../Search';
import { Button } from '../ui';
import { ResultCard } from './ResultCard';
import s from './Search.module.css';

export function EvidenceDiscovery({items, onInspect}: {items: Hit[]; onInspect: SearchProps['onInspect']}) {
  const [selected, select] = useState<string[]>([]);
  const [comparing, compare] = useState(false);
  return <>
    <div className={s.bar}>
      <span>Selections clear on a new search.</span>
      <Button variant="secondary" disabled={selected.length < 2}
        onClick={() => compare(!comparing)}>{comparing ? 'All passages' : `Compare selected (${selected.length})`}</Button>
    </div>
    <ol className={comparing ? s.comparing : s.list} aria-label={comparing ? 'Compared passages' : 'Evidence passages'}>
      {items.map((hit, index) => {
        const checked = selected.includes(hit.chunk_id);
        if (comparing && !checked) return null;
        return <ResultCard key={hit.chunk_id} {...{hit, onInspect, checked}} rank={index+1} mode="semantic"
          toggle={comparing ? undefined : () => select(checked
            ? selected.filter(id => id !== hit.chunk_id) : [...selected, hit.chunk_id])} />;
      })}
    </ol>
  </>;
}
