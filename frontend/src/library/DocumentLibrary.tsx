import { useState } from 'react';
import type { Original } from '../api/documents';
import { Button, EmptyState, Input, Select } from '../ui';
import { DocumentRow, format, status, type Actions, type Checks } from './DocumentRow';
import s from './Library.module.css';

type List = { items: Original[]; checks: Checks; actions?: Actions };
export function DocumentTable({ items, checks, actions }: List) {
  return <table className={s.table} aria-label={actions ? 'Document library' : 'Recent documents'}>
    <thead><tr><th>Document</th><th>Size</th><th>Added</th><th>Preparation</th>{actions && <th>Actions</th>}</tr></thead>
    <tbody>{items.map(item => <DocumentRow key={item.id} {...{item, checks, actions}} />)}</tbody>
  </table>;
}

export function DocumentLibrary({ items, checks, actions, more }: List & { actions: Actions; more?: () => void }) {
  const [query, setQuery] = useState('');
  const [kind, setKind] = useState('');
  const [state, setState] = useState('');
  const [expanded, expand] = useState(false);
  const count = [query.trim(), kind, state].filter(Boolean).length;
  const visible = items.filter(item => item.original_filename.toLowerCase().includes(query.trim().toLowerCase())
    && (!kind || format(item) === kind) && (!state || status(item, checks) === state));
  return <div className={s.panel}>
    {items.length ? <>
      <div className={s.filters} data-expanded={expanded}>
        <Input id="filename-filter" type="search" label="Filename" placeholder="Filter by filename" autoComplete="off" value={query} onChange={e => setQuery(e.target.value)} />
        <Button variant="secondary" aria-expanded={expanded} onClick={() => expand(!expanded)}>
          {expanded ? 'Hide filters' : 'Show filters'} ({count})
        </Button>
        <Select label="Format" value={kind} onChange={e => setKind(e.target.value)}>
          <option value="">All formats</option>
          {['TXT','MD','PDF','DOCX'].map(value => <option key={value}>{value}</option>)}
        </Select>
        <Select label="Preparation" value={state} onChange={e => setState(e.target.value)}>
          <option value="">All statuses</option>
          {['Searchable','Needs extraction','Extracting','Extraction failed','Not indexed','Needs re-indexing','Indexing','Index failed','Unavailable','Unknown'].map(value => <option key={value}>{value}</option>)}
        </Select>
      </div>
      <div className={s.bar}><span role="status">{visible.length} of {items.length} loaded · Filters apply to loaded documents only · {count} active</span>
        {(query || kind || state) && <Button variant="ghost" onClick={() => { setQuery(''); setKind(''); setState(''); document.getElementById('filename-filter')?.focus(); }}>Clear filters</Button>}
      </div>
      {visible.length ? <DocumentTable {...{items:visible, checks, actions}} /> : <p className={s.empty}>No loaded documents match these filters.</p>}
    </> : <EmptyState heading="No accessible documents yet." description={actions.remove
      ? 'Upload a TXT, Markdown, PDF or DOCX file to start your library.'
      : 'Originals shared by a workspace owner or admin will appear here.'} />}
    {more && <Button variant="secondary" disabled={actions.busy} onClick={more}>Load more documents</Button>}
  </div>;
}
