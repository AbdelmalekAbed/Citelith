import { test,expect,type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root=fileURLToPath(new URL('../..',import.meta.url));
type Account={email:string;password:string;user_id:string};
const fixture:Account&{secondary:Account}=JSON.parse(readFileSync(`${root}/.cache/p1.2b/browser-identity.json`,'utf8'));
function control(action:string,workspace?:string){execFileSync(`${root}/.venv/bin/python`,['scripts/workspace_browser_control.py',action,...(workspace?['--workspace',workspace]:[])],{cwd:root,stdio:'pipe'});}
async function login(page:Page,account:Account=fixture){await page.goto('/');await page.getByLabel('Email address').fill(account.email);await page.getByLabel('Password',{exact:true}).fill(account.password);await page.getByRole('button',{name:'Sign in',exact:true}).click();await expect(page.getByRole('heading',{name:'Workspaces',exact:true})).toBeVisible();}
async function prepare(page:Page,name='source.md',body='é\r\nB\rC\n<script>window.extractionCanary=1</script>'){
 await login(page);await page.getByRole('button',{name:'Create workspace',exact:true}).click();await page.getByLabel('Workspace name',{exact:true}).fill('Extraction workspace');await page.getByRole('button',{name:'Create and select workspace'}).click();await expect(page.getByText('No accessible documents yet.')).toBeVisible();
 await page.getByRole('button', { name: 'Upload document', exact: true }).click();
 await page.getByLabel('Choose a document').setInputFiles({name,mimeType:'text/markdown',buffer:Buffer.from('\ufeff'+body)});await page.getByRole('button',{name:'Upload original',exact:true}).click();await expect(page.getByText(name,{exact:true})).toBeVisible();
 return (await page.evaluate(()=>new URLSearchParams(location.hash.slice(1)).get('workspace')))!;
}
async function inspect(page:Page,name='source.md'){await page.getByRole('button',{name:'Inspect text '+name}).click();await expect(page.getByRole('heading',{name:'Text extraction',exact:true})).toBeVisible();}
test.beforeEach(()=>control('reset'));

test('explicit TXT/Markdown extraction gives immutable canonical line provenance and deletion conceals preview',async({page,context})=>{
 const wid=await prepare(page);await inspect(page);await expect(page.getByText('Text has not been extracted.')).toBeVisible();
 await page.getByRole('button',{name:'Extract text',exact:true}).click();await expect(page.getByLabel('Extracted plain text')).toContainText('<script>window.extractionCanary=1</script>');
 expect(await page.evaluate(()=>('extractionCanary' in window))).toBe(false);await expect(page.getByLabel('Line 1',{exact:true})).toContainText('é');await expect(page.getByLabel('Line 2',{exact:true})).toContainText('B');
 const doc=(await(await context.request.get(`/api/v1/workspaces/${wid}/documents`)).json()).items[0];const url=`/api/v1/workspaces/${wid}/documents/${doc.id}/versions/${doc.version_id}/extraction`;
 const status=await(await context.request.get(url)).json();expect(status.status).toBe('succeeded');const preview=await(await context.request.get(url+'/preview')).json();expect(preview.lines[1].original_line_byte_start).toBe(7);expect(preview.lines[1].original_line_byte_end).toBe(9);expect(preview.lines[1].preview_start).toBe(2);
 await page.setViewportSize({width:390,height:844});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await page.screenshot({path:`${root}/.cache/p2.2a/extraction.png`,fullPage:true});
 await page.getByLabel('Actions for source.md').click();
 await page.getByRole('button',{name:'Delete source.md'}).click();const deleted=page.waitForResponse(response=>response.request().method()==='DELETE'&&response.url().endsWith('/documents/'+doc.id));await page.getByRole('button',{name:'Confirm deletion'}).click();expect((await deleted).status()).toBe(202);await expect(page.getByLabel('Extracted plain text')).toHaveCount(0);
 expect((await context.request.get(url)).status()).toBe(404);expect((await context.request.get(url+'/preview')).status()).toBe(404);
 expect(await page.evaluate(()=>[localStorage.length,sessionStorage.length])).toEqual([0,0]);expect(page.url()).not.toContain('script');
});

test('foreign source denied, Member preview read-only, revocation and logout remove derived text',async({page,context,browser})=>{
 const wid=await prepare(page,'private.md','Private extracted canary');await inspect(page,'private.md');await page.getByRole('button',{name:'Extract text',exact:true}).click();await expect(page.getByLabel('Extracted plain text')).toContainText('Private extracted canary');
 const doc=(await(await context.request.get(`/api/v1/workspaces/${wid}/documents`)).json()).items[0];const url=`http://127.0.0.1:15173/api/v1/workspaces/${wid}/documents/${doc.id}/versions/${doc.version_id}/extraction`;
 const other=await browser.newContext();const b=await other.newPage();
 try{await login(b,fixture.secondary);expect((await other.request.get(url+'/preview')).status()).toBe(404);expect((await other.request.get(url)).status()).toBe(404);
  await b.goto(`/#account=${fixture.secondary.user_id}&workspace=${wid}`);await expect(b.getByText(/no longer available/)).toBeVisible();
  control('grant-secondary',wid);await b.evaluate(()=>window.dispatchEvent(new Event('focus')));await expect(b.getByText('private.md',{exact:true})).toBeVisible();await b.getByRole('button', { name: 'Documents', exact: true }).click();await inspect(b,'private.md');await expect(b.getByLabel('Extracted plain text')).toContainText('Private extracted canary');expect(await b.getByRole('button',{name:'Extract text',exact:true}).count()).toBe(0);
  const csrf=(await(await other.request.get('http://127.0.0.1:15173/api/v1/auth/csrf')).json()).csrf_token;
  expect((await other.request.post(url,{headers:{Origin:'http://127.0.0.1:15173','X-CSRF-Token':csrf,'Idempotency-Key':'90000000-0000-4000-8000-000000000001'}})).status()).toBe(403);
  control('revoke-secondary',wid);await b.getByRole('button',{name:'Check extraction'}).click();await expect(b.getByText('Private extracted canary',{exact:true})).toHaveCount(0);expect((await other.request.get(url+'/preview')).status()).toBe(404);
  await page.getByRole('button', { name: 'Account' }).click();
  await page.getByRole('button',{name:'Sign out',exact:true}).click();await expect(page.getByText('Private extracted canary',{exact:true})).toHaveCount(0);
 }finally{await other.close();}
});

test('lost committed extraction response survives refresh and same-key retry without another run',async({page,context})=>{
 const wid=await prepare(page,'retry.txt','Deterministic retry source');await inspect(page,'retry.txt');const keys:string[]=[];
 await page.route('**/extraction',async route=>{if(route.request().method()!=='POST'){await route.continue();return;}keys.push(route.request().headers()['idempotency-key']);if(keys.length===1){const result=await route.fetch();expect(result.status()).toBe(201);await route.abort('failed');}else await route.continue();});
 await page.getByRole('button',{name:'Extract text',exact:true}).click();await expect(page.getByText(/Extraction could not be confirmed/)).toBeVisible();expect(keys.length).toBe(1);
 const doc=(await(await context.request.get(`/api/v1/workspaces/${wid}/documents`)).json()).items[0],url=`/api/v1/workspaces/${wid}/documents/${doc.id}/versions/${doc.version_id}/extraction`;
 const initial=await(await context.request.get(url)).json();await page.reload();await expect(page.getByRole('button',{name:'Retry same extraction'})).toBeVisible();expect(keys.length).toBe(1);
 await page.getByRole('button',{name:'Retry same extraction'}).click();await expect(page.getByLabel('Extracted plain text')).toContainText('Deterministic retry source');await expect(page.getByText(/Previous extraction needs confirmation/)).toHaveCount(0);
 const final=await(await context.request.get(url)).json();expect(final.id).toBe(initial.id);expect(final.output_sha).toBe(initial.output_sha);expect(final.attempt).toBe(1);expect(keys.length).toBe(2);expect(keys[0]).toBe(keys[1]);
 expect(await page.evaluate(()=>[localStorage.length,sessionStorage.length])).toEqual([0,0]);
});
