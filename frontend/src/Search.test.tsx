import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SessionClient } from './api/session';
import { type Original } from './api/documents';
import { type Workspace } from './api/workspaces';
import { IndexPanel } from './Indexing';
import { WorkspaceSearch } from './Search';

const account='10000000-0000-4000-8000-000000000001';
const workspace:Workspace={id:'20000000-0000-4000-8000-000000000001',name:'Test scope',role:'owner',status:'active',created_at:'2026-12-11T00:00:00Z'};
const doc:Original={id:'30000000-0000-4000-8000-000000000001',workspace_id:workspace.id,version_id:'40000000-0000-4000-8000-000000000001',ordinal:1,original_filename:'notes.txt',content_type:'text/plain',byte_size:10,sha256:'a'.repeat(64),uploaded_by:account,status:'stored',created_at:'2026-12-11T00:00:00Z'};
const respond=(code:number,data?:unknown)=>new Response(data===undefined?null:JSON.stringify(data),{status:code});
const me=()=>respond(200,{id:account}),csrf=()=>respond(200,{csrf_token:'c'.repeat(43)});
const hit=(text='<script>inert source</script>')=>({chunk_id:'50000000-0000-4000-8000-000000000001',workspace_id:workspace.id,document_id:doc.id,version_id:doc.version_id,start:850,end:850+[...text].length,text,score:.04,original_filename:'notes.txt',extraction_id:doc.id,index_id:doc.id,span_id:doc.id,generation:1,sha256:doc.sha256,offset_unit:'unicode_code_points',
  locations:[{kind:'line',number:3,start:850,end:900,intersection_start:850,intersection_end:850+[...text].length}]});
const sourceReplies=()=>[respond(200,doc),respond(200,{...doc,document_id:doc.id,status:'succeeded',generation:1}),
  ...[850,852].map(start=>respond(200,{...doc,document_id:doc.id,run_id:doc.id,span_id:doc.id,start,end:880,offset_unit:'unicode_code_points',next_offset:null,lines:[]}))];
const metadata=(status='not_requested')=>({...doc,document_id:doc.id,status,chunk_count:status==='succeeded'?3:null});
const clients:SessionClient[]=[];
async function setup(replies:(Response|Error|Promise<Response>)[],kind='search',role:Workspace['role']='owner') {
  const fetch=vi.fn(async(_url:string,_options?:RequestInit)=>{
    const value=replies.shift();if(value instanceof Error)throw value;
    if(!value)throw new Error('Unexpected request');return value;
  });
  vi.stubGlobal('fetch',fetch);
  const session=new SessionClient();clients.push(session);session.start();
  await waitFor(()=>expect(session.getSnapshot().phase).toBe('authenticated'));
  async function inspect(offset: number, chunk = hit().chunk_id) {
    const base = `/api/v1/workspaces/${workspace.id}/documents/${doc.id}/versions/${doc.version_id}/extraction`;
    await waitFor(() => expect(fetch.mock.calls.some(([url]) => url === base + '/preview?offset=' + offset + '&limit=4096')).toBe(true));
    const first = fetch.mock.calls.find(([url]) => url === base + '/preview?offset=850&limit=4096');
    expect(first?.[1]?.headers).toMatchObject({'X-Evidoc-Chunk':chunk});
  }
  const rendered=render(kind!=='index'?<WorkspaceSearch destination={kind === 'evidence' ? 'Evidence Discovery' : 'Search'} session={session} workspace={{...workspace,role}} revision={0}/>:<IndexPanel session={session} workspace={{...workspace,role}} document={doc} revision={0}/>);
  return {session,fetch,inspect,...rendered};
}
afterEach(()=>{cleanup();for(const session of clients.splice(0))session.stop();history.replaceState(null,'','/');});
function submit(query='pump inspection') {
  fireEvent.change(screen.getByLabelText('Search indexed passages'),{target:{value:query}});
  fireEvent.click(screen.getByRole('button',{name:'Search passages'}));
}
const posts=(fetch:ReturnType<typeof vi.fn>)=>fetch.mock.calls.filter(call=>(call[1] as RequestInit)?.method==='POST');

