import type { SearchDestination } from '../shell/Shell';
import type { Original } from '../api/documents';
import type { Workspace } from '../api/workspaces';
import { Button } from '../ui';
import { DocumentTable } from './DocumentLibrary';
import { status, type Checks } from './DocumentRow';
import s from './Library.module.css';

type Props = {
  workspace: Workspace; items: Original[]; checks: Checks; ready: boolean;
  upload?: React.ReactNode; search: (destination: SearchDestination) => void; viewAll: () => void;
};
export function Overview({ workspace, items, checks, ready, upload, search, viewAll }: Props) {
  const recent = [...items].sort((a,b) => Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0,5);
  const states = items.map(item => status(item, checks));
  const indexed = states.filter(state => state === 'Searchable').length;
  const unknown = states.filter(state => state === 'Unknown' || state === 'Checking').length;
  const missing = states.filter(state => state === 'Unavailable').length;
  return <>
    <div className={s.hero}>
      <div className={s.bar}><strong>Welcome back</strong><span>Your role: {workspace.role}</span></div>
      <h1 id="overview-heading">{workspace.name}</h1>
      <button type="button" className={s.search} disabled={!ready} onClick={() => search('Search')}>
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/></svg>
        Search indexed passages <span aria-hidden="true">→</span>
      </button>
      <div className={s.tools}>{upload}<Button variant="secondary" disabled={!ready} onClick={() => search('Evidence Discovery')}>Find evidence</Button></div>
    </div>
    {ready && <div className={s.overview}>
      <div className={s.panel}>
      <div className={s.bar}><h2>Document preparation</h2><span>{items.length} loaded</span></div>
      {items.length > 0 ? <>
        <div className={s.stats}>
          <div><strong>{indexed} of {items.length}</strong> confirmed searchable by keyword</div>
          <div><strong>{items.length - indexed - missing - unknown}</strong> not indexed</div>
          <div><strong>{unknown}</strong> unverified</div>
          <div><strong>{missing}</strong> unavailable</div>
        </div>
        <progress aria-label="Confirmed keyword search coverage" max={items.length} value={indexed} />
      </> : <><p>No accessible documents yet.</p><p>After upload, extract text and index a document to make it searchable.</p></>}
      </div>
      {items.length > 0 && <div className={s.panel}>
        <div className={s.bar}><h2>Recent documents</h2><Button variant="ghost" onClick={viewAll}>View all</Button></div>
        <p>Latest uploads among loaded documents</p>
        <DocumentTable items={recent} checks={checks} />
      </div>}
    </div>}
  </>;
}
