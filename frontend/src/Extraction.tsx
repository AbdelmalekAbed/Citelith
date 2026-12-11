import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { HttpFailure, SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';
import { type Original, validID } from './api/documents';

type Run = {id:string|null;status:'not_requested'|'running'|'succeeded'|'failed';error_code:string|null;char_count:number|null;line_count:number|null};
type Line = {number:number;text:string;canonical_line_start:number;canonical_line_end:number;original_line_byte_start:number;original_line_byte_end:number;preview_start:number;preview_end:number};
type Preview = {lines:Line[];next_offset:number|null;run_id:string};
const blank: Run = {id:null,status:'not_requested',error_code:null,char_count:null,line_count:null};
export function extractionIntent(account: string,workspace: string,doc: Original): string|null {
  const params = new URLSearchParams(location.hash.slice(1));
  const key=params.get('extraction_request');
  return params.get('account')===account && params.get('workspace')===workspace && params.get('extraction_document')===doc.id && params.get('extraction_version')===doc.version_id && validID(key) ? key : null;
}
function remember(account:string,wid:string,doc:Original,key:string|null) {
  const params = new URLSearchParams(location.hash.slice(1));params.set('account',account);params.set('workspace',wid);
  for(const name of ['extraction_request','extraction_document','extraction_version'])params.delete(name);
  if(key){params.set('extraction_request',key);params.set('extraction_document',doc.id);params.set('extraction_version',doc.version_id);}
  history.replaceState(null,'',location.pathname+location.search+'#'+params.toString());
}
function run(value:unknown,doc:Original):Run {
  if(!value || typeof value!=='object')throw new Error('Invalid extraction');const row=value as Record<string,unknown>;
  if(row.workspace_id!==doc.workspace_id || row.document_id!==doc.id || row.version_id!==doc.version_id || typeof row.status!=='string' || !['not_requested','running','succeeded','failed'].includes(row.status) || (row.id!==null&&!validID(row.id))) throw new Error('Invalid extraction');
  return {id:row.id as string|null,status:row.status as Run['status'],error_code:typeof row.error_code==='string'?row.error_code:null,char_count:typeof row.char_count==='number'?row.char_count:null,line_count:typeof row.line_count==='number'?row.line_count:null};
}
function preview(value:unknown,doc:Original):Preview {
  if(!value || typeof value!=='object')throw new Error('Invalid preview');const row=value as Record<string,unknown>;
  if(row.workspace_id!==doc.workspace_id || row.document_id!==doc.id || row.version_id!==doc.version_id || !validID(row.run_id) || !Array.isArray(row.lines) || row.lines.length>20 || (row.next_offset!==null&&(!Number.isInteger(row.next_offset)||(row.next_offset as number)<1)))throw new Error('Invalid preview');
  let chars=0;const lines=row.lines.map((item:unknown)=>{
    if(!item || typeof item!=='object')throw new Error('Invalid line');const line=item as Record<string,unknown>;
    if(typeof line.text!=='string' || !Number.isInteger(line.number)||(line.number as number)<1 || ['canonical_line_start','canonical_line_end','original_line_byte_start','original_line_byte_end','preview_start','preview_end'].some(key=>!Number.isInteger(line[key])||(line[key] as number)<0))throw new Error('Invalid line');
    chars += [...line.text].length;if(chars>4096)throw new Error('Unbounded preview');return line as unknown as Line;
  });return {lines,next_offset:row.next_offset as number|null,run_id:row.run_id};
}

export function ExtractionPanel({session,workspace,document:doc,onUnavailable}:{session:SessionClient;workspace:Workspace;document:Original;onUnavailable:()=>void}) {
  const auth=useSyncExternalStore(session.subscribe,session.getSnapshot),account=auth.identity?.id ?? '';
  const [state,setState]=useState<Run>(blank),[view,setView]=useState<Preview|null>(null),[notice,setNotice]=useState('Checking extraction…'),[busy,setBusy]=useState(false);
  const [pending,setPending]=useState<string|null>(()=>extractionIntent(account,workspace.id,doc)),[ack,setAck]=useState(false);
  const active=useRef(0),working=useRef(false),boundAccount=useRef(account);
  const url=`/api/v1/workspaces/${workspace.id}/documents/${doc.id}/versions/${doc.version_id}/extraction`;
  const writer=workspace.role==='owner'||workspace.role==='admin';
  const valid=(g:number)=>g===active.current&&session.getSnapshot().phase==='authenticated'&&!session.getSnapshot().busy&&session.getSnapshot().identity?.id===account;
  const fail=(error:unknown,g:number)=>{if(!valid(g))return;setView(null);setNotice('Extraction access could not be verified. Check again.');if(error instanceof HttpFailure&&[401,404].includes(error.status))onUnavailable();};
  async function read(offset=0,g=active.current) {
    const response=await session.workspaceRequest(url+'/preview?offset='+offset+'&limit=4096');if(!response.ok)throw new HttpFailure(response.status);
    const data=preview(await response.json(),doc);if(data.next_offset!==null&&data.next_offset<=offset)throw new Error('Repeated preview cursor');if(valid(g)){setView(data);setNotice('Canonical plain text. Locations use the immutable original.');}
  }
  async function check() {
    if(working.current)return;const g=active.current;working.current=true;setBusy(true);setView(null);
    try{const response=await session.workspaceRequest(url);if(!response.ok)throw new HttpFailure(response.status);const data=run(await response.json(),doc);if(!valid(g))return;setState(data);
      if(data.status==='succeeded')await read(0,g);else setNotice(data.status==='not_requested'?'Text has not been extracted.':data.status==='running'?'Extraction is pending. Check its status before retrying.':data.error_code==='empty_text'?'No non-whitespace text was found. The original remains available.':data.error_code==='resource_limit'?'This source exceeds the supported text limits. Its original remains available.':'Extraction did not finish. Retry the same operation when permitted.');
    }catch(error){fail(error,g);}finally{if(valid(g)){working.current=false;setBusy(false);}}
  }
  useEffect(()=>{boundAccount.current=account;setView(null);setState(blank);setPending(extractionIntent(account,workspace.id,doc));void check();return()=>{++active.current;working.current=false;};},[session,doc.id,doc.version_id,account]);
  async function request() {
    if(working.current||!writer)return;
    const params=new URLSearchParams(location.hash.slice(1));
    if(validID(params.get('extraction_request'))&&!pending){setNotice('Review the other pending extraction before starting another.');return;}
    const key=pending??crypto.randomUUID();setPending(key);remember(account,workspace.id,doc,key);const g=active.current;working.current=true;setBusy(true);setView(null);setNotice('Extracting and checking source locations…');
    try{const response=await session.workspaceRequest(url,{method:'POST',headers:{'Idempotency-Key':key}});if(!response.ok)throw new HttpFailure(response.status);const result=run(await response.json(),doc);if(!valid(g))return;setState(result);setPending(null);remember(account,workspace.id,doc,null);await read(0,g);
    }catch(error){if(valid(g)){setView(null);setNotice('Extraction could not be confirmed. Check its status or explicitly retry the same extraction.');if(error instanceof HttpFailure&&[401,404].includes(error.status))onUnavailable();}}
    finally{if(valid(g)){working.current=false;setBusy(false);}}
  }
  async function more(){if(working.current||view?.next_offset==null)return;const offset=view.next_offset,g=active.current;working.current=true;setBusy(true);setView(null);try{await read(offset,g);}catch(error){fail(error,g);}finally{if(valid(g)){working.current=false;setBusy(false);}}}
  if(auth.phase!=='authenticated'||auth.busy||account!==boundAccount.current)return null;
  return <section className="text-extraction" aria-label="Text extraction" aria-busy={busy}>
    <h3>Text extraction</h3><p role="status" aria-live="polite">{notice}</p><p>State: <strong>{state.status.replace('_',' ')}</strong></p>
    <button type="button" disabled={busy} onClick={()=>void check()}>Check extraction</button>
    {writer&&(state.status!=='succeeded'||pending)&&<button type="button" disabled={busy} onClick={()=>void request()}>{busy?'Checking extraction…':pending?'Retry same extraction':'Extract text'}</button>}
    {pending&&<div className="workspace-recovery"><p>Previous extraction needs confirmation. Retrying retains the original request.</p><details><summary>Finish reviewing extraction</summary><label className="check-label"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/>I have checked the extraction outcome</label><button type="button" disabled={busy||!ack} onClick={()=>{remember(account,workspace.id,doc,null);setPending(null);setAck(false);}}>Clear reviewed extraction</button></details></div>}
    {view&&<div aria-label="Extracted plain text"><ol className="source-lines">{view.lines.map((line,index)=><li key={index} value={line.number} aria-label={`Line ${line.number}`}><pre>{line.text}</pre></li>)}</ol><p>Line numbers refer to normalized text; original bytes remain unchanged.</p>{view.next_offset!==null&&<button type="button" disabled={busy} onClick={()=>void more()}>Continue text</button>}</div>}
  </section>;
}
