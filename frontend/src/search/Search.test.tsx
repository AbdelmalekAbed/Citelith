import { useState } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { SessionClient } from '../api/session';
import { Documents } from '../Documents';
import { WorkspaceSearch } from '../Search';
import type { Destination } from '../shell/Shell';

const id = (n: number) => '10000000-0000-4000-8000-' + String(n).padStart(12, '0');
const workspace = { id:id(1), name:'Cedar Studio', status:'active', role:'admin', created_at:'2026-01-01' } as const;
function setup() {
  const session = new SessionClient();
  vi.spyOn(session, 'getSnapshot').mockReturnValue({
    phase:'authenticated', identity:{id:id(2)}, busy:false, notice:'', error:false,
  });
  const request = vi.spyOn(session, 'workspaceRequest');
  return {session, request, workspace, revision:0};
}

it.each([
  ['Search indexed passages', 'Search', 'Search indexed passages'],
  ['Find evidence', 'Evidence Discovery', 'Question or query'],
])('opens the %s shortcut with input focus and no search request', async (shortcut, title, field) => {
  const {session, request} = setup();
  request.mockResolvedValue(Response.json({items:[], next_cursor:null}));
  function Host() {
    const [active, navigate] = useState<Destination>('Overview');
    return <Documents {...{session, workspace}} navigation={{active, navigate}} />;
  }
  render(<Host />);
  await screen.findByText('No accessible documents yet.');
  fireEvent.click(screen.getByRole('button', {name:shortcut}));
  expect(screen.getByRole('heading', {name:title})).toBeVisible();
  expect(screen.getByLabelText(field)).toHaveFocus();
  expect(request).toHaveBeenCalledTimes(1);
});

const text = 'فاتورة 📄\n    <img src=x>\nPaiement à réception.';
const hit = {
  workspace_id:workspace.id, document_id:id(3), version_id:id(4), chunk_id:id(5), original_filename:'Invoice.txt',
  start:0, end:[...text].length, text, score:0.2, locations:[{kind:'line', number:1}],
};
function submit() {
  fireEvent.change(screen.getByLabelText('Search indexed passages'), {target:{value:'invoice'}});
  fireEvent.click(screen.getByText('Search passages'));
}
it.each(['cancel', 'workspace', 'destination'])('discards late protected data after %s', async reason => {
  const props = setup();
  let release!: (response: Response) => void;
  const pending = new Promise<Response>(resolve => { release = resolve; });
  props.request.mockReturnValueOnce(pending);
  const {rerender, container} = render(<WorkspaceSearch {...props} />);
  submit();
  expect(screen.getByText('Searching…')).toBeVisible();
  if (reason === 'cancel') {
    fireEvent.click(screen.getByText('Cancel search'));
    expect(screen.getByText('Search cancelled.')).toBeVisible();
    props.request.mockResolvedValueOnce(Response.json({items:[]}));
    submit();
    await screen.findByText('No matching passages.');
  } else if (reason === 'workspace') {
    rerender(<WorkspaceSearch {...props} workspace={{...workspace, id:id(9)}} />);
    expect(screen.getByLabelText('Search indexed passages')).toHaveValue('');
  } else {
    rerender(<WorkspaceSearch {...props} destination="Evidence Discovery" />);
    expect(screen.getByLabelText('Question or query')).toBeEnabled();
  }
  await act(async () => release(Response.json({items:[hit]})));
  expect(container.querySelector('pre')).toBeNull();
  expect(screen.queryByText('Searching…')).toBeNull();
});

it('keeps canonical Unicode and whitespace, then resets results on mode change without fallback', async () => {
  const props = setup();
  props.request.mockResolvedValueOnce(Response.json({items:[hit]}))
    .mockResolvedValueOnce(Response.json({code:'query_inference_deadline'}, {status:503}));
  const {container} = render(<WorkspaceSearch {...props} loaded={{total:4, indexed:1}} />);
  expect(screen.getByText(/1 of 4 loaded/)).toBeVisible();
  expect(screen.getByLabelText('Lexical')).toBeChecked();
  submit();
  await screen.findByText('Invoice.txt');
  expect(container.querySelector('pre')?.textContent).toBe(text);
  expect(container.querySelector('img')).toBeNull();
  fireEvent.click(screen.getByLabelText('Hybrid'));
  expect(container.querySelector('pre')).toBeNull();
  submit();
  await screen.findByText(/timed out/);
  expect(screen.getByLabelText('Hybrid')).toBeChecked();
  expect(props.request).toHaveBeenCalledTimes(2);
});

it('distinguishes missing workspace indexes from loaded coverage', async () => {
  const props = setup();
  props.request.mockResolvedValue(Response.json({
    requested_mode:'semantic', executed_mode:null, state:'no_semantic_index',
    coverage:{lexical_documents:0, semantic_documents:0}, items:[],
  }));
  render(<WorkspaceSearch {...props} loaded={{total:4, indexed:0}} />);
  fireEvent.click(screen.getByLabelText('Semantic'));
  submit();
  await screen.findByText(/No indexed documents/);
  expect(screen.queryByText(/of 4 loaded/)).toBeNull();
  expect(screen.queryByText(/No matching/)).toBeNull();
});

it('rejects a result without a source location before it can enter the reader', async () => {
  const props = setup();
  props.request.mockResolvedValueOnce(Response.json({items:[{...hit,locations:[]}]}));
  render(<WorkspaceSearch {...props} />);
  submit();
  await screen.findByText(/Search access could not be verified/);
  expect(screen.queryByRole('button',{name:/Open source/})).toBeNull();
});
