import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { SessionClient } from '../api/session';
import { WorkspaceSearch } from '../Search';

const id = (n: number) => '10000000-0000-4000-8000-' + String(n).padStart(12, '0');
const workspace = {id:id(1), name:'Fiction', status:'active', role:'member', created_at:'2026-01-01'} as const;
const text = 'É📄e\u0301\n<img src=x>';
const start = 850, end = start + [...text].length;
const parent = {workspace_id:workspace.id, document_id:id(2), version_id:id(3)};
const doc = {...parent, id:id(2), ordinal:1, original_filename:'Due.md', content_type:'text/markdown',
  byte_size:1000, uploaded_by:id(4), status:'stored', sha256:'a'.repeat(64), created_at:'2026-01-01'};
const run = {...parent, id:id(5), generation:1, status:'succeeded'};
const span = {...parent, span_id:id(6), offset_unit:'unicode_code_points'};
const locations = [{kind:'line', number:8, start, end, intersection_start:start, intersection_end:end}];
const hits = [1,2,3,4,5].map(n => ({...span, chunk_id:id(10+n), index_id:id(7), extraction_id:run.id,
  generation:1, sha256:doc.sha256, original_filename:doc.original_filename, text, start, end, locations,
  score:0.6, representation:{start,end,locations}}));
function page(content = text, offset = start, more = false) {
  const stop = offset + [...content].length;
  return {...span, run_id:run.id, start:offset, end:stop, next_offset: more ? stop : null,
    lines:[{number:8,text:content,preview_start:offset,preview_end:stop,canonical_line_start:offset,
      canonical_line_end:stop, original_line_byte_start:0,original_line_byte_end:100}]};
}
const click = (name: string | RegExp) => fireEvent.click(screen.getByRole('button',{name}));
async function setup(discovery = false, query = 'When is payment due?', found = hits) {
  const session = new SessionClient();
  const auth = vi.spyOn(session,'getSnapshot').mockReturnValue({
    phase:'authenticated',busy:false,identity:{id:id(4)},notice:'',error:false,
  });
  const request = vi.spyOn(session,'workspaceRequest').mockResolvedValueOnce(Response.json(discovery ?
    {requested_mode:'semantic',executed_mode:'semantic',state:'searched',items:found,
      coverage:{lexical_documents:1,semantic_documents:1}} : {items:found.slice(0,2).map(hit => ({...hit,representation:undefined}))}));
  const props = {session, workspace, revision:0, onDenied:vi.fn(),
    destination:discovery ? 'Evidence Discovery' as const : 'Search' as const};
  const view = render(<WorkspaceSearch {...props} />);
  const field = screen.getByLabelText(discovery ? 'Question or query' : 'Search indexed passages');
  fireEvent.change(field,{target:{value:query}});
  click(discovery ? 'Find evidence' : 'Search passages');
  await screen.findAllByText('Due.md');
  function authorize() {
    return request.mockResolvedValueOnce(Response.json(doc)).mockResolvedValueOnce(Response.json(run));
  }
  return {...view, props, request, auth, field, authorize};
}

it('compares two then five in retrieval order, restores selection and keyboard focus through the reader', async () => {
  const {authorize} = await setup(true);
  const select = (rank: number) => fireEvent.click(screen.getByLabelText('Select rank '+rank+' for comparison'));
  select(4); select(2); click('Compare selected (2)');
  const compared = () => within(screen.getByRole('list',{name:'Compared passages'}));
  expect(compared().getAllByText(/^Rank /).map(el=>el.textContent)).toEqual(['Rank 2','Rank 4']);
  expect(compared().getAllByText('No matching keywords were highlighted. Check the passage for relevance.')).toHaveLength(2);
  expect(screen.getByText('When is payment due?')).toBeVisible();
  expect(screen.getByRole('button',{name:/Back to Evidence/})).toHaveFocus();
  click(/Back to Evidence/);
  expect(screen.getByRole('button',{name:'Compare selected (2)'})).toHaveFocus();
  select(5); select(1); select(3); click('Compare selected (5)');
  expect(compared().getAllByText(/^Rank /).map(el=>el.textContent)).toEqual([1,2,3,4,5].map(n=>'Rank '+n));
  authorize().mockResolvedValueOnce(Response.json(page()));
  click('Open source rank 4');
  await waitFor(() => {
    expect(screen.getByLabelText('Extracted plain text')).toHaveFocus();
  });
  click(/Back to comparison/);
  expect(screen.getByRole('button',{name:'Open source rank 4'})).toHaveFocus();
  click(/Back to Evidence/);
  for (const box of screen.getAllByRole('checkbox')) expect(box).toBeChecked();
});