describe('workspace lexical search (mock HTTP)',()=>{
  it('submits confidential query in a CSRF POST and renders actual inert passages',async()=>{
    const {fetch,inspect}=await setup([me(),csrf(),respond(200,{items:[hit()]}),...sourceReplies()]);
    submit('Confidential phrase');
    await screen.findByText('<script>inert source</script>');
    const mutation=posts(fetch)[0];expect(mutation[0]).toBe(`/api/v1/workspaces/${workspace.id}/search`);
    expect((mutation[1] as RequestInit).body).toBe(JSON.stringify({query:'Confidential phrase',limit:5}));
    expect((mutation[1] as RequestInit).headers).toMatchObject({'X-CSRF-Token':'c'.repeat(43)});
    expect(document.querySelector('#workspace-search script')).toBeNull();
    expect(location.href).not.toContain('Confidential');expect(localStorage.length+sessionStorage.length).toBe(0);
    fireEvent.click(screen.getByRole('button',{name:'Open source notes.txt'}));
    await inspect(850);
  });
  it('represents no matches with an empty result list',async()=>{
    await setup([me(),csrf(),respond(200,{items:[]})]);submit();
    await screen.findByText('No matching passages.');expect(screen.queryByRole('button',{name:/Open source/})).toBeNull();
  });
  it.each([403,422,500])('does not automatically replay a %s search response',async status=>{
    const {fetch}=await setup([me(),csrf(),respond(status)]);submit();
    await screen.findByText(/Search access could not be verified/);expect(posts(fetch)).toHaveLength(1);
  });
  it('rejects foreign result metadata without revealing its text',async()=>{
    await setup([me(),csrf(),respond(200,{items:[{...hit('private foreign'),workspace_id:account}]})]);submit();
    await screen.findByText(/Search access could not be verified/);expect(screen.queryByText('private foreign')).toBeNull();
  });
  it('does not restore a late query result after unmount',async()=>{
    let release:(value:Response)=>void=()=>{};const later=new Promise<Response>(resolve=>{release=resolve;});
    const {unmount}=await setup([me(),csrf(),later]);submit();unmount();
    await act(async()=>release(respond(200,{items:[hit('Late protected')]})));
    expect(screen.queryByText('Late protected')).toBeNull();
  });
  it('discards a late result after source invalidation and allows a fresh search',async()=>{
    let release:(value:Response)=>void=()=>{};const later=new Promise<Response>(resolve=>{release=resolve;});
    const {session,rerender}=await setup([me(),csrf(),later,csrf(),respond(200,{items:[]})]);
    submit();
    await waitFor(()=>expect(screen.getByRole('button',{name:'Search passages'})).toBeDisabled());
    rerender(<WorkspaceSearch session={session} workspace={workspace} revision={1}/>);
    await act(async()=>release(respond(200,{items:[hit('Deleted stale result')]})));
    expect(screen.queryByText('Deleted stale result')).toBeNull();
    submit();await screen.findByText('No matching passages.');
  });
  it('clears protected results while logout is pending',async()=>{
    let release:(value:Response)=>void=()=>{};const later=new Promise<Response>(resolve=>{release=resolve;});
    const {session}=await setup([me(),csrf(),respond(200,{items:[hit('Private search')]}),csrf(),later]);
    submit();await screen.findByText('Private search');let finished:Promise<void>;
    act(()=>{finished=session.logout();});await waitFor(()=>expect(screen.queryByText('Private search')).toBeNull());
    await act(async()=>{release(respond(204));await finished;});
  });
});

describe('intentional indexing (mock HTTP)',()=>{
  it('requires explicit action and retains the same key after an ambiguous response',async()=>{
    const {fetch}=await setup([me(),respond(200,metadata()),csrf(),new Error('offline'),csrf(),respond(200,metadata('succeeded'))],'index');
    await screen.findByText('Document has not been indexed.');expect(posts(fetch)).toHaveLength(0);
    fireEvent.click(screen.getByRole('button',{name:'Index document'}));await screen.findByText(/Indexing could not be confirmed/);
    const key=new URLSearchParams(location.hash.slice(1)).get('index_request');expect(key).toBeTruthy();
    fireEvent.click(screen.getByRole('button',{name:'Retry same indexing'}));await screen.findByText('Document available for lexical search.');
    expect(posts(fetch)).toHaveLength(2);
    expect((posts(fetch)[0][1] as RequestInit).headers).toEqual((posts(fetch)[1][1] as RequestInit).headers);
    expect(location.hash).not.toContain('index_request');
  });
  it('shows read-only status to Members',async()=>{
    await setup([me(),respond(200,metadata('succeeded'))],'index','member');
    await screen.findByText('Document available for lexical search.');expect(screen.queryByRole('button',{name:'Index document'})).toBeNull();
  });
  it('requires eligible extracted text before offering indexing',async()=>{
    await setup([me(),respond(409)],'index');await screen.findByText('Extract text before indexing this document.');
    expect(screen.queryByRole('button',{name:'Index document'})).toBeNull();
  });
  it('restores pending UUID intent with GET-only status until explicit retry',async()=>{
    history.replaceState(null,'',`/#account=${account}&workspace=${workspace.id}&index_document=${doc.id}&index_version=${doc.version_id}&index_request=${account}`);
    const {fetch}=await setup([me(),respond(200,metadata('succeeded'))],'index');
    await screen.findByText('Document available for lexical search.');expect(posts(fetch)).toHaveLength(0);
    expect(screen.getByRole('button',{name:'Retry same indexing'})).toBeEnabled();
  });
});

