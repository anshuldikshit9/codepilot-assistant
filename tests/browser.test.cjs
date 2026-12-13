const test = require('node:test');
const assert = require('node:assert/strict');
const markdown = require('../educosys_claude/web/static/markdown.js');
const {Bridge,safePath,read} = require('../educosys_claude/web/static/files.js');

test('Markdown tables render as semantic, scrollable tables with inline formatting',()=>{
  const result=markdown.render('| Feature | Status |\n| --- | --- |\n| **Edits** | `ready` |');
  assert.match(result,/<table><thead><tr><th scope="col">Feature/);
  assert.match(result,/<td><strong>Edits<\/strong><\/td><td><code>ready/);
  assert.match(result,/tabindex="0"/);
});
test('Markdown renders lists, headings, quotes, and fenced code',()=>{
  const result=markdown.render('# Title\n- One\n- Two\n\n1. Step\n\n> Note\n```js\nconst x = 1 < 2;\n```');
  assert.match(result,/<h2>Title<\/h2>/); assert.match(result,/<ul>\s*<li>One/);
  assert.match(result,/<ol>\s*<li>Step/); assert.match(result,/<blockquote>Note/);
  assert.match(result,/1 &lt; 2;/);
});
test('Raw HTML, dangerous links, and attribute injection never become executable markup',()=>{
  const result=markdown.render('<script>alert(1)</script>\n[x](javascript:alert)\n[x](https://example.com/"onclick="bad)\n| A |\n| --- |\n| <img src=x onerror=bad> |');
  assert.doesNotMatch(result,/<script|<img|href="javascript:|"onclick=/);
  assert.match(result,/&lt;script&gt;/); assert.match(result,/&quot;onclick=/);
});
test('Escaped pipes and inline code pipes stay in their own table cells',()=>{
  assert.deepEqual(markdown.cells('| a\\|b | `x|y` |'),['a|b','`x|y`']);
  assert.doesNotMatch(markdown.render('| a | b |\nnot a separator'),/<table/);
});
function file(content,name='app.py') { const blob=new Blob([content]); blob.name=name; return blob; }
function handle(initial) {
  let content=initial, pending, aborted=false, writes=0;
  return {kind:'file',name:'app.py',get content(){return content;},set content(v){content=v;},get writes(){return writes;},get aborted(){return aborted;},
    requestPermission:async()=> 'granted',getFile:async()=>file(content),
    createWritable:async()=>({write:async value=>{pending=new TextDecoder('utf-8',{ignoreBOM:true}).decode(value);},
      close:async()=>{content=pending; writes++;},abort:async()=>{aborted=true;}})};
}
async function connected(h) {const bridge=new Bridge(); await bridge.load([{path:'app.py',handle:h}]); bridge.workspaceId='ws'; return bridge;}
const change={workspace_id:'ws',path:'app.py',before:'value = 1\r\n',after:'value = 2\r\n'};
test('Accepted edit writes exact bytes and updates the baseline',async()=>{
  const h=handle(change.before), bridge=await connected(h);
  await bridge.permission('app.py'); await bridge.save(change);
  assert.equal(h.content,change.after); assert.equal(h.writes,1); assert.equal(bridge.baselines.get('app.py'),change.after);
});
test('External edits cause a conflict with no write',async()=>{
  const h=handle(change.before), bridge=await connected(h); h.content='external work';
  await assert.rejects(bridge.save(change),/Conflict/); assert.equal(h.content,'external work'); assert.equal(h.writes,0);
});
test('Wrong workspace, missing baseline and denied permissions cannot write',async()=>{
  const h=handle(change.before), bridge=await connected(h);
  await assert.rejects(bridge.save({...change,workspace_id:'other'}),/Workspace changed/);
  await assert.rejects(bridge.save({...change,before:'wrong'}),/does not match/);
  h.requestPermission=async()=> 'denied'; await assert.rejects(bridge.permission('app.py'),/not granted/);
  assert.equal(h.writes,0);
});
test('A file changed while opening the write stream is checked again and aborted',async()=>{
  const h=handle(change.before), bridge=await connected(h), open=h.createWritable;
  h.createWritable=async()=>{const stream=await open(); h.content='new external change'; return stream;};
  await assert.rejects(bridge.save(change),/during save/); assert.equal(h.aborted,true); assert.equal(h.writes,0);
});
test('UTF-8 BOM and CRLF are preserved during reading; binary and invalid UTF-8 rejected',async()=>{
  assert.equal(await read(file('\ufeffhello\r\n')),'\ufeffhello\r\n');
  await assert.rejects(read(file('a\0b')),/not a text/);
  await assert.rejects(read(new Blob([new Uint8Array([0xff])])));
});
test('Unsupported, hidden, dependency, and traversal paths rejected',()=>{
  for(const name of ['../a.py','C:/a.py','.env','node_modules/a.js','a\\b.py','CON.txt','a./b.py','/a.py','a.json']) assert.throws(()=>safePath(name));
  assert.deepEqual(safePath('docs/notes.txt'),['docs','notes.txt']);
});
test('Duplicate names and oversized selections are rejected before uploading',async()=>{
  await assert.rejects(new Bridge().load([{path:'a.py',file:file('a')},{path:'A.py',file:file('b')}]),/Duplicate/);
  await assert.rejects(new Bridge().load([{path:'a.py',file:file('x'.repeat(120001))}]),/120 KB/);
});
function directory(entries={}) {
  const missing=()=>Object.assign(new Error('missing'),{name:'NotFoundError'});
  return {kind:'directory',name:'project',entries, requestPermission:async()=> 'granted',
    async *values(){for(const [name,value] of Object.entries(entries)){value.name=name;yield value;}},
    getDirectoryHandle:async(name,{create}={})=>{if(!entries[name] && create) entries[name]=directory(); if(!entries[name]) throw missing(); return entries[name];},
    getFileHandle:async(name,{create}={})=>{if(!entries[name] && create) entries[name]=handle(''); if(!entries[name]) throw missing(); return entries[name];},
    removeEntry:async name=>{delete entries[name];}};
}
test('Folder access creates new nested files and deletes only matching approved files',async()=>{
  const h=handle(change.before), dir=directory({'app.py':h}), bridge=new Bridge();
  await bridge.fromDirectory(dir); bridge.workspaceId='ws';
  await bridge.save({...change,path:'tests/new.py',before:null,after:'assert True\n'});
  assert.equal(dir.entries.tests.entries['new.py'].content,'assert True\n');
  await bridge.save({...change,after:null}); assert.equal(dir.entries['app.py'],undefined);
});
test('Existing unselected file collision cannot be overwritten by a proposed creation',async()=>{
  const dir=directory({'existing.py':handle('user code')}); const bridge=new Bridge(); bridge.directory=dir; bridge.workspaceId='ws';
  await assert.rejects(bridge.save({...change,path:'existing.py',before:null}),/Conflict/);
  assert.equal(dir.entries['existing.py'].content,'user code');
});
test('Selection filters generated directories and accepts normal text files',async()=>{
  const dir=directory({'notes.txt':handle('hello'),'.env':handle('secret'),'node_modules':directory({'x.js':handle('dep')})});
  const files=await new Bridge().fromDirectory(dir); assert.deepEqual(files,[{path:'notes.txt',content:'hello'}]);
});
