import { act,cleanup,fireEvent,render,screen,waitFor } from '@testing-library/react';
import { afterEach,describe,expect,it,vi } from 'vitest';
import { ExtractionPanel } from './Extraction';
import { SessionClient } from './api/session';
import { type Workspace } from './api/workspaces';
import { type Original } from './api/documents';
const account='10000000-0000-4000-8000-000000000001';
const workspace:Workspace={id:'20000000-0000-4000-8000-000000000001',name:'Scope',status:'active',role:'owner',created_at:'2026-12-11T00:00:00Z'};
const doc:Original={id:'30000000-0000-4000-8000-000000000001',workspace_id:workspace.id,version_id:'40000000-0000-4000-8000-000000000001',ordinal:1,original_filename:'notes.md',content_type:'text/markdown',byte_size:20,sha256:'a'.repeat(64),uploaded_by:account,status:'stored',created_at:'2026-12-11T00:00:00Z'};
const rid='50000000-0000-4000-8000-000000000001';
const response=(status:number,data?:unknown)=>new Response(data===undefined?null:JSON.stringify(data),{status});
const metadata=(status='not_requested')=>({id:status==='not_requested'?null:rid,workspace_id:workspace.id,document_id:doc.id,version_id:doc.version_id,status,error_code:null,char_count:12,line_count:1});
const snippet=(text='Private text',next_offset:number|null=null)=>({workspace_id:workspace.id,document_id:doc.id,version_id:doc.version_id,run_id:rid,next_offset,lines:[{number:1,text,canonical_line_start:0,canonical_line_end:12,original_line_byte_start:0,original_line_byte_end:12,preview_start:0,preview_end:12}]});
const me=()=>response(200,{id:account}),csrf=()=>response(200,{csrf_token:'c'.repeat(43)});
const clients:SessionClient[]=[];
async function setup(replies:(Response|Error|Promise<Response>)[],role:Workspace['role']='owner',source:Original=doc){
 const fetch=vi.fn(async(_url:string,_opts?:RequestInit):Promise<Response>=>{const next=replies.shift();if(next instanceof Error)throw next;if(!next)throw new Error('Unexpected request');return next;});vi.stubGlobal('fetch',fetch);
 const session=new SessionClient();clients.push(session);session.start();await waitFor(()=>expect(session.getSnapshot().phase).toBe('authenticated'));
 const unavailable=vi.fn();const rendered=render(<ExtractionPanel session={session} workspace={{...workspace,role}} document={source} onUnavailable={unavailable}/>);return{session,fetch,unavailable,...rendered};
}
afterEach(()=>{cleanup();for(const client of clients.splice(0))client.stop();history.replaceState(null,'','/');});
const posts=(fetch:ReturnType<typeof vi.fn>)=>fetch.mock.calls.filter(call=>(call[1] as RequestInit)?.method==='POST');

