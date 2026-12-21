import { test,expect,type Page } from '@playwright/test';
import { readFileSync, readdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../..',import.meta.url));
type Account = {email:string;password:string;user_id:string};
const fixture: Account & {secondary:Account} = JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`,'utf8'));
function control(action: string,workspace?: string) { execFileSync(`${root}/.venv/bin/python`,['scripts/workspace_browser_control.py',action,...(workspace?['--workspace',workspace]:[])],{cwd:root,stdio:'pipe'}); }
async function login(page: Page,account: Account = fixture) {
  await page.goto('/');await page.getByLabel('Email address').fill(account.email);await page.getByLabel('Password',{exact:true}).fill(account.password);
  await page.getByRole('button',{name:'Sign in',exact:true}).click();await expect(page.getByRole('heading',{name:'Workspaces',exact:true})).toBeVisible();
}
async function create(page: Page,name='Document workspace') {
  await page.getByRole('button',{name:'Create workspace',exact:true}).click();await page.getByLabel('Workspace name',{exact:true}).fill(name);
  await page.getByRole('button',{name:'Create and select workspace'}).click();await expect(page.getByRole('heading',{name,exact:true})).toBeVisible();
  await expect(page.getByText('No accessible documents yet.')).toBeVisible();
  return (await page.evaluate(()=>new URLSearchParams(location.hash.slice(1)).get('workspace')))!;
}
async function upload(page: Page,name: string,body: Buffer) {
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles({name,mimeType:name.endsWith('.md')?'text/markdown':'text/plain',buffer:body});
  await page.getByRole('button',{name:'Upload original',exact:true}).click();await expect(page.getByText(name,{exact:true})).toBeVisible();
}
test.beforeEach(()=>control('reset'));

test('real TXT/Markdown originals preserve bytes, download as safe attachment, delete and refresh',async({page,context,browser})=>{
  const errors: string[]=[];page.on('pageerror',error=>errors.push(error.name));
  await login(page);const wid=await create(page);
  const bytes=Buffer.from('\ufeffOriginal Français\r\n<script>window.documentCanary=1</script>\n','utf8');
  await upload(page,'notes.txt',bytes);
  const base=`/api/v1/workspaces/${wid}/documents`;
  const list=await (await context.request.get(base)).json();expect(list.items.length).toBe(1);const doc=list.items[0];
  expect(doc.sha256).toBe(createHash('sha256').update(bytes).digest('hex'));expect(doc.byte_size).toBe(bytes.length);
  const anonymous = await browser.newContext();
  try {
    const key = readdirSync(`${root}/.cache/p2.1/browser-storage/objects`).find(name=>/^[a-f0-9]{32}$/.test(name));
    expect(Boolean(key)).toBe(true);
    const rawPath = `/@fs${root}/.cache/p2.1/browser-storage/objects/${key}`;
    for (const suffix of ['', '?raw', '?url']) {
      const denied = await anonymous.request.get('http://127.0.0.1:15173'+rawPath+suffix);
      expect(denied.status()).toBe(403);
      expect(await denied.text()).not.toContain('Original Français');
    }
    expect((await anonymous.request.get('http://127.0.0.1:15173'+base)).status()).toBe(401);
  } finally { await anonymous.close(); }

  expect((await context.request.get(`${base}/${doc.id}`)).status()).toBe(200);
  const source=await context.request.get(`${base}/${doc.id}/versions/${doc.version_id}/source`);
  expect(source.headers()['content-disposition']).toContain('attachment;');expect(source.headers()['x-content-type-options']).toBe('nosniff');expect(source.headers()['cache-control']).toBe('no-store');expect(await source.body()).toEqual(bytes);
  await page.getByLabel('Actions for notes.txt').click();
  const downloaded=page.waitForEvent('download');await page.getByRole('button',{name:'Download original notes.txt'}).click();const download=await downloaded;
  expect(download.suggestedFilename()).toBe('notes.txt');expect(readFileSync((await download.path())!)).toEqual(bytes);
  expect(await page.evaluate(()=>('documentCanary' in window))).toBe(false);
  await page.reload();await expect(page.getByText('notes.txt',{exact:true})).toBeVisible();
  await upload(page,'readme.md',Buffer.from('# Markdown original\n<img src=x onerror="window.documentCanary=2">'));
  expect(await page.evaluate(()=>('documentCanary' in window))).toBe(false);
  await page.setViewportSize({width:390,height:844});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:`${root}/.cache/p2.1/documents.png`,fullPage:true});
  await page.getByLabel('Actions for notes.txt').click();
  await page.getByRole('button',{name:'Delete notes.txt'}).click();await expect(page.getByRole('group',{name:'Confirm document deletion'})).toBeVisible();
  await page.getByRole('button',{name:'Confirm deletion'}).click();await expect(page.getByText('notes.txt',{exact:true})).toHaveCount(0);
  await expect(page.getByText('readme.md',{exact:true})).toBeVisible();
  expect((await context.request.get(`${base}/${doc.id}`)).status()).toBe(404);expect((await context.request.get(`${base}/${doc.id}/versions/${doc.version_id}/source`)).status()).toBe(404);
  await page.reload();await expect(page.getByText('readme.md',{exact:true})).toBeVisible();await expect(page.getByText('notes.txt',{exact:true})).toHaveCount(0);
  expect(await page.evaluate(()=>[localStorage.length,sessionStorage.length])).toEqual([0,0]);expect(page.url()).not.toContain('notes');expect(errors).toEqual([]);
});

test('foreign user denied document APIs, member read only, revocation and workspace switching conceal names',async({page,browser,context})=>{
  await login(page);const wid=await create(page);await upload(page,'private-source.txt',Buffer.from('Workspace private canary'));
  const base=`/api/v1/workspaces/${wid}/documents`;const doc=(await(await context.request.get(base)).json()).items[0];
  const foreign=await browser.newContext();const b=await foreign.newPage();
  try {
    await login(b,fixture.secondary);
    for(const path of [base,`${base}/${doc.id}`,`${base}/${doc.id}/versions/${doc.version_id}/source`]) {
      const result=await foreign.request.get('http://127.0.0.1:15173'+path);expect(result.status()).toBe(404);expect(await result.text()).not.toContain('private-source');
    }
    control('grant-secondary',wid);await b.evaluate(()=>window.dispatchEvent(new Event('focus')));
    await expect(b.getByText('private-source.txt',{exact:true})).toBeVisible();await b.getByRole('button', { name: 'Documents', exact: true }).click();await b.getByLabel('Actions for private-source.txt').click();expect(await b.getByLabel('Choose a document').count()).toBe(0);expect(await b.getByRole('button',{name:'Delete private-source.txt'}).count()).toBe(0);
    control('revoke-secondary',wid);await b.evaluate(()=>window.dispatchEvent(new Event('focus')));
    await expect(b.getByText('private-source.txt',{exact:true})).toHaveCount(0);expect((await foreign.request.get('http://127.0.0.1:15173'+base)).status()).toBe(404);
    await page.getByRole('button', { name: 'Choose workspace', exact: true }).click();
    await create(page,'Another workspace');await expect(page.getByText('private-source.txt',{exact:true})).toHaveCount(0);
    await page.getByRole('button', { name: 'Choose workspace', exact: true }).click();
    await page.getByRole('button',{name:'Select workspace Document workspace'}).click();await expect(page.getByText('private-source.txt',{exact:true})).toBeVisible();
    await page.getByRole('button', { name: 'Account' }).click();
    await page.getByRole('button',{name:'Sign out',exact:true}).click();await expect(page.getByText('private-source.txt',{exact:true})).toHaveCount(0);
  } finally {await foreign.close();}
});

test('lost real committed upload response retains key over reload and explicit same-file retry',async({page,context})=>{
  await login(page);const wid=await create(page);const base=`/api/v1/workspaces/${wid}/documents`;
  const keys:string[]=[];let committed=false;
  await page.route('**/documents',async route=>{
    if(route.request().method()!=='POST'){await route.continue();return;}
    keys.push(route.request().headers()['idempotency-key']);
    if(keys.length===1){const response=await route.fetch();expect(response.status()).toBe(201);committed=true;await route.abort('failed');}
    else await route.continue();
  });
  const file={name:'recover.txt',mimeType:'text/plain',buffer:Buffer.from('Exact original for safe replay')};
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles(file);await page.getByRole('button',{name:'Upload original',exact:true}).click();
  await expect.poll(()=>committed).toBe(true);await expect(page.getByText(/Upload could not be confirmed/)).toBeVisible();expect(keys.length).toBe(1);
  await page.reload();await expect(page.getByText(/Re-select the original file/)).toBeVisible();await page.getByRole('button', { name: 'Upload document', exact: true }).click();await expect(page.getByRole('button',{name:'Retry original upload'})).toBeDisabled();
  expect(keys.length).toBe(1);await page.getByLabel('Choose a document').setInputFiles(file);await page.getByRole('button',{name:'Retry original upload'}).click();
  await expect(page.getByRole('heading',{name:'Review the previous document request'})).toHaveCount(0);await expect(page.getByText('recover.txt',{exact:true})).toBeVisible();
  expect(keys.length).toBe(2);expect(keys[0]).toBe(keys[1]);expect((await(await context.request.get(base)).json()).items).toHaveLength(1);
});

test('invalid text rejected and lost committed deletion explicitly retries the original target',async({page,context})=>{
  await login(page);const wid=await create(page);const base=`/api/v1/workspaces/${wid}/documents`;
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await page.getByLabel('Choose a document').setInputFiles({name:'invalid.txt',mimeType:'text/plain',buffer:Buffer.from([0xff,0,1])});await page.getByRole('button',{name:'Upload original',exact:true}).click();
  await expect(page.getByText(/File rejected/)).toBeVisible();expect((await(await context.request.get(base)).json()).items).toHaveLength(0);
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await page.getByText('Finish reviewing this request',{exact:true}).click();await page.getByLabel('I have reviewed the outcome').check();await page.getByRole('button',{name:'Clear reviewed request'}).click();
  await upload(page,'delete.txt',Buffer.from('Delete once safely'));
  const keys:string[]=[];await page.route('**/documents/*',async route=>{
    if(route.request().method()!=='DELETE'){await route.continue();return;}
    keys.push(route.request().headers()['idempotency-key']);if(keys.length===1){expect((await route.fetch()).status()).toBe(202);await route.abort('failed');}else await route.continue();
  });
  await page.getByLabel('Actions for delete.txt').click();
  await page.getByRole('button',{name:'Delete delete.txt'}).click();await page.getByRole('button',{name:'Confirm deletion'}).click();
  await expect(page.getByText(/Deletion could not be confirmed/)).toBeVisible();await expect(page.getByText('delete.txt',{exact:true})).toHaveCount(0);
  await page.reload();await expect(page.getByRole('button',{name:'Retry same deletion'})).toBeVisible();expect(keys.length).toBe(1);
  await page.getByRole('button',{name:'Retry same deletion'}).click();await expect(page.getByText('No accessible documents yet.')).toBeVisible();
  await expect(page.getByRole('heading',{name:'Review the previous document request'})).toHaveCount(0);expect(keys[0]).toBe(keys[1]);expect(keys.length).toBe(2);
});
