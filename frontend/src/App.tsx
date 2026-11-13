import { useEffect, useState } from 'react';
import { checkReadiness, type Connection } from './api/health';

const messages: Record<Connection | 'loading', { title: string; detail: string }> = {
  loading: { title: 'Checking connection', detail: 'Contacting the application service…' },
  ready: { title: 'Service available', detail: 'The application service is ready.' },
  unavailable: { title: 'Service not ready', detail: 'A required service is unavailable. Try again shortly.' },
  disconnected: { title: 'Unable to connect', detail: 'The application service could not be reached. Check your connection and retry.' },
  error: { title: 'Connection check failed', detail: 'The service returned an unexpected response. Please retry.' },
};

export function App() {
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

  const message = messages[connection];
  return (
    <div className="app">
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="app-header">
        <a className="wordmark" href="/" aria-label="Evidoc home">
          <span className="brand-icon" aria-hidden="true">e</span>Evidoc
        </a>
        <span className="environment-label">Development preview</span>
      </header>
      <main id="main" className="main-content" tabIndex={-1}>
        <p className="eyebrow">Evidence-first document intelligence</p>
        <h1>A foundation for knowledge<br className="desktop-break" /> you can verify.</h1>
        <p className="intro">Evidoc is being built to connect business questions with clear, traceable document evidence.</p>
        <section className="connection-panel" aria-labelledby="connection-heading">
          <div className="panel-heading"><h2 id="connection-heading">Service connection</h2><span className={`indicator ${connection}`} aria-hidden="true" /></div>
          <div role="status" aria-live="polite" aria-atomic="true">
            <h3>{message.title}</h3>
            <p>{message.detail}</p>
          </div>
          <button type="button" disabled={connection === 'loading'} onClick={() => setAttempt((value) => value + 1)}>
            {connection === 'loading' ? 'Checking…' : 'Check again'}
          </button>
        </section>
        <p className="preview-note">Engineering foundation preview. Document and assistant workflows will arrive in later milestones.</p>
      </main>
      <footer>Built around evidence, clarity and trust.</footer>
    </div>
  );
}
