import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { checkReadiness, type Connection } from './api/health';
import { SessionClient } from './api/session';
import { WorkspacesClient } from './api/workspaces';
import { Workspaces } from './Workspaces';
import { Documents } from './Documents';

const messages: Record<Connection | 'loading', { title: string; detail: string }> = {
  loading: { title: 'Checking connection', detail: 'Contacting the application service…' },
  ready: { title: 'Service available', detail: 'The application service is ready.' },
  unavailable: { title: 'Service not ready', detail: 'A required service is unavailable. Try again shortly.' },
  disconnected: { title: 'Unable to connect', detail: 'The application service could not be reached. Check your connection and retry.' },
  error: { title: 'Connection check failed', detail: 'The service returned an unexpected response. Please retry.' },
};

export function ServiceConnection() {
  const [connection, setConnection] = useState<Connection | 'loading'>('loading');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 8000);
    setConnection('loading');
    checkReadiness(controller.signal)
      .then((result) => { if (active) setConnection(result); })
      .catch(() => { if (active) setConnection('disconnected'); })
      .finally(() => window.clearTimeout(timeout));
    return () => { active = false; controller.abort(); window.clearTimeout(timeout); };
  }, [attempt]);
  return (
    <section className="connection-panel" aria-labelledby="connection-heading">
      <div className="panel-heading"><h2 id="connection-heading">Service connection</h2><span className={`indicator ${connection}`} aria-hidden="true" /></div>
      <div role="status" aria-live="polite" aria-atomic="true">
        <h3>{messages[connection].title}</h3><p>{messages[connection].detail}</p>
      </div>
      <button className="text-button" type="button" disabled={connection === 'loading'} onClick={() => setAttempt(value => value + 1)}>
        {connection === 'loading' ? 'Checking…' : 'Check again'}
      </button>
    </section>
  );
}

export function Authentication({ client }: { client: SessionClient }) {
  const view = useSyncExternalStore(client.subscribe, client.getSnapshot);
  const alert = useRef<HTMLParagraphElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => { client.start(); return () => client.stop(); }, [client]);
  useEffect(() => { if (view.notice && view.error) alert.current?.focus(); }, [view.notice, view.error]);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const data = new FormData(form);
    const password = form.elements.namedItem('password');
    if (password instanceof HTMLInputElement) password.value = '';
    void client.login(String(data.get('email') ?? '').trim(), String(data.get('password') ?? ''));
  };
  return (
    <section className="auth-card" aria-labelledby="auth-heading" aria-busy={view.busy || view.phase === 'checking'}>
      <p className="card-kicker">Your Evidoc account</p>
      <h2 id="auth-heading">{view.phase === 'authenticated' ? 'You’re signed in.' : view.phase === 'checking' ? 'Checking your session…' : view.phase === 'uncertain' ? 'Let’s check your connection.' : 'Welcome back.'}</h2>
      {view.phase === 'anonymous' && <p className="card-intro">Sign in to continue to Evidoc.</p>}
      {view.notice && <p ref={alert} tabIndex={-1} role={view.error ? 'alert' : undefined} aria-live="polite" className={`notice ${view.error ? 'notice-error' : ''}`}>{view.notice}</p>}
      {view.phase === 'checking' && <p className="card-intro" aria-live="polite">Restoring your access. This should only take a moment.</p>}
      {view.phase === 'uncertain' && <button className="primary-button" type="button" onClick={() => void client.restore()}>Check session</button>}
      {view.phase === 'anonymous' && <form onSubmit={submit} aria-label="Sign in">
        <fieldset disabled={view.busy}>
          <label htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="username" required maxLength={254} placeholder="you@company.com" autoCapitalize="none" spellCheck={false} />
          <div className="password-label"><label htmlFor="password">Password</label><button className="text-button" type="button" aria-controls="password" aria-pressed={visible} onClick={() => setVisible(value => !value)}>{visible ? 'Hide password' : 'Show password'}</button></div>
          <input id="password" name="password" type={visible ? 'text' : 'password'} autoComplete="current-password" required maxLength={1024} />
          <button className="primary-button" type="submit">{view.busy ? 'Signing in…' : 'Sign in'}</button>
        </fieldset>
        <p className="account-note">Use an account provided for this environment.</p>
      </form>}
      {view.phase === 'authenticated' && view.identity && <div className="signed-in">
        <p className="session-badge"><span className="indicator ready" aria-hidden="true" />Session active</p>
        <dl><dt>Account ID</dt><dd>{view.identity.id}</dd></dl>
        <p className="card-intro">Your session is ready. Select a workspace to access its originals.</p>
        <button className="primary-button" type="button" disabled={view.busy} onClick={() => void client.logout()}>{view.busy ? 'Signing out…' : 'Sign out'}</button>
      </div>}
      <p className="privacy-note"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 9V6a5 5 0 0 1 10 0v3M4 9h12v9H4z" /></svg>Your access stays private to this browser.</p>
    </section>
  );
}

export function App() {
  const [client] = useState(() => new SessionClient());
  const [workspaces] = useState(() => new WorkspacesClient(client));
  const auth = useSyncExternalStore(client.subscribe, client.getSnapshot);
  const tenant = useSyncExternalStore(workspaces.subscribe, workspaces.getSnapshot);
  useEffect(() => { workspaces.start(); return () => workspaces.stop(); }, [workspaces]);
  return (
    <div className="app">
      <a className="skip-link" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
      <header className="app-header"><a className="wordmark" href="/" onClick={event => { event.preventDefault(); location.reload(); }} aria-label="Evidoc home"><span className="brand-icon" aria-hidden="true">e</span>Evidoc</a><span className="environment-label">Local development</span></header>
      <main id="main" className="main-content" tabIndex={-1}>
        <div className="introduction">{auth.phase === 'authenticated' && !auth.busy ? <><Workspaces key={auth.identity?.id} client={workspaces} />{tenant.phase === 'ready' && !tenant.busy && tenant.selected && <Documents key={auth.identity?.id + tenant.selected.id} session={client} workspace={tenant.selected} />}</> : <><p className="eyebrow">Evidence-first document intelligence</p><h1>Find passages.<br />Check the sources.</h1><p className="intro">Search your workspace by meaning or keywords, then compare excerpts from the original documents.</p><div className="principle"><span aria-hidden="true">01 /</span><p>Clarity at every step.<br /><span>Every passage links back to its source.</span></p></div></>}</div>
        <div className="access-column"><Authentication client={client} /><ServiceConnection /></div>
      </main>
      <footer><span>Built around evidence, clarity and trust.</span><span>Evidoc · Development edition</span></footer>
    </div>
  );
}