describe('explicit extraction UI (mock HTTP)',()=>{
 it('requires intentional extraction and uses shared CSRF/key without file content',async()=>{
  const{fetch}=await setup([me(),response(200,metadata()),csrf(),response(201,metadata('succeeded')),response(200,snippet())]);
  await screen.findByText('Text has not been extracted.');expect(posts(fetch)).toHaveLength(0);
  fireEvent.click(screen.getByRole('button',{name:'Extract text'}));await screen.findByText('Private text');
  const options=posts(fetch)[0][1] as RequestInit;expect((options.headers as Record<string,string>)['X-CSRF-Token']).toBe('c'.repeat(43));expect((options.headers as Record<string,string>)['Idempotency-Key']).toMatch(/^[a-f0-9-]{36}$/);expect(options.body).toBeUndefined();
  expect(localStorage.length+sessionStorage.length).toBe(0);expect(location.hash).not.toContain('Private');expect(location.hash).not.toContain('extraction_request');
 });
 it('renders Markdown/HTML source as inert text nodes with line numbers',async()=>{
  await setup([me(),response(200,metadata('succeeded')),response(200,snippet('<script>window.canary=1</script>'))]);
  expect(await screen.findByText('<script>window.canary=1</script>')).toBeInTheDocument();expect(document.querySelector('.text-extraction script')).toBeNull();expect(screen.getByLabelText('Line 1')).toBeInTheDocument();
 });
 it('shows members the preview without an extraction mutation control',async()=>{
  await setup([me(),response(200,metadata('succeeded')),response(200,snippet())],'member');await screen.findByText('Private text');expect(screen.queryByRole('button',{name:'Extract text'})).not.toBeInTheDocument();
 });
 it('retains a lost extraction key and explicitly retries it without duplicate submit',async()=>{
  const{fetch}=await setup([me(),response(200,metadata()),csrf(),new Error('offline'),csrf(),response(200,metadata('succeeded')),response(200,snippet())]);await screen.findByText('Text has not been extracted.');fireEvent.click(screen.getByRole('button',{name:'Extract text'}));
  await screen.findByText(/Extraction could not be confirmed/);expect(posts(fetch)).toHaveLength(1);const key=new URLSearchParams(location.hash.slice(1)).get('extraction_request');expect(key).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Retry same extraction'}));await screen.findByText('Private text');expect(posts(fetch)).toHaveLength(2);expect((posts(fetch)[0][1] as RequestInit).headers).toEqual((posts(fetch)[1][1] as RequestInit).headers);
 });
 it.each([403,409,429,500])('never auto-replays a %s mutation response',async code=>{
  const{fetch}=await setup([me(),response(200,metadata()),csrf(),response(code)]);await screen.findByText('Text has not been extracted.');fireEvent.click(screen.getByRole('button',{name:'Extract text'}));await screen.findByText(/Extraction could not be confirmed/);expect(posts(fetch)).toHaveLength(1);
 });
 it('restores UUID-only pending intent and performs GETs until explicit retry',async()=>{
  history.replaceState(null,'',`/#account=${account}&workspace=${workspace.id}&extraction_request=${rid}&extraction_document=${doc.id}&extraction_version=${doc.version_id}`);
  const{fetch}=await setup([me(),response(200,metadata('succeeded')),response(200,snippet())]);await screen.findByText('Private text');expect(screen.getByRole('button',{name:'Retry same extraction'})).toBeEnabled();expect(posts(fetch)).toHaveLength(0);
 });
 it('discards preview on loss of authorization and signals the parent to conceal',async()=>{
  const{unavailable}=await setup([me(),response(200,metadata('succeeded')),response(200,snippet()),response(404)]);await screen.findByText('Private text');fireEvent.click(screen.getByRole('button',{name:'Check extraction'}));await waitFor(()=>expect(unavailable).toHaveBeenCalled());expect(screen.queryByText('Private text')).not.toBeInTheDocument();
 });
 it('does not restore a late preview after unmount',async()=>{
  let release:(r:Response)=>void=()=>{};const slow=new Promise<Response>(resolve=>{release=resolve;});const{unmount}=await setup([me(),response(200,metadata('succeeded')),slow]);unmount();await act(async()=>release(response(200,snippet())));expect(screen.queryByText('Private text')).not.toBeInTheDocument();
 });
 it('immediately conceals text while logout is pending',async()=>{
  let release:(r:Response)=>void=()=>{};const slow=new Promise<Response>(resolve=>{release=resolve;});const{session}=await setup([me(),response(200,metadata('succeeded')),response(200,snippet()),csrf(),slow]);await screen.findByText('Private text');let done:Promise<void>;act(()=>{done=session.logout();});await waitFor(()=>expect(screen.queryByText('Private text')).not.toBeInTheDocument());await act(async()=>{release(response(204));await done;});
 });
 it('uses the server code-point cursor and replaces bounded pages',async()=>{
  const{fetch}=await setup([me(),response(200,metadata('succeeded')),response(200,snippet('😀',4096)),response(200,snippet('Next'))]);await screen.findByText('😀');fireEvent.click(screen.getByRole('button',{name:'Continue text'}));await screen.findByText('Next');expect(fetch.mock.calls.at(-1)?.[0]).toContain('offset=4096');expect(screen.queryByText('😀')).not.toBeInTheDocument();
 });
 it('rejects foreign or malformed extraction metadata without displaying content',async()=>{
  await setup([me(),response(200,{...metadata('succeeded'),status:['succeeded']})]);await screen.findByText(/Extraction access could not be verified/);expect(screen.queryByText('Private text')).not.toBeInTheDocument();
 });
});


