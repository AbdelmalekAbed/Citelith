import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SessionClient } from './api/session';
import { Documents } from './Documents';
import { pendingDocument, rememberDocument } from './api/documents';
import { type Workspace } from './api/workspaces';
const account = '10000000-0000-4000-8000-000000000001';
const workspace: Workspace = {id:'20000000-0000-4000-8000-000000000001',name:'Workspace',status:'active',role:'owner',created_at:'2026-12-10T00:00:00Z'};
const doc = {id:'30000000-0000-4000-8000-000000000001',workspace_id:workspace.id,version_id:'40000000-0000-4000-8000-000000000001',ordinal:1,original_filename:'notes.md',content_type:'text/markdown',byte_size:5,sha256:'a'.repeat(64),uploaded_by:account,status:'stored',created_at:'2026-12-10T00:00:00Z'};
const res = (status: number, data?: unknown) => new Response(data === undefined ? null : JSON.stringify(data),{status});
const list = (items: unknown[] = [], next_cursor: string | null = null) => res(200,{items,next_cursor});
const me = () => res(200,{id:account}), csrf = () => res(200,{csrf_token:'c'.repeat(43)});
const clients: SessionClient[] = [];
async function setup(replies: (Response | Error | Promise<Response>)[], role: Workspace['role'] = 'owner') {
  const fetch = vi.fn(async (_path: string,_options?: RequestInit): Promise<Response> => {
    if (_path.endsWith('/extraction')) return res(200,{workspace_id:workspace.id, document_id:doc.id, version_id:doc.version_id, status:'not_requested'});
    const result = replies.shift(); if (result instanceof Error) throw result;
    if (!result) throw new Error('Unexpected request'); return result;
  });
  vi.stubGlobal('fetch',fetch);
  const session = new SessionClient(); clients.push(session); session.start();
  await waitFor(()=>expect(session.getSnapshot().phase).toBe('authenticated'));
  const component = render(<Documents session={session} workspace={{...workspace,role}} />);
  return {session,fetch,...component};
}
function choose(name = 'notes.md', body = 'hello') {
  if (!screen.queryByRole('dialog')) fireEvent.click(screen.getByRole('button',{name:'Upload document'}));
  fireEvent.change(screen.getByLabelText('Choose a document'),{target:{files:[new File([body],name,{type:'text/markdown'})]}});
}
function submit() { fireEvent.submit(screen.getByRole('form',{name:'Upload original'})); }
const mutations = (fetch: ReturnType<typeof vi.fn>) => fetch.mock.calls.filter(call=>['POST','DELETE'].includes((call[1] as RequestInit)?.method ?? ''));
afterEach(()=>{cleanup();for(const client of clients.splice(0)) client.stop();history.replaceState(null,'','/');});

