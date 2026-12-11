import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { WorkspacesClient } from './api/workspaces';

export function Workspaces({ client }: { client: WorkspacesClient }) {
  const view = useSyncExternalStore(client.subscribe, client.getSnapshot);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  const [separate, setSeparate] = useState(false);
  const alert = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (view.notice && view.error) alert.current?.focus(); }, [view.notice, view.error]);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!event.currentTarget.reportValidity()) return;
    const done = view.pending ? await client.retryCreation(name) : await client.create(name);
    if (done) { setName(''); setOpen(false); }
  };
  return (
    <section className="workspaces" aria-labelledby="workspaces-heading" aria-busy={view.busy}>
      <p className="eyebrow">Your team’s space</p>
      <div className="workspace-title"><h1 id="workspaces-heading">Workspaces</h1><button type="button" className="secondary-button" disabled={view.busy} onClick={() => void client.refresh()}>Refresh workspaces</button></div>
      <p className="intro">Choose where you’d like to work, or create a space for your team.</p>
      {view.notice && <p ref={alert} tabIndex={-1} role={view.error ? 'alert' : undefined} aria-live="polite" className={`notice ${view.error ? 'notice-error' : ''}`}>{view.notice}</p>}
      {(view.phase === 'idle' || view.phase === 'loading') && <p role="status">Loading your workspaces…</p>}
      {view.phase === 'uncertain' && !view.pending && <button className="secondary-button" disabled={view.busy} type="button" onClick={() => void client.refresh()}>Try workspace check again</button>}
      {view.pending && <div className="workspace-recovery" aria-labelledby="pending-heading">
        <h2 id="pending-heading">Review your previous creation</h2>
        <p>{view.pending.state === 'rejected' ? 'The request was rejected. Check your workspaces before starting again.' : 'Its outcome needs a check. Retry the original request to avoid creating another workspace.'}</p>
        <button className="secondary-button" disabled={view.busy} type="button" onClick={() => void client.refresh()}>Check available workspaces</button>
        {view.pending.name && <p className="pending-name">Requested name: <strong>{view.pending.name}</strong></p>}
        <form aria-label="Retry workspace creation" onSubmit={submit}>
          {!view.pending.name && <><label htmlFor="retry-name">Original workspace name</label><input id="retry-name" value={name} onChange={event => setName(event.target.value)} required maxLength={160} disabled={view.busy} /><p className="account-note">Re-enter the original name. This continues your previous request.</p></>}
          <button className="primary-button" type="submit" disabled={view.busy}>{view.busy ? 'Checking creation…' : 'Retry original creation'}</button>
        </form>
        <details className="separate-request"><summary>Start a separate creation instead</summary><p>A separate request may create another workspace. Check the available list first.</p><label className="check-label"><input type="checkbox" checked={separate} onChange={event => setSeparate(event.target.checked)} />I intend to create a separate workspace</label><button type="button" className="secondary-button" disabled={view.busy || !separate} onClick={() => { client.startSeparateCreation(); setSeparate(false); setName(''); setOpen(true); }}>Start separate creation</button></details>
      </div>}
      {view.phase === 'ready' && <>
        {view.selected && <article className="selected-workspace" aria-labelledby="selected-heading">
          <p className="card-kicker">Selected workspace</p><h2 id="selected-heading">{view.selected.name}</h2><p className="role-badge">Your role: <strong>{view.selected.role}</strong></p><p>Private originals and text extraction are available below. Assistant features are not available yet.</p><button className="text-button" type="button" onClick={() => document.getElementById('workspace-list')?.focus()}>Switch workspace</button>
        </article>}
        <div role="group" id="workspace-list" className="workspace-list" tabIndex={-1} aria-label="Available workspaces">
          <h2>{view.items.length ? 'Available workspaces' : 'Your first workspace starts here.'}</h2>
          {view.items.length === 0 && <p>You don’t have an accessible workspace yet. Create one to get started.</p>}
          <ul>{view.items.map(item => <li key={item.id}><div><span className="workspace-name">{item.name}</span><span className="workspace-role">{item.role}</span></div><button type="button" className="secondary-button" disabled={view.busy || view.selected?.id === item.id} aria-label={`${view.selected?.id === item.id ? 'Selected' : 'Select'} workspace ${item.name}`} onClick={() => void client.select(item.id)}>{view.selected?.id === item.id ? 'Selected' : 'Select'}</button></li>)}</ul>
          {view.next && <button className="secondary-button" disabled={view.busy} type="button" onClick={() => void client.more()}>Load more workspaces</button>}
        </div>
      </>}
      {!view.pending && <div className="create-workspace">
        {!open ? <button className="primary-button" type="button" disabled={view.busy} onClick={() => setOpen(true)}>Create workspace</button> : <form aria-label="Create workspace" onSubmit={submit}>
          <h2>Create a workspace</h2><label htmlFor="workspace-name">Workspace name</label><input id="workspace-name" value={name} onChange={event => setName(event.target.value)} required maxLength={160} disabled={view.busy} autoComplete="off" />
          <p className="account-note">You’ll be the initial owner of this workspace.</p><button className="primary-button" type="submit" disabled={view.busy}>{view.busy ? 'Creating workspace…' : 'Create and select workspace'}</button><button className="text-button" type="button" disabled={view.busy} onClick={() => { setName(''); setOpen(false); }}>Cancel creation</button>
        </form>}
      </div>}
    </section>
  );
}
