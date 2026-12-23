import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { BrandMark, Button } from '../ui';
import s from './Shell.module.css';

// Keep boundary tabs inside the modal. Leaving for browser chrome triggers
// window focus revalidation, which can disable the intended return target.
export function cycleDialogFocus(event: KeyboardEvent<HTMLDialogElement>) {
  if (event.key !== 'Tab' || event.altKey || event.ctrlKey || event.metaKey) return;
  const controls = event.currentTarget.querySelectorAll<HTMLElement>('button:enabled, input:enabled');
  const first = controls[0], last = controls[controls.length - 1];
  if (first && event.target === (event.shiftKey ? first : last)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

function Brand() {
  return <a className={s.brand} href="/" onClick={event => {
    event.preventDefault();
    location.reload();
  }}><BrandMark aria-hidden="true" />Citelith</a>;
}

export function Welcome({ children, service }: { children: ReactNode; service?: ReactNode }) {
  return <main id="main" tabIndex={-1} className={s.welcome}>
    <div className={s.hero}>
      <Brand />
      <svg viewBox="0 0 500 310" aria-hidden="true" className={s.art}>
        <defs>
          <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
            <circle cx="10" cy="10" r="1" fill="currentColor" opacity=".22"/>
          </pattern>
        </defs>
        <rect width="500" height="310" fill="url(#grid)"/>
        <g stroke="currentColor" strokeWidth="2" fill="var(--ev-surface)">
          <rect x="153" y="49" width="178" height="218" rx="12" transform="rotate(-14 242 158)" />
          <rect x="170" y="40" width="178" height="218" rx="12" transform="rotate(10 259 149)" />
          <rect x="152" y="43" width="178" height="218" rx="12"/>
          <path d="M176 76h65" strokeWidth="10"/>
          <path d="M176 105h130m-130 15h113m-113 58h105m-105 15h130m-130 15h84m-84 15h97" opacity=".35" strokeWidth="5"/>
          <rect x="170" y="134" width="141" height="27" rx="4" fill="var(--ev-primary-subtle)"/>
          <path d="M180 147h110" strokeWidth="5"/>
          <circle cx="312" cy="149" r="51" fill="var(--ev-primary-subtle)" fillOpacity=".7" strokeWidth="8"/>
          <path d="M348 185l47 47" strokeWidth="14" strokeLinecap="round"/>
          <path d="M276 148h61" strokeWidth="8"/>
        </g>
      </svg>
      <h1>Find passages.<br/>Check the sources.</h1>
      <p>Search by meaning or keywords and compare excerpts from your original documents.</p>
    </div>
    <div className={s.login}><div><Brand />{children}{service}</div></div>
  </main>;
}

const destinations = [
  ['Workspaces', '#workspaces-heading', 'M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z'],
  ['Overview', '#overview-heading', 'M3 11L12 3l9 8v10h-7v-7h-4v7H3z'],
  ['Documents', '#documents-heading', 'M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h5'],
  ['Search', '#workspace-search', 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6'],
  ['Evidence Discovery', '#workspace-search', 'M5 3h14v18H5zM9 7h6M9 11h6M9 15h3'],
] as const;

export type Destination = typeof destinations[number][0];
export type SearchDestination = Extract<Destination, 'Search' | 'Evidence Discovery'>;
export type Navigation = { active: Destination; navigate: (view: Destination) => void };

type Props = {
  navigationState?: Navigation;
  account: string;
  workspace?: string;
  busy: boolean;
  logout: () => void;
  children: ReactNode;
  service?: ReactNode;
};

export function Shell({ navigationState, account, workspace, busy, logout, children, service }: Props) {
  const [compact, collapse] = useState(false);
  const [menu, showMenu] = useState(false);
  const active = navigationState?.active ?? 'Workspaces';
  const drawer = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const accountBox = useRef<HTMLDivElement>(null);
  function visit(view: Destination, selector: string) {
    drawer.current?.close?.();
    navigationState?.navigate(view);
    requestAnimationFrame(() => {
      const destination = document.querySelector<HTMLElement>(selector);
      const target = destination?.getClientRects().length ? destination : document.getElementById('main');
      if (!target) return;
      target.tabIndex = -1;
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: 'start' });
    });
  }
  useEffect(() => {
    function resize() {
      if (innerWidth > 860 && drawer.current?.open) {
        drawer.current.close();
        document.querySelector<HTMLButtonElement>('aside [aria-current]')?.focus();
      }
    }
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, []);
  useEffect(() => {
    if (!menu) return;
    function outside(event: Event) {
      if (!accountBox.current?.contains(event.target as Node)) showMenu(false);
    }
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
    };
  }, [menu]);

  function navigation(small: boolean) {
    return <nav aria-label="Main">
      {destinations.map(([label, selector, path], i) =>
        <button key={label} aria-label={label} title={label} disabled={i > 0 && !workspace}
          aria-current={active === label ? 'location' : undefined}
          onClick={() => visit(label, selector)}>
          <svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true">
            <path d={path} stroke="currentColor" strokeWidth="1.8" fill="none" strokeLinejoin="round"/>
          </svg>{!small && label}
        </button>)}
    </nav>;
  }

  return <div className={s.layout} data-compact={compact}>
    <aside className={s.rail}>
      {compact ? <BrandMark aria-hidden="true" /> : <Brand />}
      {navigation(compact)}
      <Button variant="ghost" aria-label={compact ? 'Expand sidebar' : 'Collapse sidebar'}
        aria-expanded={!compact} onClick={() => collapse(!compact)}>{compact ? '»' : '«  Collapse'}</Button>
    </aside>
    <dialog onKeyDown={cycleDialogFocus} ref={drawer} className={s.drawer} aria-label="Navigation"
      onClick={event => {
        if (event.target === event.currentTarget && event.clientX >= event.currentTarget.getBoundingClientRect().right) {
          event.currentTarget.close();
        }
      }}>
      <Button variant="ghost" onClick={() => drawer.current?.close()}>Close navigation</Button>
      {navigation(false)}
    </dialog>
    <div className={s.body}>
      <header className={s.top}>
        <Button variant="ghost" className={s.mobile} aria-label="Open navigation" aria-haspopup="dialog"
          onClick={() => drawer.current?.showModal()}>☰</Button>
        {workspace && <button className={s.switcher} aria-label="Choose workspace" aria-description={workspace} title={workspace} onClick={() => {
          visit('Workspaces', '#workspace-list');
        }}>{workspace} ▾</button>}
        <strong>{workspace ? active : 'Citelith'}</strong>
        <div ref={accountBox} onKeyDown={event => {
          if (event.key === 'Escape') { showMenu(false); trigger.current?.focus(); }
        }}>
          <Button ref={trigger} variant="secondary" aria-expanded={menu} aria-controls="account-panel"
            onClick={() => showMenu(!menu)} aria-label="Account">Account ▾</Button>
          <div id="account-panel" hidden={!menu} className={s.menu}>
            <h2>You’re signed in.</h2>
            <dl><dt>Account ID</dt><dd>{account}</dd></dl>
            <Button loading={busy} loadingLabel="Signing out" onClick={logout}>Sign out</Button>
          </div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className={s.content}>{children}{service}</main>
    </div>
  </div>;
}
