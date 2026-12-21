import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { Documents } from '../Documents';
import { SessionClient } from '../api/session';
import type { Original } from '../api/documents';
import { DocumentLibrary } from './DocumentLibrary';
import { size } from './DocumentRow';

const id = (n: number) => '10000000-0000-4000-8000-' + String(n).padStart(12, '0');
const workspace = { id:id(1), name:'Cedar Studio', status:'active', role:'admin', created_at:'2026-01-01' } as const;
function original(n: number): Original {
  return { id:id(n), version_id:id(n+10), workspace_id:workspace.id, ordinal:1, uploaded_by:id(9),
    original_filename:'Report '+n+'.txt', content_type:'text/plain', byte_size:800, sha256:'a'.repeat(64),
    created_at:'2026-01-0'+n, status:'stored' };
}
const actions = { busy:false, pending:false, download:vi.fn(), inspect:vi.fn() };

it('combines local filters, keeps pagination available on no matches and clears filters', () => {
  const more = vi.fn();
  const pdf: Original = {...original(3), original_filename:'Design brief.pdf', content_type:'application/pdf'};
  render(<DocumentLibrary items={[original(2),pdf]} checks={{[pdf.version_id]:'Searchable'}} actions={actions} more={more} />);
  fireEvent.change(screen.getByLabelText('Filename'), {target:{value:'BRIEF'}});
  expect(screen.queryByText('Report 2.txt')).toBeNull();
  fireEvent.change(screen.getByLabelText('Preparation'), {target:{value:'Searchable'}});
  expect(screen.getByText(pdf.original_filename)).toBeVisible();
  fireEvent.change(screen.getByLabelText('Format'), {target:{value:'MD'}});
  expect(screen.getByText(/No loaded documents match/)).toBeVisible();
  fireEvent.click(screen.getByText('Load more documents'));
  expect(more).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByText('Clear filters'));
  expect(screen.getByText('Report 2.txt')).toBeVisible();
});

it('keeps the full name and disables unavailable original actions', () => {
  const item: Original = {...original(2), original_filename:'A'.repeat(300)+'.txt', status:'missing'};
  render(<DocumentLibrary items={[item]} checks={{[item.version_id]:'Searchable'}} actions={actions} />);
  expect(screen.getByText(item.original_filename)).toBeVisible();
  expect(within(screen.getByRole('table')).getByText('Unavailable')).toBeVisible();
  fireEvent.click(screen.getByText('•••'));
  expect(screen.getByRole('button',{name:/Download/})).toBeDisabled();
  expect(screen.getByRole('button',{name:/Inspect text/})).toBeDisabled();
});

it('uses binary units at file size boundaries', () => {
  expect([1,1024,2097152].map(size)).toEqual(['1 B','1.0 KiB','2.0 MiB']);
});

it('counts only verified version-bound successes and shares page and status reads across views', async () => {
  const session = new SessionClient();
  const auth = {phase:'authenticated', identity:{id:id(9)}, busy:false, notice:'', error:false} as const;
  vi.spyOn(session,'getSnapshot').mockReturnValue(auth);
  const items = [2,3,4,5].map(original);
  const request = vi.spyOn(session,'workspaceRequest').mockImplementation(async path => {
    if (path.endsWith('/documents')) return Response.json({items, next_cursor:id(8)});
    const item = items.find(row => path.includes(row.id))!;
    if (path.endsWith('/extraction')) return Response.json({workspace_id:workspace.id,
      document_id:item.id, version_id:item.version_id, status:item === items[1] ? 'not_requested' : 'succeeded'});
    return Response.json({workspace_id:workspace.id, document_id:item.id,
      version_id:item === items[2] ? id(99) : item.version_id, status:'succeeded',
      chunk_count:item === items[3] ? 0 : 3});
  });
  const navigate = vi.fn();
  const { rerender } = render(<Documents session={session} workspace={workspace} navigation={{active:'Overview',navigate}} />);
  await waitFor(() => expect(screen.getAllByText('Unknown')).toHaveLength(2));
  expect(screen.getByText('1 of 4')).toBeVisible();
  expect(screen.getByText('Needs extraction')).toBeVisible();
  expect(within(screen.getAllByRole('row')[1]).getByText('Report 5.txt')).toBeVisible();
  rerender(<Documents session={session} workspace={{...workspace}} navigation={{active:'Documents',navigate}} />);
  expect(screen.getByText(/Filters apply to loaded/)).toBeVisible();
  expect(request).toHaveBeenCalledTimes(8);
  expect(request.mock.calls.some(([path]) => path.includes(items[1].id) && path.endsWith('/index'))).toBe(false);
});

it('conceals loaded names when a preparation check reports revoked access', async () => {
  const session = new SessionClient();
  const auth = {phase:'authenticated', identity:{id:id(9)}, busy:false, notice:'', error:false} as const;
  vi.spyOn(session,'getSnapshot').mockReturnValue(auth);
  const request = vi.spyOn(session,'workspaceRequest')
    .mockResolvedValueOnce(Response.json({items:[original(2), original(3)], next_cursor:null}))
    .mockResolvedValueOnce(new Response(null, {status:403}));
  render(<Documents session={session} workspace={workspace} />);
  expect(await screen.findByText(/source access is no longer available/)).toBeVisible();
  expect(screen.queryByText('Report 2.txt')).toBeNull();
  expect(request).toHaveBeenCalledTimes(2);
});

it('cancels an unsubmitted file and starts with a fresh selection', async () => {
  const session = new SessionClient();
  const auth = {phase:'authenticated', identity:{id:id(9)}, busy:false, notice:'', error:false} as const;
  vi.spyOn(session,'getSnapshot').mockReturnValue(auth);
  const request = vi.spyOn(session,'workspaceRequest')
    .mockResolvedValueOnce(Response.json({items:[], next_cursor:null}));
  render(<Documents session={session} workspace={workspace} />);
  await screen.findByText('No accessible documents yet.');
  fireEvent.click(screen.getByText('Upload document'));
  fireEvent.change(screen.getByLabelText('Choose a document'), {target:{files:[new File(['brief'],'Brief.txt')]}});
  expect(screen.getByText('Upload original')).toBeEnabled();
  fireEvent.click(screen.getByText('Cancel'));
  expect(screen.queryByRole('dialog')).toBeNull();
  fireEvent.click(screen.getByText('Upload document'));
  expect(screen.getByText('Upload original')).toBeDisabled();
  expect(request).toHaveBeenCalledOnce();
});
