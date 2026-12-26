import { useMemo, useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';
import { MAX_PASSAGES, original, page, pendingDocument, rememberDocument, uploadContentType, type Original, type PendingDocument } from './api/documents';
import { ExtractionPanel } from './Extraction';
import { IndexPanel } from './Indexing';
import { WorkspaceSearch } from './Search';

import { Button } from './ui';
import type { Navigation } from './shell/Shell';
import { Overview } from './library/Overview';
import { DocumentLibrary } from './library/DocumentLibrary';
import type { Checks, Preparation } from './library/DocumentRow';
import { Reindex } from './library/Reindex';
import { UploadDialog } from './library/UploadDialog';
import s from './library/Library.module.css';

function preparation(data: Record<string, unknown>, path: string): Preparation {
  if (path !== `/api/v1/workspaces/${data.workspace_id}/documents/${data.document_id}/versions/${data.version_id}/index`) return 'Unknown';
  switch (data.status) {
    case 'succeeded': return Number.isInteger(data.chunk_count) && Number(data.chunk_count) > 0 && Number(data.chunk_count) <= MAX_PASSAGES ? 'Searchable' : 'Unknown';
    case 'not_requested': return data.outdated === true ? 'Needs re-indexing' : 'Not indexed';
    case 'running': return 'Indexing';
    case 'failed': return 'Index failed';
    default: return 'Unknown';
  }
}

export function Documents({ session, workspace, navigation }: { navigation?: Navigation; session: SessionClient; workspace: Workspace }) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [items,setItems] = useState<Original[]>([]), [next,setNext] = useState<string | null>(null);
  const [phase,setPhase] = useState<'loading'|'ready'|'uncertain'>('loading');
  const [busy,setBusy] = useState(false), [notice,setNotice] = useState('');
  const [file,setFile] = useState<File | null>(null), [confirm,setConfirm] = useState<Original | null>(null);
  const [indexRevision,setIndexRevision] = useState(0);
  const [searchRevision,setSearchRevision] = useState(0);
  const [inspection,setInspection] = useState<Original | null>(null);
  const [pending,setPending] = useState<PendingDocument | null>(() => pendingDocument(account,workspace.id));
  const [ack,setAck] = useState(false);
  const generation = useRef(0), working = useRef(false), input = useRef<HTMLInputElement>(null), alert = useRef<HTMLParagraphElement>(null);
  const base = `/api/v1/workspaces/${workspace.id}/documents`;
  const writer = workspace.role === 'owner' || workspace.role === 'admin';
  const view = navigation?.active ?? 'Documents';
  const searching = view === 'Search' || view === 'Evidence Discovery';
  const [uploadOpen, showUpload] = useState(false);
  const [checks, setChecks] = useState<Checks>({});
  const checked = useRef(new Set<string>()); // versions verified since the last refresh
  const loaded = useRef({items, phase}); loaded.current = {items, phase};
  const panel = useRef<HTMLElement>(null);
  const confirmation = useRef<HTMLDivElement>(null);
  useEffect(() => { if (confirm) confirmation.current?.focus(); }, [confirm]);
  useEffect(() => { if (inspection) panel.current?.focus(); }, [inspection]);
  useEffect(() => {
    setConfirm(null);
    if (view !== 'Documents') setInspection(null);
  }, [view]);
  useEffect(() => { if (!writer) { showUpload(false); setFile(null); setConfirm(null); } }, [writer]);

  // Share in-flight preparation reads with the existing panel and observe its explicit
  // checks and publications without changing the session or the indexing API.
  const preparationSession = useMemo(() => {
    const reads = new Map<string, Promise<Response>>();
    async function request(path: string, options?: RequestInit) {
      const index = path.endsWith('/index');
      if (!index && !path.endsWith('/extraction')) return session.workspaceRequest(path, options);
      const version = path.split('/').at(-2)!;
      const ticket = generation.current;
      const read = !options?.method || options.method === 'GET';
      const existing = read && reads.get(path);
      if (existing) return (await existing).clone();
      const task = session.workspaceRequest(path, options);
      if (read) reads.set(path, task);
      let state: Preparation = 'Unknown';
      try {
        const response = await task;
        if (index && read && response.status === 409) state = 'Needs extraction';
        if (index && response.ok) state = preparation(await response.clone().json(), path);
        return response;
      } finally {
        if (read) reads.delete(path);
        if (index && ticket === generation.current) {
          checked.current.add(version);
          setChecks(previous => ({...previous, [version]:state}));
        }
      }
    }
    return new Proxy(session, {get(target, property) {
      return property === 'workspaceRequest' ? request : Reflect.get(target, property);
    }});
  }, [session, workspace.id, account]);

  useEffect(() => {
    let stopped = false;
    const ticket = generation.current;
    async function checkLoaded() {
      for (const item of items) {
        if (stopped || ticket !== generation.current) return;
        if (item.status !== 'stored' || checked.current.has(item.version_id)) continue;
        const url = base + '/' + item.id + '/versions/' + item.version_id;
        let state: Preparation = 'Unknown';
        try {
          const response = await preparationSession.workspaceRequest(url + '/extraction');
          if (!response.ok) throw new HttpFailure(response.status);
          const data = await response.json();
          if (stopped || ticket !== generation.current) return;
          if (data.workspace_id === workspace.id && data.document_id === item.id && data.version_id === item.version_id) {
            if (data.status === 'succeeded') {
              const result = await preparationSession.workspaceRequest(url + '/index');
              if (!result.ok) throw new HttpFailure(result.status);
              continue;
            }
            if (data.status === 'not_requested') state = 'Needs extraction';
            if (data.status === 'running') state = 'Extracting';
            if (data.status === 'failed') state = 'Extraction failed';
          }
        } catch (error) {
          if (stopped || ticket !== generation.current) return;
          if (error instanceof HttpFailure && [403,404].includes(error.status)) {
            concealSources();
            return;
          }
        }
        checked.current.add(item.version_id);
        setChecks(previous => ({...previous, [item.version_id]:state}));
      }
    }
    void checkLoaded();
    return () => { stopped = true; };
  }, [items, preparationSession]);

  const valid = (g: number) => generation.current === g && session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy && session.getSnapshot().identity?.id === account;
  const remember = (value: PendingDocument | null) => { setPending(value); rememberDocument(account,workspace.id,value); };
  function concealSources() {
    setInspection(null); setItems([]); setConfirm(null); setPhase('uncertain');
    setNotice('Workspace or source access is no longer available. Refresh documents.');
  }
  async function refresh(more = false) {
    if (working.current) return;
    const g = ++generation.current; working.current = true; setBusy(true); setConfirm(null); setInspection(null);
    if (!more) { checked.current.clear(); setChecks({}); setItems([]); setPhase('loading'); }
    try {
      const response = await session.workspaceRequest(base + (more && next ? '?after='+next : ''));
      if (!response.ok) throw new HttpFailure(response.status);
      const result = page(await response.json(),workspace.id);
      if (more && result.next === next) throw new Error('Repeated cursor');
      if (!valid(g)) return;
      setItems(previous => more ? [...new Map([...previous,...result.items].map(row => [row.id,row])).values()] : result.items);
      setNext(result.next); setPhase('ready');
      const params=new URLSearchParams(location.hash.slice(1));
      if(params.get('account')===account&&params.get('workspace')===workspace.id){
        const recovered=result.items.find(item=>item.id===params.get('extraction_document')&&item.version_id===params.get('extraction_version'));

        const pendingEmbedding = result.items.find(item => item.id === params.get('embedding_document') &&
          item.version_id === params.get('embedding_version'));

        const indexed=result.items.find(item=>item.id===params.get('index_document')&&item.version_id===params.get('index_version'));
        const resume = indexed ?? pendingEmbedding ?? recovered;
        if (resume) {
          navigation?.navigate('Documents');
          setInspection(resume);
        }
      }
    } catch {
      if (valid(g)) { setItems([]); setNext(null); setPhase('uncertain'); setNotice('Document access could not be verified. Refresh before continuing.'); }
    } finally { if (generation.current === g) { working.current = false; setBusy(false); } }
  }
  // Verify access again when the window regains focus, without blanking the page: that would
  // discard a question, its results or an open source. Lost access still conceals everything.
  async function recheck() {
    if (working.current) return;
    const shown = loaded.current;
    if (shown.phase !== 'ready') { void refresh(); return; }
    // The ticket stays the same, so an extraction or indexing request in progress still reports.
    const g = generation.current;
    try {
      const rows = new Map<string, Original>();
      let cursor: string | null = null;
      do {
        const response = await session.workspaceRequest(base + (cursor ? '?after=' + cursor : ''));
        if (!response.ok) throw new HttpFailure(response.status);
        const result = page(await response.json(), workspace.id);
        if (cursor && result.next === cursor) throw new Error('Repeated cursor');
        for (const row of result.items) rows.set(row.id, row);
        cursor = result.next;
      } while (cursor && rows.size < shown.items.length);
      if (!valid(g) || working.current) return;
      const kept = (row: Original) => rows.get(row.id)?.status === row.status && rows.get(row.id)?.version_id === row.version_id;
      // A result may quote a document that has been deleted since.
      if (!shown.items.every(kept)) setSearchRevision(value => value + 1);
      setInspection(row => row && kept(row) ? row : null);
      setConfirm(row => row && kept(row) ? row : null);
      checked.current.clear();
      setItems([...rows.values()]); setNext(cursor);
    } catch {
      if (valid(g) && !working.current) {
        setItems([]); setNext(null); setConfirm(null); setInspection(null); setPhase('uncertain');
        setNotice('Document access could not be verified. Refresh before continuing.');
      }
    }
  }
  useEffect(() => {
    // Ignore the discarded first mount in React development Strict Mode.
    let mounted = true;
    queueMicrotask(() => { if (mounted) void refresh(); });
    const focus = () => { if (document.visibilityState === 'visible') void recheck(); };
    window.addEventListener('focus',focus);
    return () => { mounted = false; ++generation.current; working.current = false; window.removeEventListener('focus',focus); };
  }, [session,workspace.id]);
  useEffect(() => { if (notice) alert.current?.focus(); },[notice]);
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (working.current || !writer || !file || pending?.target) return;
    const contentType = uploadContentType(file);
    if (!contentType || file.size < 1 || file.size > 2097152) {
      setNotice('Choose a non-empty TXT, Markdown, PDF or DOCX file up to 2 MiB.'); return;
    }
    const intent = pending ?? { key: crypto.randomUUID(), target: null };
    remember(intent); working.current = true; setBusy(true); setNotice('Uploading and checking the original…');
    const g = generation.current;
    try {
      const response = await session.workspaceRequest(base, { method:'POST', body:file,
        headers:{ 'Content-Type': contentType,
          'Upload-Filename':encodeURIComponent(file.name), 'Idempotency-Key':intent.key } });
      if (!response.ok) throw new HttpFailure(response.status);
      original(await response.json(),workspace.id);
      if (!valid(g)) return;
      remember(null); showUpload(false); navigation?.navigate('Documents'); setFile(null); if (input.current) input.current.value = '';
      working.current = false; setBusy(false); setNotice('Original stored. Text extraction is a separate action.'); await refresh();
    } catch (error) {
      if (valid(g)) {
        if (error instanceof HttpFailure && [403,404].includes(error.status)) { concealSources(); return; }
        setNotice(error instanceof HttpFailure && [413,415,422].includes(error.status)
          ? 'File rejected. Use a supported TXT, Markdown, PDF or DOCX file up to 2 MiB. Review this request before choosing another file.'
          : 'Upload could not be confirmed. Check the list or explicitly retry the original file with the same request.');
      }
    } finally { if (generation.current === g) { working.current = false; setBusy(false); } }
  }
  async function remove(target: string) {
    if (working.current || !writer || (pending && pending.target !== target)) return;
    const intent = pending ?? { key:crypto.randomUUID(),target };
    remember(intent); working.current = true; setBusy(true); setConfirm(null); setInspection(null); setPhase('loading'); setItems([]); setSearchRevision(value=>value+1);
    const g = generation.current;
    try {
      const response = await session.workspaceRequest(`${base}/${target}`,{ method:'DELETE',headers:{'Idempotency-Key':intent.key} });
      if (response.status !== 202) throw new HttpFailure(response.status);
      if (!valid(g)) return;
      remember(null); working.current = false; setBusy(false); setNotice('Document access removed. Physical cleanup is pending.'); await refresh();
    } catch {
      if (valid(g)) { setPhase('uncertain'); setNotice('Deletion could not be confirmed. Check the list or retry this same deletion.'); }
    } finally { if (generation.current === g) { working.current = false; setBusy(false); } }
  }
  async function download(item: Original) {
    if (working.current) return;
    working.current = true; setBusy(true); const g = generation.current;
    try {
      const response = await session.workspaceRequest(`${base}/${item.id}/versions/${item.version_id}/source`);
      if (!response.ok) throw new HttpFailure(response.status);
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength !== item.byte_size || bytes.byteLength > 2097152) throw new Error('Invalid original');
      const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(byte=>byte.toString(16).padStart(2,'0')).join('');
      if (!valid(g)) return;
      if (hash !== item.sha256) throw new Error('Changed original');
      const url = URL.createObjectURL(new Blob([bytes],{type:'text/plain;charset=utf-8'}));
      const link = document.createElement('a'); link.href = url; link.download = item.original_filename;
      link.click(); setTimeout(()=>URL.revokeObjectURL(url),0);
      setNotice('Original download requested.');
    } catch {
      if (valid(g)) { setItems([]); setConfirm(null); setInspection(null); setPhase('uncertain'); setNotice('Original unavailable. Refresh document access before continuing.'); }
    } finally { if (generation.current === g) { working.current = false; setBusy(false); } }
  }
  if (auth.phase !== 'authenticated' || auth.busy || !account) return null;
  const uploadButton = writer && !pending?.target && <Button disabled={busy || phase !== 'ready'}
    onClick={() => { setNotice(''); showUpload(true); }}>Upload document</Button>;
  function restoreRow(id: string) {
    (document.getElementById(id) ?? document.getElementById('documents-heading'))?.focus();
  }
  const actions = {
    busy, download, pending: !!pending, remove: writer ? setConfirm : undefined,
    inspect(item: Original) {
      setInspection(item);
      panel.current?.focus();
    },
  };
  return <section className={s.library} hidden={view === 'Workspaces'} aria-busy={busy}>
    <Reindex key={account + workspace.id} {...{session:preparationSession, workspace, writer}} onDenied={concealSources}
      items={items.filter(item => item.status === 'stored' && checks[item.version_id] === 'Needs re-indexing')} />
    {view === 'Overview' && <Overview {...{workspace, items, checks}} ready={phase === 'ready'} upload={uploadButton}
      search={destination => navigation?.navigate(destination)} viewAll={() => { navigation?.navigate('Documents'); requestAnimationFrame(() => document.getElementById('documents-heading')?.focus()); }} />}
    {view === 'Documents' && <div className={s.bar}>
      <h1 id="documents-heading" tabIndex={-1}>Documents</h1>
      <div className={s.tools}><Button variant="secondary" disabled={busy} onClick={() => { setNotice(''); void refresh(); }}>Refresh documents</Button>{uploadButton}</div>
    </div>}
    {notice && !uploadOpen && (!searching || phase !== 'ready') && <p role="status" ref={alert} tabIndex={-1} className="notice">{notice}</p>}
    {phase === 'uncertain' && view !== 'Documents' && <Button onClick={() => { setNotice(''); void refresh(); }}>Refresh documents</Button>}
    {pending && <div className="workspace-recovery"><h2>Review the previous document request</h2><p>{pending.target ? 'Retry the same deletion to confirm its outcome.' : 'Re-select the original file after a refresh. Retry uses the same request; it does not start a new upload.'}</p>
      {pending.target && writer && <button type="button" disabled={busy} onClick={()=>void remove(pending.target!)}>Retry same deletion</button>}
      <details><summary>Finish reviewing this request</summary><p>Check the list first. Stored originals may already exist. Starting another request can create another document.</p><label className="check-label"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)} />I have reviewed the outcome</label><button type="button" disabled={busy || !ack} onClick={()=>{remember(null);setAck(false);setFile(null);if(input.current)input.current.value='';}}>Clear reviewed request</button></details></div>}
    {phase === 'loading' && <p role="status">Loading documents…</p>}
    {view === 'Documents' && phase === 'ready' && <DocumentLibrary {...{items, checks, actions}} more={next ? () => void refresh(true) : undefined} />}
    {confirm && <div ref={confirmation} tabIndex={-1} role="group" aria-label="Confirm document deletion" className="workspace-recovery"><p>Remove access to {confirm.original_filename}? Original bytes will be queued for physical cleanup.</p><button type="button" disabled={busy} onClick={()=>void remove(confirm.id)}>Confirm deletion</button><button type="button" onClick={() => { setConfirm(null); restoreRow('actions-' + confirm.id); }}>Cancel deletion</button></div>}
    {inspection && phase === 'ready' && <section ref={panel} className={s.panel} aria-label="Document preparation" tabIndex={-1}>
      <div className={s.bar}><h2>Prepare and inspect · {inspection.original_filename}</h2>
        <Button variant="ghost" onClick={() => { setInspection(null); restoreRow('inspect-' + inspection.id); }}>Close panel</Button></div>
      <ExtractionPanel key={'extraction:'+inspection.id+inspection.version_id} session={preparationSession} workspace={workspace} document={inspection} onExtracted={()=>setIndexRevision(value=>value+1)} onUnavailable={concealSources}>
        <IndexPanel key={'index:'+inspection.id+inspection.version_id} session={preparationSession} workspace={workspace} document={inspection} revision={indexRevision} showEmbeddings onDenied={concealSources} />
      </ExtractionPanel>
      <details><summary>File details</summary><p>{inspection.content_type} · {inspection.byte_size.toLocaleString()} bytes · Version {inspection.ordinal}</p>
        <p>SHA-256 {inspection.sha256}</p></details>

    </section>}
    {phase === 'ready' && searching &&
      <WorkspaceSearch session={session} workspace={workspace} destination={view}
        loaded={{total: items.length, indexed: items.filter(item => item.status === 'stored' && checks[item.version_id] === 'Searchable').length}}
        onDenied={concealSources} revision={searchRevision} />}
    {writer && uploadOpen && <UploadDialog {...{input,busy,file,notice}} choose={setFile} retry={!!pending} submit={upload}
      close={() => { showUpload(false); setFile(null); }} />}
    {!writer && view === 'Documents' && <p>Members can read originals. An owner or admin can upload or delete.</p>}
  </section>;
}