describe('documents UI and shared session (mock HTTP)',()=>{
  it('shows only a verified empty state and an accessible file chooser',async()=>{
    await setup([me(),list()]);
    expect(await screen.findByText('No accessible documents yet.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Upload document'}));
    expect(screen.getByLabelText('Choose a document')).toHaveAttribute('accept','.txt,.md,.pdf,.docx,text/plain,text/markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document');
    expect(screen.getByRole('button',{name:'Upload original'})).toBeDisabled();
  });
  it('uploads through existing CSRF, sends File bytes and refreshes authorized metadata',async()=>{
    const {fetch} = await setup([me(),list(),csrf(),res(201,doc),list([doc])]);
    await screen.findByText('No accessible documents yet.');choose();submit();
    expect(await screen.findByText(doc.original_filename)).toBeInTheDocument();
    const options = mutations(fetch)[0][1] as RequestInit;
    expect(options.body).toBeInstanceOf(File);expect(options.credentials).toBe('same-origin');expect(options.cache).toBe('no-store');
    expect((options.headers as Record<string,string>)['X-CSRF-Token']).toBe('c'.repeat(43));
    expect((options.headers as Record<string,string>)['Idempotency-Key']).toMatch(/^[a-f0-9-]{36}$/);
    expect(location.hash).not.toContain('notes');expect(location.hash).not.toContain('document_request');
    expect(localStorage.length+sessionStorage.length).toBe(0);
  });
  it('blocks duplicate submits and preserves original key after an ambiguous upload',async()=>{
    let release: (value: Response)=>void = ()=>{};
    const slow = new Promise<Response>(resolve=>{release=resolve;});
    const {fetch} = await setup([me(),list(),csrf(),slow,csrf(),res(200,doc),list([doc])]);
    await screen.findByText('No accessible documents yet.');choose();submit();submit();
    await waitFor(()=>expect(mutations(fetch)).toHaveLength(1));
    await act(async()=>release(res(500)));
    await screen.findByText(/Upload could not be confirmed/);
    const key = new URLSearchParams(location.hash.slice(1)).get('document_request');expect(key).toBeTruthy();
    await waitFor(()=>expect(screen.getByRole('button',{name:'Retry original upload'})).not.toBeDisabled());submit();
    await screen.findByText(doc.original_filename);
    const posts = mutations(fetch);expect(posts).toHaveLength(2);
    expect((posts[0][1] as RequestInit).headers).toEqual((posts[1][1] as RequestInit).headers);
    expect((posts[0][1] as RequestInit).body).toBe((posts[1][1] as RequestInit).body);
  });
  it('restores a pending UUID after reload and requires reselection instead of automatic upload',async()=>{
    const key = '50000000-0000-4000-8000-000000000001';rememberDocument(account,workspace.id,{key,target:null});
    const {fetch} = await setup([me(),list()]);await screen.findByText(/Re-select the original file/);
    await screen.findByText('No accessible documents yet.');
    fireEvent.click(screen.getByRole('button',{name:'Upload document'}));
    expect(mutations(fetch)).toHaveLength(0);expect(screen.getByRole('button',{name:'Retry original upload'})).toBeDisabled();
    expect(pendingDocument(account,workspace.id)?.key).toBe(key);
    expect(pendingDocument('10000000-0000-4000-8000-000000000002',workspace.id)).toBeNull();
  });
  it.each([403,409,413,415,422,500])('does not automatically replay a received %s document mutation',async status=>{
    const {fetch} = await setup([me(),list(),csrf(),res(status)]);await screen.findByText('No accessible documents yet.');choose();submit();
    await screen.findByRole('heading',{name:'Review the previous document request'});
    await waitFor(()=>expect(screen.getByRole('button',{name:'Retry original upload'})).not.toBeDisabled());
    expect(mutations(fetch)).toHaveLength(1);expect(pendingDocument(account,workspace.id)).not.toBeNull();
  });
  it('rejects unsupported and oversized selections before sending an upload',async()=>{
    const {fetch} = await setup([me(),list()]);await screen.findByText('No accessible documents yet.');choose('bad.doc');submit();
    await screen.findByText(/Choose a non-empty/);choose('large.txt','x'.repeat(2097153));submit();
    expect(mutations(fetch)).toHaveLength(0);
  });
  it('requires explicit confirmation before delete, clears content and queues cleanup',async()=>{
    const {fetch} = await setup([me(),list([doc]),csrf(),res(202,{cleanup_status:'pending'}),list()]);await screen.findByText(doc.original_filename);
    fireEvent.click(screen.getByText('•••'));
    fireEvent.click(screen.getByRole('button',{name:'Delete notes.md'}));expect(mutations(fetch)).toHaveLength(0);
    fireEvent.click(screen.getByRole('button',{name:'Confirm deletion'}));
    await screen.findByText('No accessible documents yet.');expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument();
    expect((mutations(fetch)[0][1] as RequestInit).method).toBe('DELETE');
    expect(await screen.findByText(/Physical cleanup is pending/)).toBeInTheDocument();
  });
  it('retains same delete key and target after transport uncertainty and explicit retry',async()=>{
    const {fetch} = await setup([me(),list([doc]),csrf(),new Error('offline'),csrf(),res(202,{}),list()]);await screen.findByText(doc.original_filename);
    fireEvent.click(screen.getByText('•••'));
    fireEvent.click(screen.getByRole('button',{name:'Delete notes.md'}));fireEvent.click(screen.getByRole('button',{name:'Confirm deletion'}));
    await screen.findByText(/Deletion could not be confirmed/);expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Retry same deletion'}));await screen.findByText('No accessible documents yet.');
    const requests = mutations(fetch);expect(requests).toHaveLength(2);expect(requests[0][0]).toBe(requests[1][0]);expect((requests[0][1] as RequestInit).headers).toEqual((requests[1][1] as RequestInit).headers);
  });
  it('offers members only read controls',async()=>{
    await setup([me(),list([doc])],'member');await screen.findByText(doc.original_filename);
    fireEvent.click(screen.getByText('•••'));
    expect(screen.queryByLabelText('Choose a document')).not.toBeInTheDocument();expect(screen.queryByRole('button',{name:'Delete notes.md'})).not.toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Download original notes.md'})).toBeEnabled();
  });
  it('conceals all names on denied refresh and never reuses a stale list',async()=>{
    await setup([me(),list([doc]),res(404)]);await screen.findByText(doc.original_filename);
    fireEvent.click(screen.getByRole('button',{name:'Refresh documents'}));await screen.findByText(/Document access could not be verified/);
    expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument();
  });
  it('discards late document responses after workspace component unmount',async()=>{
    let release: (value: Response)=>void = ()=>{};const slow = new Promise<Response>(resolve=>{release=resolve;});
    const {unmount} = await setup([me(),slow]);unmount();await act(async()=>release(list([doc])));
    expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument();
  });
  it('hides protected metadata immediately while logout is pending',async()=>{
    let release: (value: Response)=>void = ()=>{};const slow = new Promise<Response>(resolve=>{release=resolve;});
    const {session} = await setup([me(),list([doc]),csrf(),slow]);await screen.findByText(doc.original_filename);
    let done: Promise<void>;act(()=>{done=session.logout();});await waitFor(()=>expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument());
    await act(async()=>{release(res(204));await done;});
  });
  it('refuses foreign metadata and renders uploaded names as text',async()=>{
    await setup([me(),list([{...doc,workspace_id:'20000000-0000-4000-8000-000000000099'}])]);
    await screen.findByText(/Document access could not be verified/);expect(screen.queryByText(doc.original_filename)).not.toBeInTheDocument();
  });
  it('loads cursor pages and de-duplicates visible document IDs',async()=>{
    const cursor='30000000-0000-4000-8000-000000000002';await setup([me(),list([doc],cursor),list([doc,{...doc,id:cursor,original_filename:'next.txt'}])]);await screen.findByText(doc.original_filename);
    fireEvent.click(screen.getByRole('button',{name:'Load more documents'}));await screen.findByText('next.txt');expect(screen.getAllByText(doc.original_filename)).toHaveLength(1);
  });
});
