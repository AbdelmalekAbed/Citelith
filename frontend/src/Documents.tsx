import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';
import { original, page, pendingDocument, rememberDocument, uploadContentType, type Original, type PendingDocument } from './api/documents';
import { ExtractionPanel } from './Extraction';
import { IndexPanel } from './Indexing';
import { WorkspaceSearch, type Citation } from './Search';

export function Documents({ session, workspace }: { session: SessionClient; workspace: Workspace }) {
  const auth = useSyncExternalStore(session.subscribe, session.getSnapshot);
  const account = auth.identity?.id ?? '';
  const [items,setItems] = useState<Original[]>([]), [next,setNext] = useState<string | null>(null);
  const [phase,setPhase] = useState<'loading'|'ready'|'uncertain'>('loading');
  const [busy,setBusy] = useState(false), [notice,setNotice] = useState('');
  const [file,setFile] = useState<File | null>(null), [confirm,setConfirm] = useState<Original | null>(null);
  const [indexRevision,setIndexRevision] = useState(0), [sourceOffset,setSourceOffset] = useState(0);
  const [citation, setCitation] = useState<Citation>();
  const opening = useRef(0);
  const [searchRevision,setSearchRevision] = useState(0);
  const [inspection,setInspection] = useState<Original | null>(null);
  const [pending,setPending] = useState<PendingDocument | null>(() => pendingDocument(account,workspace.id));
  const [ack,setAck] = useState(false);
  const generation = useRef(0), working = useRef(false), input = useRef<HTMLInputElement>(null), alert = useRef<HTMLParagraphElement>(null);
  const base = `/api/v1/workspaces/${workspace.id}/documents`;
  const writer = workspace.role === 'owner' || workspace.role === 'admin';
  const valid = (g: number) => generation.current === g && session.getSnapshot().phase === 'authenticated' && !session.getSnapshot().busy && session.getSnapshot().identity?.id === account;
  const remember = (value: PendingDocument | null) => { setPending(value); rememberDocument(account,workspace.id,value); };
  function concealSources() {
    ++opening.current;
    setInspection(null); setItems([]); setConfirm(null); setPhase('uncertain');
    setNotice('Workspace or source access is no longer available. Refresh documents.');
  }
  async function inspectHit(document: string, version: string, offset: number, reference?: Citation) {
    if (working.current) return;
    const request = ++opening.current;
    const ticket = generation.current;
    setInspection(null);
    try {
      const response = await session.workspaceRequest(`${base}/${document}`);
      if (!response.ok) throw new HttpFailure(response.status);
      const result = original(await response.json(), workspace.id);
      if (result.status !== 'stored' || result.id !== document || result.version_id !== version) throw new Error('Source changed');
      if (valid(ticket) && request === opening.current) { setCitation(reference); setSourceOffset(offset); setInspection(result); }
    } catch {
      if (valid(ticket) && request === opening.current) concealSources();
    }
  }
  async function refresh(more = false) {
    if (working.current) return;
    setCitation(undefined); setSourceOffset(0);
    const g = ++generation.current; working.current = true; setBusy(true); setConfirm(null); setInspection(null);
    if (!more) { setItems([]); setPhase('loading'); }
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
        if(recovered)setInspection(recovered);
        const pendingEmbedding = result.items.find(item => item.id === params.get('embedding_document') &&
          item.version_id === params.get('embedding_version'));
        if (pendingEmbedding) setInspection(pendingEmbedding);
        const indexed=result.items.find(item=>item.id===params.get('index_document')&&item.version_id===params.get('index_version'));
        if(indexed)setInspection(indexed);
      }
    } catch {
      if (valid(g)) { setItems([]); setNext(null); setPhase('uncertain'); setNotice('Document access could not be verified. Refresh before continuing.'); }
    } finally { if (generation.current === g) { working.current = false; setBusy(false); } }
  }
  useEffect(() => {
    void refresh();
    const focus = () => { if (document.visibilityState === 'visible') void refresh(); };
    window.addEventListener('focus',focus);
    return () => { ++generation.current; working.current = false; window.removeEventListener('focus',focus); };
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
      remember(null); setFile(null); if (input.current) input.current.value = '';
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
    ++opening.current;
    remember(intent); working.current = true; setBusy(true); setConfirm(null); setInspection(null); setItems([]); setSearchRevision(value=>value+1);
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
  return <section className="documents" aria-labelledby="documents-heading" aria-busy={busy}>
    <div className="workspace-title"><h2 id="documents-heading">Documents</h2><button type="button" className="secondary-button" disabled={busy} onClick={()=>void refresh()}>Refresh documents</button></div>
    <p>Private originals for this workspace. TXT, Markdown, PDF and DOCX, up to 2 MiB. Extract text explicitly to inspect source lines.</p>
    {notice && <p role="status" aria-live="polite" ref={alert} tabIndex={-1} className="notice">{notice}</p>}
    {pending && <div className="workspace-recovery"><h3>Review the previous document request</h3><p>{pending.target ? 'Retry the same deletion to confirm its outcome.' : 'Re-select the original file after a refresh. Retry uses the same request; it does not start a new upload.'}</p>
      {pending.target && writer && <button type="button" disabled={busy} onClick={()=>void remove(pending.target!)}>Retry same deletion</button>}
      <details><summary>Finish reviewing this request</summary><p>Check the list first. Stored originals may already exist. Starting another request can create another document.</p><label className="check-label"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)} />I have reviewed the outcome</label><button type="button" disabled={busy || !ack} onClick={()=>{remember(null);setAck(false);setFile(null);if(input.current)input.current.value='';}}>Clear reviewed request</button></details></div>}
    {phase === 'loading' && <p>Loading documents…</p>}
    {phase === 'ready' && <>{items.length === 0 && <p>No accessible documents yet.</p>}<ul className="document-list">{items.map(item=><li key={item.id}><div><strong>{item.original_filename}</strong><p>{item.content_type} · {item.byte_size.toLocaleString()} bytes · {item.status === 'stored' ? 'Original stored' : 'Original unavailable'}</p></div><div className="document-actions"><button type="button" className="secondary-button" disabled={busy || item.status !== 'stored'} onClick={()=>{++opening.current;setCitation(undefined);setSourceOffset(0);setInspection(item);}} aria-label={`Inspect text ${item.original_filename}`}>Inspect text</button><button type="button" className="secondary-button" disabled={busy || item.status !== 'stored'} onClick={()=>void download(item)} aria-label={`Download ${item.original_filename}`}>Download original</button>{writer && <button type="button" className="text-button" disabled={busy || pending !== null} onClick={()=>setConfirm(item)} aria-label={`Delete ${item.original_filename}`}>Delete</button>}</div></li>)}</ul>{next && <button type="button" disabled={busy} onClick={()=>void refresh(true)}>Load more documents</button>}</>}
    {inspection && phase==='ready' && <ExtractionPanel key={'extraction:'+inspection.id+inspection.version_id} session={session} workspace={workspace} document={inspection} citation={citation} initialOffset={sourceOffset} onExtracted={()=>setIndexRevision(value=>value+1)} onUnavailable={concealSources} />}
    {inspection && phase==='ready' && <IndexPanel key={'index:'+inspection.id+inspection.version_id} session={session} workspace={workspace} document={inspection} revision={indexRevision} showEmbeddings onDenied={concealSources} />}
    {phase==='ready' && <WorkspaceSearch session={session} workspace={workspace} onDenied={concealSources} onInspect={inspectHit} revision={searchRevision} />}
    {confirm && <div role="group" aria-label="Confirm document deletion" className="workspace-recovery"><p>Remove access to {confirm.original_filename}? Original bytes will be queued for physical cleanup.</p><button type="button" disabled={busy} onClick={()=>void remove(confirm.id)}>Confirm deletion</button><button type="button" onClick={()=>setConfirm(null)}>Cancel deletion</button></div>}
    {writer && !pending?.target && <form aria-label="Upload original" onSubmit={event=>void upload(event)}><fieldset disabled={busy}><label htmlFor="document-file">Text document</label><input ref={input} id="document-file" type="file" accept=".txt,.md,.pdf,.docx,text/plain,text/markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" required onChange={event=>setFile(event.target.files?.[0] ?? null)} /><button type="submit" className="primary-button" disabled={!file}>{busy ? 'Checking upload…' : pending ? 'Retry original upload' : 'Upload original'}</button></fieldset></form>}
    {!writer && <p>Members can read originals. An owner or admin can upload or delete.</p>}
  </section>;
}
