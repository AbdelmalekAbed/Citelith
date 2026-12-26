import { expect, test, type Page } from '@playwright/test';
import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const account = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`, 'utf8'));
const database = JSON.parse(readFileSync(`${root}/.cache/p1.2a/test-database.json`, 'utf8')).database;
if (database !== account.database || !/^evidoc_test_[0-9a-f]{12}$/.test(database)) {
  throw new Error('Recorded browser database is required');
}

function runWorker(): ChildProcess {
  return spawn(`${root}/.venv/bin/python`, [
    '-m', 'evidoc.embeddings.worker', '--python',
    process.env.EVIDOC_MODEL_PYTHON ?? '.cache/p2.3b/runtime/bin/python',
    '--model-dir', process.env.EVIDOC_MODEL_DIR ?? '.cache/p2.3b/models/e5-small',
  ], {
    cwd: root, stdio: 'ignore',
    env: { ...process.env, EVIDOC_ENVIRONMENT: 'test', EVIDOC_DB_NAME: database },
  });
}

async function stop(worker: ChildProcess, sig: NodeJS.Signals = 'SIGTERM') {
  if (worker.exitCode !== null || worker.signalCode !== null) return;
  const exited = once(worker, 'exit');
  worker.kill(sig);
  const deadline = setTimeout(() => worker.kill('SIGKILL'), 6000);
  try { await exited; } finally { clearTimeout(deadline); }
}

function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

async function uploadAndIndex(page: Page, name: string, content: string | Buffer, mimeType = 'text/plain') {
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles({
    name, mimeType, buffer: Buffer.from(content),
  });
  await button(page, 'Upload original').click();
  await button(page, 'Inspect text ' + name).click();
  await button(page, 'Extract text').click();
  await button(page, 'Index document').click();
  await expect(button(page, 'Generate embeddings')).toBeEnabled();
}

async function publish(page: Page, name: string, content: string | Buffer, mime?: string) {
  await uploadAndIndex(page, name, content, mime);
  if (name === 'Schedule.md') await audit(page,'next-action',[390,1440]);
  await button(page, 'Generate embeddings').click();
  await expect(page.getByText('Embedding job completed.')).toBeVisible({timeout: 15000});
}

const widths = [320, 390, 640, 768, 800, 801, 860, 861, 1024, 1280, 1440, 1920];

async function audit(page: Page, state: string, sizes = widths) {
  const directory = process.env.EVIDOC_REVIEW_SCREENSHOTS;
  for (const width of sizes) {
    await page.setViewportSize({ width, height: width === 640 ? 400 : 844 });
    await page.evaluate(() => window.scrollTo(0, 0));
    const overflow = await page.evaluate(() => {
      const outside = Array.from(document.querySelectorAll('button, input, select, summary, pre, h1, h2, h3'))
        .filter(el => {
          const box = el.getBoundingClientRect();
          return box.width && (box.left < -1 || box.right > innerWidth + 1);
        }).map(el => el.tagName);
      if (document.documentElement.scrollWidth > innerWidth) outside.push('page');
      for (const select of document.querySelectorAll('select')) {
        if (!select.clientWidth) continue;
        const context = document.createElement('canvas').getContext('2d')!;
        const style = getComputedStyle(select);
        context.font = style.font;
        const space = select.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - 20;
        if (Array.from(select.options).some(option => context.measureText(option.text).width > space)) {
          outside.push('clipped option');
        }
      }
      return outside;
    });
    expect.soft(overflow, state + ' ' + width).toEqual([]);
    if (state === 'overview') {
      await expect(button(page, width <= 860 ? 'Open navigation' : 'Collapse sidebar')).toBeVisible();
      await expect(button(page, width <= 860 ? 'Collapse sidebar' : 'Open navigation')).toBeHidden();
    }
    if (state === 'library') {
      const menu = await page.getByRole('button',{name:/^Delete /}).boundingBox();
      const next = await page.locator('tbody tr').nth(1).boundingBox();
      expect(menu!.y + menu!.height).toBeLessThanOrEqual(next!.y);
    }
    if (state === 'comparison') {
      const cards = await page.locator('ol[aria-label="Compared passages"] > li').all();
      const [a,b] = await Promise.all(cards.map(card => card.boundingBox()));
      expect(b!.y === a!.y).toBe(width > 800);
    }
    if (directory && state !== 'account' && [320,390,861,1440,1920].includes(width)) {
      await page.screenshot({path: directory + '/' + state + '-' + width + '.png', fullPage: true});
    }
  }
}

test('responsive workspace, preparation and verified evidence', async ({page}) => {
  test.setTimeout(150000);
  // Keep stress fixtures as the default. The optional review run uses readable names.
  const review = process.env.EVIDOC_REVIEW_DATA === 'harbor';
  execFileSync(root + '/.venv/bin/python', ['scripts/workspace_browser_control.py', 'reset'], {cwd:root, stdio:'pipe'});
  await page.emulateMedia({ reducedMotion:'reduce' });
  await page.goto('/');
  await expect(page.getByLabel('Email address')).toBeVisible();
  await audit(page,'login');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password', {exact:true}).fill(account.password);
  await button(page,'Sign in').click();
  await expect(button(page,'Create workspace')).toBeEnabled();
  await button(page,'Create workspace').press('Enter');
  await button(page,'Cancel creation').press('Enter');
  await expect(button(page,'Create workspace')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByLabel('Workspace name',{exact:true})).toBeFocused();
  await page.getByLabel('Workspace name', {exact:true}).fill(review ? 'Northwind Harbor Operations' : 'Northwind ' + 'Engineering'.repeat(10));
  await audit(page,'creation');
  await button(page,'Create and select workspace').click();
  await expect(page.getByText('No accessible documents yet.')).toBeVisible();
  await audit(page,'overview');
  const key = (key: string) => page.keyboard.press(key);
  await button(page,'Account').press('Enter');
  await key('Tab');
  await expect(button(page,'Sign out')).toBeFocused();
  await audit(page,'account');
  await key('Escape');
  await expect(button(page,'Account')).toBeFocused();
  await page.setViewportSize({width:320,height:844});
  await button(page,'Open navigation').press('Enter');
  await expect(button(page,'Close navigation')).toBeFocused();
  await key('Shift+Tab');
  await expect(button(page,'Evidence Discovery')).toBeFocused();
  await key('Tab');
  await expect(button(page,'Close navigation')).toBeFocused();
  await audit(page,'drawer',widths.filter(width => width <= 860));
  await key('Tab');
  await expect(button(page,'Workspaces')).toBeFocused();
  await key('Escape');
  await expect(button(page,'Open navigation')).toBeFocused();
  await button(page,'Open navigation').press('Enter');
  await page.mouse.click(page.viewportSize()!.width - 10, 150);
  await expect(button(page,'Open navigation')).toBeFocused();
  await button(page,'Open navigation').press('Enter');
  await page.setViewportSize({width:861,height:844});
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(button(page,'Overview')).toBeFocused();
  await button(page,'Upload document').press('Enter');
  await expect(page.getByLabel('Choose a document')).toBeFocused();
  await expect(button(page,'Upload original')).toBeDisabled();
  await key('Tab');
  await expect(button(page,'Cancel')).toBeFocused();
  await key('Tab');
  await expect(page.getByLabel('Choose a document')).toBeFocused();
  await key('Shift+Tab');
  await expect(button(page,'Cancel')).toBeFocused();
  await key('Shift+Tab');
  await expect(page.getByLabel('Choose a document')).toBeFocused();
  const name = review ? 'Harbor inspection checklist.txt' : 'Quarterly' + 'Inspection'.repeat(10) + '.txt';
  await page.getByLabel('Choose a document').setInputFiles({name, mimeType:'text/plain', buffer:Buffer.from('Fictional inspection plan')});
  await audit(page,'upload');
  await page.getByLabel('Choose a document').setInputFiles({name:'empty.txt',mimeType:'text/plain',buffer:Buffer.alloc(0)});
  await expect(button(page,'Upload original')).toBeDisabled();
  await expect(page.getByLabel('Choose a document')).toHaveAccessibleDescription(/non-empty/);
  await audit(page,'error');
  await key('Escape');
  await expect(button(page,'Upload document')).toBeFocused();
  const worker = runWorker();
  try {
    await publish(page,name, review ?
      'Harbor inspections take place every Friday at 08:00 and cover the east pier, the west pier, the ferry landing, the fuel berth, the service yard, ' +
      'the pump house, the crane track, the mooring rings, the fire hydrants, the life buoys, the ladders, the gangways, the emergency lighting, the ' +
      'drainage channels, the storage sheds, the electrical cabinets, the radio mast, the weather station, the visitor entrance, the bicycle shelter, ' +
      'the waiting room, the ticket machines, the lost property office, the first aid post, the workshop, the paint store, the rope store, the slipway, ' +
      'the fish market, the ice plant, the customs post and the car park behind the port office.\n' +
      'The shift lead meets the crew at the east gate before the first ferry arrives.\n' +
      'Check the pump log against the meter reading and record the berth number on form NH-2026-014. Verify the emergency lighting at each landing.\n' +
      'Send photographs of any damage to the port office by noon. Keep a copy of the signed inspection sheet in the dispatch binder for the next shift.' :
      // One sentence above 600 characters, so that its card needs Show more.
      'Harbor inspections take place every Friday under the references' + (' ' + 'ABC'.repeat(65)).repeat(3) +
      '\nInspectors review the pump log before departure. Report any damage to the port office. '.repeat(4));
    await publish(page,'Schedule.md', review ?
      'The harbor inspection team submits a report on Monday. The report covers the previous Friday’s checks for the east pier, the ferry landing and the service yard.\n' +
      'Include the name of the supervisor, the time each gate was opened and the reference for every repair request.\n' +
      'If Monday is a public holiday, send the report by noon on the next working day. The port office confirms receipt before the afternoon shift.' :
      'The harbor inspection team submits a report on Monday. Verify gate access and record the berth number. '.repeat(5),'text/markdown');
    await audit(page,'preparation');
    await button(page,'Close panel').click();
    await expect(button(page,'Inspect text Schedule.md')).toBeFocused();
    await button(page,'Overview').click();
    await audit(page,'recent');
    await button(page,'Documents').click();
    const filename = page.getByRole('searchbox');
    await page.setViewportSize({width:390,height:844});
    await expect(filename).toBeVisible();
    await button(page,'Show filters (0)').press('Enter');
    await page.getByLabel('Format',{exact:true}).selectOption('MD');
    await audit(page,'filters-open',[320,390]);
    await button(page,'Hide filters (1)').press('Enter');
    await expect(page.getByLabel('Format',{exact:true})).toBeHidden();
    await expect(page.locator('tbody tr')).toHaveCount(1);
    await audit(page,'filtered',[320,390,1440]);
    await expect(button(page,'Show filters (1)')).toBeHidden();
    await expect(page.getByLabel('Format',{exact:true})).toHaveValue('MD');
    await filename.fill('no such file');
    await audit(page,'empty');
    await button(page,'Clear filters').press('Enter');
    await expect(filename).toBeFocused();
    const actions = page.locator('tbody tr').first().getByLabel(/^Actions for /);
    await actions.press('Enter');
    await key('Tab');
    await expect(page.getByRole('button',{name:/^Download original /})).toBeFocused();
    await audit(page,'library');
    await key('Escape');
    await expect(actions).toBeFocused();
    await key('Enter');
    await page.getByRole('button',{name:/^Delete /}).press('Enter');
    await button(page,'Cancel deletion').press('Enter');
    await expect(actions).toBeFocused();
    await button(page,'Search').click();
    await expect(page.getByRole('region',{name:'Workspace search'})).toBeFocused();
    await key('Tab');
    const lexical = page.getByRole('radio',{name:'Lexical'});
    await expect(lexical).toBeFocused();
    await expect(lexical.locator('..').locator('span')).toHaveCSS('outline-style','solid');
    await key('ArrowRight');
    await expect(page.getByRole('radio',{name:'Semantic'})).toBeChecked();
    await key('ArrowLeft');
    const search = page.getByLabel('Search indexed passages');
    const query = 'harbor inspection harbor inspection harbor inspection';
    await search.fill(query);
    await button(page,'Search passages').click();
    await expect(page.getByText('Ranked lexical passages')).toBeVisible();
    await page.setViewportSize({width:390,height:844});
    await expect(page.getByText(query,{exact:true})).toBeVisible();
    await audit(page,'query',[390,1440]);
    await expect(page.getByText('Submitted query')).toHaveCount(0);
    await search.fill('Inspection'.repeat(25));
    await expect(page.getByText(query,{exact:true})).toHaveCount(0);
    await audit(page,'search');
    await expect(page.getByRole('button',{name:'Search passages'})).toHaveCSS('transition-duration',/^0s(, 0s)*$/);
    // Hold a real response so every viewport sees the pending state.
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route('**/search', async route => {
      const response = await route.fetch();
      await gate;
      await route.fulfill({response});
    }, {times:1});
    await button(page,'Search passages').press('Enter');
    await expect(button(page,'Cancel search')).toBeEnabled();
    try {
      await audit(page,'loading');
      await button(page,'Cancel search').press('Enter');
      await expect(page.getByLabel('Search indexed passages')).toBeFocused();
    } finally { release(); }
    await button(page,'Evidence Discovery').click();
    await page.getByLabel('Question or query').fill('When are harbor inspections due?');
    await button(page,'Find evidence').click();
    for (const rank of [1,2]) await page.getByLabel('Select rank '+rank+' for comparison').press('Space');
    await audit(page,'evidence');
    // Returning to the window checks access again. The question and results must survive it.
    const listed = page.waitForResponse(response => /\/documents$/.test(new URL(response.url()).pathname));
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    expect((await listed).status()).toBe(200);
    await page.waitForTimeout(500);
    await expect(page.getByLabel('Question or query')).toHaveValue('When are harbor inspections due?');
    for (const rank of [1,2]) await expect(page.getByLabel('Select rank '+rank+' for comparison')).toBeChecked();
    const first = page.locator('#workspace-search ol > li').filter({has:page.getByRole('button',{name:/^Show (more|less)$/})}).first();
    const excerpt = first.locator('pre');
    const original = await excerpt.textContent();
    await first.getByRole('button',{name:'Show more'}).press('Enter');
    await expect(first.getByRole('button',{name:'Show less'})).toBeFocused();
    await expect(excerpt).toHaveJSProperty('textContent',original);
    await audit(page,'expanded',[390,1440]);
    await first.getByRole('button',{name:'Show less'}).press('Enter');
    await expect(first.getByRole('checkbox')).toBeChecked();
    await button(page,'Compare selected (2)').press('Enter');
    await expect(page.getByRole('button',{name:/Back to Evidence/})).toBeFocused();
    await audit(page,'comparison');
    await page.setViewportSize({width:390,height:844});
    const cards = page.locator('ol[aria-label="Compared passages"] > li');
    await cards.first().getByRole('button',{name:/Go to 2/}).press('Enter');
    await expect(cards.nth(1)).toBeFocused();
    expect((await cards.nth(1).boundingBox())!.y).toBeGreaterThanOrEqual(64);
    await cards.nth(1).getByRole('button',{name:/Go to 1/}).press('Enter');
    await expect(cards.first()).toBeFocused();
    await page.setViewportSize({width:1440,height:900});
    const provenance = page.getByText('Technical provenance',{exact:true}).first();
    await provenance.press('Enter');
    await expect(page.getByText(/^SHA-256/).first()).toBeVisible();
    await provenance.press('Enter');
    await button(page,'Open source rank 1').press('Enter');
    await expect(page.getByRole('article').locator('mark').first()).toBeVisible();
    await expect(page.getByRole('article')).toBeFocused();
    await expect(page.getByRole('region',{name:'Workspace search'})).toHaveCount(0);
    await audit(page,'reader');
    const find = page.getByLabel('Find in passage');
    const verified = await page.getByRole('article').locator('mark').allTextContents();
    await find.fill('THE');
    await button(page,'Next occurrence').press('Enter');
    await expect(page.getByRole('search')).toContainText('2 of');
    await expect.poll(() => page.evaluate(() => CSS.highlights.get('passage-current')?.size)).toBe(1);
    await audit(page,'find',[320,390,768,1440]);
    expect(await page.getByRole('article').locator('mark').allTextContents()).toEqual(verified);
    await button(page,'Previous occurrence').press('Enter');
    await expect(page.getByRole('search')).toContainText('1 of');
    await button(page,'Clear').press('Enter');
    await expect(find).toBeFocused();
    await find.fill('harbor');
    await key('Escape');
    await expect(button(page,'Open source rank 1')).toBeFocused();
    await button(page,'Open source rank 2').press('Enter');
    await expect(find).toHaveValue('');
    await key('Escape');
    await expect(button(page,'Open source rank 2')).toBeFocused();
    await button(page,'Open source rank 1').press('Enter');
    await expect(page.getByRole('article')).toBeFocused();
    await key('Escape');
    await expect(button(page,'Open source rank 1')).toBeFocused();
    await key('Escape');
    await expect(button(page,'Compare selected (2)')).toBeFocused();
  } finally { await stop(worker); }
});

test('keyboard skip link, credential controls and native zoom probe', async ({page}) => {
  await page.setViewportSize({width:1280,height:800});
  await page.goto('/');
  const email = page.getByLabel('Email address');
  await expect(email).toBeVisible();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link',{name:'Skip to content'})).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await email.focus();
  await page.keyboard.press('Tab');
  await expect(button(page,'Show password')).toBeFocused();
  await page.keyboard.press('Space');
  await expect(button(page,'Hide password')).toHaveAttribute('aria-pressed','true');
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Password',{exact:true})).toBeFocused();
  const initial = await page.evaluate(() => innerWidth);
  for (let i = 0; i < 5; i++) await page.keyboard.press('Control+=');
  const width = await page.evaluate(() => innerWidth);
  console.log('Chrome zoom probe, initial and final CSS widths', initial, width);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('reference transparency, empty upload and controlled extraction and search errors', async ({page}) => {
  const capture = async (name: string, selector: string) => {
    const directory = process.env.EVIDOC_REVIEW_SCREENSHOTS;
    if (!directory) return;
    for (const width of [1440,390]) {
      await page.setViewportSize({width, height:width === 390 ? 844 : 900});
      await page.locator(selector).first().evaluate(el => el.scrollIntoView({block:'center'}));
      await page.screenshot({path:directory + '/' + name + '-' + width + '.png'});
    }
    await page.setViewportSize({width:1440,height:900});
  };
  execFileSync(root + '/.venv/bin/python', ['scripts/workspace_browser_control.py', 'reset'], {cwd:root, stdio:'pipe'});
  await page.goto('/');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password', {exact:true}).fill(account.password);
  await button(page,'Sign in').click();
  await button(page,'Create workspace').click();
  await page.getByLabel('Workspace name',{exact:true}).fill('Atlas Procurement');
  await button(page,'Create and select workspace').click();
  await button(page,'Upload document').click();
  const file = page.getByLabel('Choose a document');
  await file.setInputFiles({name:'empty.txt',mimeType:'text/plain',buffer:Buffer.alloc(0)});
  const empty = 'This file is empty. Choose a non-empty document.';
  await expect(file).toHaveAccessibleDescription(new RegExp(empty));
  await expect(file).toHaveAttribute('aria-invalid','true');
  await expect(page.getByText('Selected file: empty.txt')).toBeVisible();
  await expect(button(page,'Upload original')).toBeDisabled();
  await capture('empty','dialog[open]');
  await file.setInputFiles({name:'Atlas.txt',mimeType:'text/plain',buffer:Buffer.from('Purchase order AP-2025-014. Delivery pending.')});
  await expect(page.getByText(empty)).toHaveCount(0);
  await button(page,'Upload original').click();
  await button(page,'Inspect text Atlas.txt').click();
  const keys:string[] = [];
  await page.route('**/extraction', route => {
    if (route.request().method() !== 'POST') return route.continue();
    keys.push(route.request().headers()['idempotency-key']);
    return keys.length === 1 ? route.fulfill({status:422}) : route.continue();
  });
  await button(page,'Extract text').click();
  await expect(button(page,'Retry same extraction')).toBeEnabled();
  await expect(page.getByText(/The server rejected this extraction request/)).toBeVisible();
  const review = page.getByLabel('I have checked the extraction outcome');
  await expect(review).toBeVisible();
  await expect(button(page,'Clear reviewed extraction')).toBeDisabled();
  await review.check();
  await expect(button(page,'Clear reviewed extraction')).toBeEnabled();
  await review.uncheck();
  await capture('rejection','.text-extraction');
  await button(page,'Retry same extraction').click();
  await button(page,'Index document').click();
  await expect(page.getByText('Document available for lexical search.', {exact:true})).toBeVisible();
  expect(keys).toEqual([expect.any(String),keys[0]]);
  await button(page,'Search').click();
  await page.getByLabel('Search indexed passages').fill('AP-2030-999');
  await button(page,'Search passages').click();
  await expect(button(page,'Open source Atlas.txt')).toBeVisible();
  await expect(page.getByText('No exact reference found in these passages. Related results are shown below.')).toBeVisible();
  await expect(page.getByText('Partial reference match')).toBeVisible();
  await capture('reference','#search-status');
  const limited = 'Too many requests. Please wait before searching again.';
  await page.route('**/search', route => route.fulfill({status:429}));
  await button(page,'Search passages').click();
  await expect(page.locator('#search-status')).toHaveText(limited);
  await capture('search-limit','#search-status');
  await button(page,'Evidence Discovery').click();
  await page.getByLabel('Question or query').fill('Delivery date?');
  await button(page,'Find evidence').click();
  await expect(page.locator('#search-status')).toHaveText(limited);
  await capture('evidence-limit','#search-status');
});