describe('format-aware source preview (mock HTTP)', () => {
  const pdf: Original = { ...doc, content_type: 'application/pdf', original_filename: 'source.pdf' };
  const docx: Original = {
    ...doc, content_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    original_filename: 'source.docx',
  };
  const located = (location: Record<string, unknown>) => ({
    ...snippet(), lines: undefined, coverage: 'supported_profile_only',
    offset_unit: 'unicode_code_points', locations: [location],
  });

  it('labels physical PDF pages and renders text inertly', async () => {
    await setup([me(), response(200, metadata('succeeded')), response(200, located({
      kind: 'page', page: 2, text: '<script>fictional</script>',
    }))], 'owner', pdf);
    expect(await screen.findByText('Physical page 2')).toBeVisible();
    expect(screen.getByText('<script>fictional</script>')).toBeVisible();
    expect(document.querySelector('.text-extraction script')).toBeNull();
  });

  it('renders Word table coordinates without physical page labels', async () => {
    await setup([me(), response(200, metadata('succeeded')), response(200, located({
      kind: 'cell', block: 3, table: 1, row: 2, cell: 3, paragraph: 1, text: 'セル',
    }))], 'member', docx);
    expect(await screen.findByText('Table 1 · Row 2 · Cell 3 · Paragraph 1')).toBeVisible();
    expect(screen.getByText('セル')).toBeVisible();
    expect(screen.queryByText(/Physical page/)).toBeNull();
  });

  it('shows unsupported PDF coverage and keeps the original available', async () => {
    await setup([me(), response(200, { ...metadata('failed'), error_code: 'pdf_text_coverage' })],
      'owner', pdf);
    expect(await screen.findByText(/At least one PDF page has no supported text/)).toBeVisible();
    expect(screen.queryByLabelText('Extracted plain text')).toBeNull();
  });

  it('explains a refused parser without leaving a request to confirm', async () => {
    const { fetch } = await setup([me(), response(200, metadata()), csrf(),
      response(503, { code: 'parser_unavailable' })], 'owner', docx);
    await screen.findByText('Text has not been extracted.');
    fireEvent.click(screen.getByRole('button', { name: 'Extract text' }));
    expect(await screen.findByText(/unavailable on this computer.*Ubuntu updates, restart Citelith.*If this continues, see .*docs\/setup\.md/)).toBeVisible();
    expect(screen.queryByText(/file is safe/)).toBeNull();
    expect(screen.getByRole('button', { name: 'Extract text' })).toBeEnabled();
    expect(screen.queryByText(/blocked until this request is confirmed/)).toBeNull();
    expect(location.hash).not.toContain('extraction_request');
    expect(posts(fetch)).toHaveLength(1);
  });

  it('explains a recorded parser refusal', async () => {
    await setup([me(), response(200, { ...metadata('failed'), error_code: 'parser_unavailable' })],
      'owner', pdf);
    expect(await screen.findByText(/extraction is unavailable on this computer/)).toBeVisible();
  });

  it('keeps the pending request for any other service failure', async () => {
    await setup([me(), response(200, metadata()), csrf(),
      response(503, { code: 'extraction_unavailable' })], 'owner', pdf);
    await screen.findByText('Text has not been extracted.');
    fireEvent.click(screen.getByRole('button', { name: 'Extract text' }));
    expect(await screen.findByText(/Extraction could not be confirmed/)).toBeVisible();
    expect(screen.getByRole('button', { name: 'Retry same extraction' })).toBeEnabled();
  });
});
