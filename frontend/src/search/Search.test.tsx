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

it.each([
  ['AP-2025-014', 'AP-2025-014', true],
  ['ap-2025-014', '📄 (Ap-2025-014),', true],
  ['AP-2030-999', 'AP-2025-014', false],
  ['AP-2025-014', 'Unrelated', 'related'],
  ['KA-123', 'KA-123', false],
  ['AS-456', 'Aſ-456', false],
  ['AP-12', 'AP approved on 12 May', 'related'],
  ['AP-123', 'éAP-123β', 'related'],
  ['AP-123', 'AX-1230', 'related'],
  ['AP-2025-014', 'AP-2025-0140 XAP-2025-014 AP-2025-014-A 1-AP-2025-014', false],
  ['Find AP-2025-014', 'AP-2025-014', null],
  ['year-end', 'budget', null],
] as const)('classifies %s in %s', async (query, excerpt, exact) => {
  const props = setup();
  props.request.mockResolvedValue(Response.json({items:[{...hit,text:excerpt,end:[...excerpt].length}]}));
  render(<WorkspaceSearch {...props} />);
  fireEvent.change(screen.getByLabelText('Search indexed passages'), {target:{value:query}});
  fireEvent.click(screen.getByText('Search passages'));
  await screen.findByText('Ranked lexical passages');
  expect(!!screen.queryByText('Partial reference match')).toBe(exact === false);
  expect(!!screen.queryByText('Related result')).toBe(exact === 'related');
  expect(!!screen.queryByText('Exact reference in excerpt')).toBe(exact === true);
  expect(!!screen.queryByText(/No exact reference/)).toBe(exact === false || exact === 'related');
});

it('keeps partial and exact excerpts in their returned order without an absence warning', async () => {
  const props = setup();
  const items = ['AP-2025-0140', 'AP-2025-014'].map((text, i) =>
    ({...hit, chunk_id:id(6+i), text, end:text.length}));
  props.request.mockResolvedValue(Response.json({items}));
  render(<WorkspaceSearch {...props} />);
  fireEvent.change(screen.getByLabelText('Search indexed passages'), {target:{value:'AP-2025-014'}});
  fireEvent.click(screen.getByText('Search passages'));
  await screen.findByText('2 results');
  const cards = screen.getAllByText(/^Rank [0-9]+$/).map(rank => rank.closest('li'));
  expect(cards).toHaveLength(2);
  expect(cards[0]).toHaveTextContent('Partial reference match');
  expect(cards[1]).toHaveTextContent('Exact reference in excerpt');
  expect(screen.queryByText(/No exact reference/)).toBeNull();
});

it('keeps words and identifiers intact at the compact boundary and preserves all whitespace', async () => {
  const props = setup();
  const prefix = '📄'.repeat(235) + ' AP-2025-014';
  const long = prefix + '\n  other terms\t'.repeat(30);
  const items = [long, 'Short excerpt'].map((text, i) =>
    ({...hit, chunk_id:id(6+i), text, end:[...text].length}));
  props.request.mockResolvedValue(Response.json({items}));
  const {container} = render(<WorkspaceSearch {...props} />);
  submit();
  const more = await screen.findByRole('button',{name:'Show more'});
  const pre = container.querySelector('pre')!;
  expect(pre.firstChild?.textContent).toBe(prefix);
  expect(pre.textContent).toBe(long);
  expect(pre.querySelector('span')).not.toBeVisible();
  fireEvent.click(more);
  expect(pre.querySelector('span')).toBeVisible();
  expect(pre.textContent).toBe(long);
  fireEvent.click(screen.getByRole('button',{name:'Show less'}));
  expect(more).toHaveAttribute('aria-expanded','false');
  expect(screen.getByText('Short excerpt')).toBeVisible();
});

it('centres each excerpt on the matching words and keeps the full text', async () => {
  const props = setup();
  const filler = '🚀 Relevé fictif de marée. '.repeat(15);
  const long = filler + 'Un modèle CNN–LSTM prévoit la marée. ' + filler;
  const semantic = {start:0, end:[...long].length, locations:[]};
  const items = [{...hit, text:long, end:[...long].length}, {...hit, chunk_id:id(6), text:'Rien ici.', end:9}]
    .map(item => ({...item, representation:{...semantic, end:item.end}}));
  props.request.mockResolvedValue(Response.json({requested_mode:'semantic', executed_mode:'semantic', state:'searched',
    coverage:{lexical_documents:1, semantic_documents:1}, items}));
  const {container} = render(<WorkspaceSearch {...props} />);
  fireEvent.click(screen.getByLabelText('Semantic'));
  fireEvent.change(screen.getByLabelText('Search indexed passages'), {target:{value:'Comment marche le modele CNN-LSTM ?'}});
  fireEvent.click(screen.getByText('Search passages'));
  const more = await screen.findByRole('button', {name:'Show more'});
  const pre = container.querySelector('pre')!;
  const marks = () => Array.from(pre.querySelectorAll('mark'), mark => mark.textContent);
  expect(marks()).toEqual(['modèle', 'CNN–LSTM']);
  for (const mark of pre.querySelectorAll('mark')) expect(mark).toBeVisible();
  const [before, after] = pre.querySelectorAll('span');
  expect(before).not.toBeVisible();
  expect(after).not.toBeVisible();
  const shown = [...long].length - [...before.textContent + after.textContent].length;
  expect(shown).toBeGreaterThanOrEqual(240);
  expect(shown).toBeLessThan(270);
  expect(pre.textContent).toBe(long);
  fireEvent.click(more);
  expect(before).toBeVisible();
  expect(pre.textContent).toBe(long);
  const note = 'No matching keywords were highlighted. Check the passage for relevance.';
  expect(screen.getAllByText(note)).toHaveLength(1);
  // The same note covers Hybrid, and a passage that shares only the ignored word "le".
  const shared = {...items[1], text:'Le bilan.'};
  props.request.mockResolvedValueOnce(Response.json({requested_mode:'hybrid', executed_mode:'hybrid', state:'searched',
    coverage:{lexical_documents:1, semantic_documents:1}, items:[shared]}));
  fireEvent.click(screen.getByLabelText('Hybrid'));
  fireEvent.click(screen.getByText('Search passages'));
  await screen.findByText('Le bilan.');
  expect(screen.getAllByText(note)).toHaveLength(1);
  expect(container.querySelector('mark')).toBeNull();
});