it('checks the chunk on each page and highlights only the exact code points visible before and after a newline', async () => {
  const {authorize,request,container} = await setup();
  const first = page('É📄e\u0301\n',start,true);
  authorize().mockResolvedValueOnce(Response.json(first));
  openResult();
  await screen.findByLabelText('Extracted plain text');
  expect(container.querySelector('[data-passage]')?.textContent).toBe('É📄e\u0301\n');
  authorize().mockResolvedValueOnce(Response.json(first)).mockResolvedValueOnce(Response.json(page('<img src=x> context',start+5)));
  click('Continue text');
  const panel = await screen.findByLabelText('Extracted plain text');
  expect(panel.querySelector('[data-passage]')?.textContent).toBe('<img src=x>');
  expect(panel.querySelector('pre')?.textContent).toBe('<img src=x> context');
  expect(container.querySelector('img')).toBeNull();
  expect(request.mock.calls[6][1]?.headers).toEqual({'X-Evidoc-Chunk':hits[0].chunk_id});
  expect(request.mock.calls[7][0]).toContain('offset=855');
});

it.each(['coordinates','text'])('shows inert context without marking inconsistent %s', async reason => {
  const {authorize} = await setup();
  const data = page(reason === 'text' ? text.replace('É','E') : text);
  if (reason === 'coordinates') data.lines[0].preview_end++;
  authorize().mockResolvedValueOnce(Response.json(data));
  openResult();
  const panel = await screen.findByLabelText('Extracted plain text');
  expect(panel.querySelector('[data-passage], mark')).toBeNull();
  expect(document.getElementById('match-note')).toBeNull();
  expect(panel.querySelector('pre')?.textContent).toBe(data.lines[0].text);
});

function openResult(index = 0) {
  fireEvent.click(screen.getAllByRole('button',{name:'Open source Due.md'})[index]);
}

it.each(['edit','mode','search','workspace','deletion','logout','identity','close'])('ignores a late preview after %s', async reason => {
  const {authorize,field,rerender,props,auth,request} = await setup();
  let finish!: (response:Response) => void;
  authorize().mockReturnValueOnce(new Promise(resolve => {finish=resolve;}));
  openResult();
  await vi.waitFor(()=>expect(request).toHaveBeenCalledTimes(4));
  if (reason === 'edit') fireEvent.change(field,{target:{value:'new'}});
  if (reason === 'mode') fireEvent.click(screen.getByLabelText('Hybrid'));
  if (reason === 'search') {
    request.mockResolvedValueOnce(Response.json({items:[]}));
    fireEvent.submit(field.closest('form')!);
  }
  if (reason === 'workspace') rerender(<WorkspaceSearch {...props} workspace={{...workspace,id:id(20)}} />);
  if (reason === 'deletion') rerender(<WorkspaceSearch {...props} revision={1} />);
  if (reason === 'identity' || reason === 'logout') {
    auth.mockReturnValue(reason === 'logout' ? {...props.session.getSnapshot(),identity:null,phase:'anonymous'} :
      {...props.session.getSnapshot(),identity:{id:id(21)}});
    rerender(<WorkspaceSearch {...props} />);
  }
  if (reason === 'close') click(/Back to search/);
  await act(async()=>finish(Response.json(page('late context'))));
  expect(screen.queryByLabelText('Source preview')).toBeNull();
  expect(screen.queryByText('late context')).toBeNull();
  expect(props.onDenied).not.toHaveBeenCalled();
});

it('does not let an older denial conceal a newer source', async () => {
  const {request,authorize,props} = await setup();
  let finish!: (response:Response) => void;
  request.mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
  openResult(); click(/Back to search/);
  authorize().mockResolvedValueOnce(Response.json(page()));
  openResult(1);
  await screen.findByLabelText('Extracted plain text');
  await act(async()=>finish(new Response(null,{status:404})));
  expect(screen.getByLabelText('Extracted plain text')).toBeVisible();
  expect(props.onDenied).not.toHaveBeenCalled();
});

it.each([403,404,'span','run','generation','version'])('conceals results on denial or changed %s', async reason => {
  const {request,props,container} = await setup();
  request.mockResolvedValueOnce(Response.json(reason === 'version' ? {...doc,version_id:id(9)} : doc))
    .mockResolvedValueOnce(Response.json(reason === 'generation' ? {...run,generation:2} : run))
    .mockResolvedValueOnce(typeof reason === 'number' ? new Response(null,{status:reason}) :
      Response.json({...page(),[reason+'_id']:id(9)}));
  openResult();
  await screen.findByText(/no longer available/);
  expect(props.onDenied).toHaveBeenCalledOnce();
  expect(container.querySelector('pre')).toBeNull();
});

it('clears the visible page and search results when continuation access is revoked', async () => {
  const {authorize, props, container} = await setup();
  const first = page('É📄e\u0301\n',start,true);
  authorize().mockResolvedValueOnce(Response.json(first));
  openResult();
  await screen.findByLabelText('Extracted plain text');
  authorize().mockResolvedValueOnce(Response.json(first)).mockResolvedValueOnce(new Response(null,{status:403}));
  click('Continue text');
  expect(screen.queryByLabelText('Extracted plain text')).toBeNull();
  await screen.findByText(/no longer available/);
  expect(props.onDenied).toHaveBeenCalledOnce();
  expect(container.querySelector('pre')).toBeNull();
});