describe('explicit ranked search modes (mock HTTP)', () => {
  it('shows partial authorized coverage and semantic source coordinates', async () => {
    const { fetch, inspect } = await setup([me(), csrf(), respond(200, {
      items: [{ ...hit('Fictional source content'), score: -.02, representation: {
        start: 852, end: 860, locations: [{kind:'line', number:3}],
      } }],
      requested_mode: 'semantic', executed_mode: 'semantic', state: 'searched',
      coverage: { lexical_documents: 2, semantic_documents: 1 },
    }), ...sourceReplies()]);
    fireEvent.click(screen.getByRole('radio', {name: 'Semantic'}));
    submit();
    await screen.findByText('Ranked semantic passages');
    expect(screen.getByText('Semantic indexing covers 1 of 2 indexed documents.')).toBeVisible();
    expect(JSON.parse((posts(fetch)[0][1] as RequestInit).body as string).mode).toBe('semantic');
    fireEvent.click(screen.getByText('Source locations'));
    expect(screen.getByText(/Matched interval 852–860/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Open source notes.txt' }));
    await inspect(852);
  });
  it('distinguishes an unavailable model from an empty semantic index', async () => {
    await setup([me(), csrf(), respond(503, {code: 'model_unavailable'}), csrf(), respond(200, {
      items: [], requested_mode: 'hybrid', executed_mode: null, state: 'no_semantic_index',
      coverage: { lexical_documents: 2, semantic_documents: 0 },
    })]);
    fireEvent.click(screen.getByRole('radio', {name: 'Hybrid'}));
    submit();
    await screen.findByText('The local search model is unavailable.');
    submit();
    await screen.findByText('No documents have completed semantic indexing.');
  });
});

describe('evidence discovery (mock HTTP)', () => {
  function discover() {
    fireEvent.change(screen.getByLabelText('Question or query'), {target: {value: 'Private question'}});
    fireEvent.click(screen.getByRole('button', {name: 'Find evidence'}));
  }
  const answer = {
    requested_mode: 'semantic', executed_mode: 'semantic', state: 'searched',
    coverage: { lexical_documents: 3, semantic_documents: 2 },
    items: [1,2].map(i => ({...hit(), extraction_id: doc.id,
      generation: 1, index_id: doc.id, span_id: doc.id, sha256: 'a'.repeat(64),
      offset_unit: 'unicode_code_points',
      locations: [{kind:'line', number:3, start:850, end:900, intersection_start:850, intersection_end:hit().end}],
      chunk_id: '50000000-0000-4000-8000-80000000000' + i,
      representation: {start: 852, end: 854, locations: [{kind: 'line', number: 3}]}})),
  };
  it('rejects an inconsistent source intersection before rendering', async () => {
    const invalid = {...answer.items[0], locations:[{...answer.items[0].locations[0], intersection_start:851}]};
    await setup([me(), csrf(), respond(200, {...answer, items:[invalid]})], 'evidence');
    discover();
    await screen.findByText(/Search access could not be verified/);
    expect(screen.queryByRole('list', {name:'Evidence passages'})).toBeNull();
  });
  it('uses Semantic, compares inert excerpts and clears selections on edits', async () => {
    const {fetch, inspect} = await setup([me(), csrf(), respond(200, answer), ...sourceReplies()], 'evidence');
    discover();
    await screen.findByText(/Partial coverage/);
    expect(JSON.parse(posts(fetch)[0][1].body)).toEqual({query:'Private question', limit:5, mode:'semantic'});
    const boxes = screen.getAllByRole('checkbox');
    expect(screen.getByText('Compare selected (0)')).toBeDisabled();
    fireEvent.click(boxes[0]);
    expect(screen.getByText('Compare selected (1)')).toBeDisabled();
    fireEvent.click(boxes[1]);
    expect(screen.getByText('Compare selected (2)')).toBeEnabled();
    fireEvent.click(screen.getByText('Compare selected (2)'));
    expect(screen.getByRole('list', {name:'Compared passages'}).querySelectorAll('pre')).toHaveLength(2);
    expect(screen.getByRole('list', {name:'Compared passages'}).querySelector('script')).toBeNull();
    fireEvent.click(screen.getByRole('button', {name:'Open source rank 1'}));
    await inspect(850, answer.items[0].chunk_id);
    fireEvent.click(screen.getByText(/Back to comparison/));
    fireEvent.click(screen.getByText(/Back to Evidence Discovery/));
    fireEvent.change(screen.getByLabelText('Question or query'), {target:{value:'new'}});
    expect(screen.queryByRole('list', {name:'Compared passages'})).toBeNull();
    expect(screen.queryByRole('checkbox')).toBeNull();
    expect(localStorage.length + sessionStorage.length).toBe(0);
    expect(location.href).not.toContain('Private');
  });
  it.each([
    [503, 'model_unavailable', /embedding worker is unavailable/],
    [503, 'query_deadline', /timed out/],
    [503, 'source_unavailable', /Source verification failed/],
    [404, '', /access is no longer available/],
    [200, '', /No matching passages/],
  ] as const)('reports %s %s without answer claims', async (status, code, message) => {
    await setup([me(), csrf(), respond(status, status === 200 ? {...answer,items:[]} : {code})], 'evidence');
    discover();
    await screen.findByText(message);
    expect(screen.queryByRole('list', {name:'Evidence passages'})).toBeNull();
  });
});
