import { useEffect, useRef, useState } from 'react';
import type { Hit } from '../Search';
import { Button } from '../ui';
import { ResultCard } from './ResultCard';
import { SourceComparison } from './SourceComparison';
import s from './Search.module.css';

type Props = {
  items: Hit[]; query: string; onInspect: (hit: Hit) => void;
  comparing: boolean; compare: (value: boolean) => void;
};

export function EvidenceDiscovery({items, query, onInspect, comparing, compare}: Props) {
  const [selected, select] = useState<string[]>([]);
  const trigger = useRef<HTMLButtonElement>(null);
  const returning = useRef(false);
  useEffect(() => {
    if (!comparing && returning.current) {
      trigger.current?.focus();
      returning.current = false;
    }
  }, [comparing]);
  if (comparing) return <SourceComparison {...{query, onInspect}}
    passages={items.map((hit, i) => ({hit, rank: i + 1})).filter(({hit}) => selected.includes(hit.chunk_id))}
    back={() => { returning.current = true; compare(false); }} />;
  return <>
    <div className={s.bar}>
      <span>Selections clear on a new search.</span>
      <Button ref={trigger} variant="secondary" disabled={selected.length < 2}
        onClick={() => compare(true)}>Compare selected ({selected.length})</Button>
    </div>
    <ol className={s.list} aria-label="Evidence passages">
      {items.map((hit, index) => {
        const checked = selected.includes(hit.chunk_id);
        return <ResultCard key={hit.chunk_id} {...{hit, query, onInspect, checked}} rank={index+1} mode="semantic"
          toggle={() => select(checked ? selected.filter(id => id !== hit.chunk_id) : [...selected, hit.chunk_id])} />;
      })}
    </ol>
  </>;
}