it('ignores a delayed successful page after a different overlapping passage opens', async () => {
  const {authorize, request} = await setup();
  let finish!: (response:Response) => void;
  authorize().mockReturnValueOnce(new Promise(resolve => {finish=resolve;}));
  openResult();
  await vi.waitFor(()=>expect(request).toHaveBeenCalledTimes(4));
  click(/Back to search/);
  authorize().mockResolvedValueOnce(Response.json(page(text+' current')));
  openResult(1);
  const panel = await screen.findByLabelText('Extracted plain text');
  await act(async()=>finish(Response.json(page(text+' stale'))));
  expect(panel.querySelector('pre')?.textContent).toBe(text+' current');
  expect(panel.querySelector('[data-passage]')?.textContent).toBe(text);
  expect(request.mock.calls[6][1]?.headers).toEqual({'X-Evidoc-Chunk':hits[1].chunk_id});
});

it('finds literal text across a verification edge without changing marks or fetching', async () => {
  const {authorize, request} = await setup();
  authorize().mockResolvedValueOnce(Response.json(page(text + '.* x>.* É📄e\u0301')));
  openResult();
  const panel = await screen.findByLabelText('Extracted plain text');
  const input = screen.getByLabelText('Find in passage');
  const calls = request.mock.calls.length;
  const find = (value:string) => fireEvent.change(input,{target:{value}});
  find('X>.*');
  expect(screen.getByText('1 of 2')).toBeVisible();
  click('Previous occurrence');
  expect(screen.getByText('2 of 2')).toBeVisible();
  click('Next occurrence');
  expect(screen.getByText('1 of 2')).toBeVisible();
  find('é📄e\u0301');
  expect(screen.getByText('1 of 2')).toBeVisible();
  find('[?');
  expect(screen.getByText('No matches')).toBeVisible();
  click('Clear');
  expect(input).toHaveValue('');
  expect(panel.querySelector('[data-passage]')?.textContent).toBe(text);
  expect(request).toHaveBeenCalledTimes(calls);
});

// Fictional text. The last sentence is outside the cited passage.
const cited = 'Un mode\u0300le CNN–LSTM 🚀 prévoit la marée.', outside = ' CNN–LSTM.';
const passage = {...hits[0], text:cited, start, end:start + [...cited].length};
function cite(discovery: boolean) {
  const place = [{kind:'line', number:8, start, end:passage.end, intersection_start:start, intersection_end:passage.end}];
  return {...passage, locations:place, representation:discovery ? {start, end:passage.end, locations:place} : undefined} as typeof hits[0];
}
it.each([
  ['CNN-LSTM', false, ['CNN–LSTM'], 'Your words found here: CNN–LSTM.'],
  ['modele', true, ['mode\u0300le'], 'Your words found here: mode\u0300le.'],
  ['Quand la voiture est-elle partie ?', true, [], 'No matching keywords were highlighted. Check the passage for relevance.'],
  ['la voiture', false, ['la'], 'Only common words from your query appear here. Your words found here: la.'],
  ['voiture', false, [], 'Keyword match. The matching word could not be located for highlighting.'],
])('opens %s with only its words marked inside the cited passage', async (query, discovery, marks, note) => {
  const scroll = vi.fn();
  const original = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function () { scroll(this.tagName === 'MARK' ? this.textContent : this.id); };
  try {
    const {authorize} = await setup(discovery, query, [cite(discovery)]);
    authorize().mockResolvedValueOnce(Response.json(page(cited + outside)));
    click(discovery ? 'Open source rank 1' : 'Open source Due.md');
    const panel = await screen.findByLabelText('Extracted plain text');
    expect(Array.from(panel.querySelectorAll('mark'), mark => mark.textContent)).toEqual(marks);
    expect(panel.querySelector('[data-passage]')?.textContent).toBe(cited);
    expect(panel.querySelector('pre')?.textContent).toBe(cited + outside);
    expect(panel).toHaveAccessibleDescription(note + ' The bar on the left shows the retrieved passage.');
    expect(panel).toHaveFocus();
    expect(scroll).toHaveBeenCalledExactlyOnceWith(marks[0] ?? 'match-note');
  } finally { Element.prototype.scrollIntoView = original; }
});

it('finds folded text, then the same words as the search highlighting', async () => {
  const {authorize} = await setup();
  authorize().mockResolvedValueOnce(Response.json(page(text + ' CNN–LSTM modèle payment')));
  openResult();
  await screen.findByLabelText('Extracted plain text');
  const find = (value:string) => fireEvent.change(screen.getByLabelText('Find in passage'),{target:{value}});
  for (const value of ['cnn-lstm', 'MODELE', 'payments']) {
    find(value);
    expect(screen.getByText('1 of 1')).toBeVisible();
  }
  find('voiture');
  expect(screen.getByText('No matches')).toBeVisible();
});
