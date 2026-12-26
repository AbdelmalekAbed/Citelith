import { useEffect, useRef, useState } from 'react';
import type { Original } from '../api/documents';
import { HttpFailure, type SessionClient } from '../api/session';
import type { Workspace } from '../api/workspaces';
import { Button } from '../ui';
import s from './Library.module.css';

const count = (n: number) => n === 1 ? '1 document' : n + ' documents';
const WAIT = 3000, ATTEMPTS = 100, SETTLE = 20;
// Every request needs a CSRF token, and the server gives 30 per minute. After a quick start,
// one request every three seconds leaves room for searches made in the meantime.
const QUICK = 10;

// Index again every loaded document that an earlier version prepared, then ask for its
// embeddings. Each request is safe to repeat, so an interrupted run can simply start again.
export function Reindex({ session, workspace, items, writer, onDenied }: {
  session: SessionClient; workspace: Workspace; items: Original[]; writer: boolean; onDenied: () => void;
}) {
  const [progress, setProgress] = useState(''), [result, setResult] = useState('');
  const mounted = useRef(false), latest = useRef(0);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  // The server prepares semantic search after the requests. Say when that is finished.
  async function follow(waiting: Original[], report: (preparing: number, broken: number) => void) {
    const run = latest.current;
    const total = waiting.length * ATTEMPTS;
    let broken = 0;
    for (let n = 0; waiting.length && n < total; n++) {
      await new Promise(resolve => setTimeout(resolve, WAIT));
      if (!mounted.current || latest.current !== run) return;
      try {
        const response = await session.workspaceRequest(address(waiting[0]) + '/embeddings');
        if (response.status === 403 || response.status === 404) { setResult(''); onDenied(); return; }
        const status: unknown = response.ok ? (await response.json()).status : 'running';
        if (status === 'queued' || status === 'running') continue;
        if (status !== 'succeeded') broken++;
        waiting = waiting.slice(1);
      } catch { continue; }
      if (mounted.current && latest.current === run) report(waiting.length, broken);
    }
  }
  const address = (item: Original) => `/api/v1/workspaces/${workspace.id}/documents/${item.id}/versions/${item.version_id}`;

  async function run() {
    latest.current++;
    const targets = [...items], ready: Original[] = [], queued: Original[] = [];
    let waiting = true, sent = 0;
    async function post(item: Original, step: string): Promise<number> {
      const headers = { 'Idempotency-Key': crypto.randomUUID() };
      for (let n = 0; n < ATTEMPTS; n++) {
        if (sent++ >= QUICK) await new Promise(resolve => setTimeout(resolve, WAIT));
        if (!mounted.current) return 0;
        try {
          return (await session.workspaceRequest(address(item) + step, { method: 'POST', headers })).status;
        } catch (error) {
          // No token was available, so nothing was sent.
          if (!(error instanceof HttpFailure) || error.status !== 429) return 0;
          sent = QUICK;
        }
      }
      return 0;
    }
    async function working(item: Original): Promise<boolean> {
      try {
        const response = await session.workspaceRequest(address(item) + '/embeddings');
        return response.ok && (await response.json()).worker === 'ready';
      } catch { return false; }
    }
    // The browser stops waiting after a few seconds, but the server finishes a large document.
    // It also refuses a request while it works on another one. The index status tells these
    // cases from a real failure.
    async function reindex(item: Original): Promise<number> {
      let status = await post(item, '/index');
      for (let n = 0; (status === 0 || status === 429) && n < SETTLE && mounted.current; n++) {
        await new Promise(resolve => setTimeout(resolve, WAIT));
        let state: unknown;
        try {
          const response = await session.workspaceRequest(address(item) + '/index');
          if (response.status === 403 || response.status === 404) return response.status;
          state = response.ok ? (await response.json()).status : 'running';
        } catch { continue; }
        if (state === 'succeeded') return 200;
        if (state === 'running') continue;
        if (status === 0 || state === 'failed') break;
        status = await post(item, '/index');
      }
      return status;
    }
    setResult('');
    for (const [index, item] of targets.entries()) {
      setProgress(`Re-indexing ${index + 1} of ${count(targets.length)}…`);
      const status = await reindex(item);
      if (!mounted.current) return;
      if (status === 403 || status === 404) { setProgress(''); onDenied(); return; }
      if (status === 200 || status === 201) ready.push(item);
    }
    for (const item of ready) {
      setProgress(`Preparing semantic search ${queued.length + 1} of ${count(ready.length)}…`);
      let status = await post(item, '/embeddings');
      // The queue holds a few documents per workspace. Wait while the worker makes room.
      for (let n = 0; status === 429 && waiting && n < ATTEMPTS && mounted.current; n++) {
        waiting = await working(item);
        if (!waiting) break;
        sent = QUICK;
        status = await post(item, '/embeddings');
      }
      if (!mounted.current) return;
      if (status === 202) queued.push(item);
    }
    const failed = targets.length - ready.length;
    const report = (preparing: number, broken: number) => {
      const missing = ready.length - queued.length + broken;
      setResult([
        ready.length && `${count(ready.length)} re-indexed and available to ${preparing || missing ? 'keyword search' : 'keyword and semantic search'}.`,
        preparing && `Semantic search is being prepared for ${count(preparing)}.`,
        missing && `Semantic search still needs embeddings for ${count(missing)}. Check that the embedding worker is running, then use Inspect text.`,
        failed && `${count(failed)} could not be re-indexed. Use Inspect text to check and retry.`,
      ].filter(Boolean).join(' '));
    };
    setProgress('');
    report(queued.length, 0);
    void follow(queued, report);
  }

  if (!items.length && !progress && !result) return null;
  return <section className={s.panel} aria-label="Documents that need re-indexing">
    {progress ? <p role="status">{progress} You can keep using Citelith.</p> : <>
      {result && <div className={s.bar}>
        <p role="status">{result}</p>
        <Button variant="ghost" aria-label="Close re-indexing message"
          onClick={() => { latest.current++; setResult(''); }}>Close</Button>
      </div>}
      {items.length > 0 && <div className={s.bar}>
        <p><strong>{count(items.length)} {items.length === 1 ? 'needs' : 'need'} re-indexing.</strong> An
          earlier version of Citelith prepared {items.length === 1 ? 'it' : 'them'}, and search leaves {items.length === 1 ? 'it' : 'them'} out
          until {items.length === 1 ? 'it is' : 'they are'} indexed again.
          {!writer && ' Ask a workspace owner or admin to do this.'}</p>
        {writer && <Button onClick={() => void run()}>Re-index {count(items.length)}</Button>}
      </div>}
    </>}
  </section>;
}
