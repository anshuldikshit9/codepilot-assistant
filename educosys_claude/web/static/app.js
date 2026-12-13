const $ = id => document.getElementById(id);
let mode = 'explain', busy = false, state = null, localFiles = null, pendingImport = null;
const delivered = new Map();
function reviewKey(id, path) { return id + ':' + path; }
function notice(message) { $('notice').textContent = message; $('notice').hidden = !message; }
function applyTheme(theme) {
  const selected = theme === 'light' ? 'light' : 'dark';
  document.documentElement.dataset.theme = selected;
  $('theme-toggle').textContent = selected === 'dark' ? 'Light theme' : 'Dark theme';
  $('theme-toggle').setAttribute('aria-label', `Switch to ${selected === 'dark' ? 'light' : 'dark'} theme`);
}
try { applyTheme(localStorage.getItem('codepilot-theme') || 'dark'); }
catch { applyTheme('dark'); }
$('theme-toggle').addEventListener('click', () => {
  const selected = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(selected);
  try { localStorage.setItem('codepilot-theme', selected); } catch {}
});
async function api(path, options = {}) {
  const response = await fetch(path, {credentials: 'same-origin', ...options});
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); }
  catch { throw new Error('The server could not complete that request. Please try again.'); }
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your input and try again.');
  return data;
}
function showError(message) { $('error').textContent = message; $('error').hidden = !message; }
function setMode(value) {
  mode = value;
  $('question').placeholder = value === 'patch' ? 'Describe a change. You will review the diff before it is applied.' : 'Ask about your code...';
  document.querySelectorAll('.modes button').forEach(button => {
    const selected = button.dataset.mode === value;
    button.classList.toggle('active', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
}
function formatAnswer(text) {
  const template = document.createElement('template');
  template.innerHTML = CodePilotMarkdown.render(text);
  return template.content;
}
function addMessage(role, text, citations = [], meta = '') {
  const article = document.createElement('article'); article.className = `message ${role}`;
  const label = document.createElement('div'); label.className = 'message-label'; label.textContent = role === 'user' ? 'YOU' : 'CODEPILOT';
  const body = document.createElement('div'); body.className = 'message-body';
  if (role === 'assistant') body.append(formatAnswer(text)); else body.textContent = text;
  article.append(label, body);
  if (citations.length) {
    const list = document.createElement('div'); list.className = 'citations';
    for (const citation of citations) {
      const button = document.createElement('button'); button.className = 'citation';
      button.textContent = `${citation.source}:${citation.start_line}–${citation.end_line}`;
      button.addEventListener('click', () => showSource(citation.source)); list.append(button);
    }
    article.append(list);
  }
  if (meta) { const note = document.createElement('div'); note.className = 'response-meta'; note.textContent = meta; article.append(note); }
  $('messages').append(article); $('welcome').hidden = true;
  article.scrollIntoView({behavior: 'smooth', block: 'nearest'});
}
async function showSource(path) {
  try {
    const result = await api(`/api/source?path=${encodeURIComponent(path)}`);
    $('source-title').textContent = path;
    $('source-content').textContent = result.content.split('\n').map((line, i) => `${String(i + 1).padStart(3)}  ${line}`).join('\n');
    $('source-panel').hidden = false;
  } catch (error) { showError(error.message); }
}
async function refresh() {
  state = await api('/api/session');
  if (localFiles && localFiles.workspaceId !== state.workspace_id) localFiles = null;
  $('open-repository').hidden = !state.local_edit_enabled;
  $('project').textContent = state.project; $('stats').textContent = `${state.files.length} files · ${state.chunks} code chunks`;
  $('connection').textContent = state.ai_connected ? 'AI connected' : 'Source search available';
  $('source-only').checked = !state.ai_connected;
  $('access-code').hidden = !state.access_code_required;
  $('workspace-kind').textContent = localFiles ? 'Browser files connected - save approved edits locally' : state.workspace_kind === 'local' ? 'Local server folder - edits require approval' : 'Session copy - download edits to keep them';
  renderProposal(state.proposal);
  $('files').replaceChildren();
  for (const file of state.files) {
    const button = document.createElement('button'); button.textContent = `⌑  ${file}`;
    button.title = file; button.addEventListener('click', () => showSource(file)); $('files').append(button);
  }
  filterFiles();
}
$('composer').addEventListener('submit', async event => {
  event.preventDefault(); if (busy) return;
  const question = $('question').value.trim(); if (question.length < 3) return showError('Enter a question with at least three characters.');
  busy = true; $('send').disabled = true; $('progress').hidden = false; showError('');
  addMessage('user', question); $('question').value = '';
  try {
    if (mode === 'patch') {
      if (state.proposal && state.workspace_kind !== 'local' && state.proposal.changes.some(c => c.status === 'accepted' && !delivered.has(reviewKey(state.proposal.id, c.path)))) throw new Error('Save or download the accepted files before requesting another change.');
      const data = await api('/api/changes', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question, mode, source_only:$('source-only').checked, access_code:$('access-code').value})});
      addMessage('assistant', data.proposal.summary, [], `Proposal ready · ${(data.latency_ms / 1000).toFixed(1)}s · ${data.context_files.length} complete files read · No files changed`);
      state.proposal = data.proposal;
      $('source-panel').hidden = true;
      renderProposal(data.proposal);
    } else {
    const data = await api('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question, mode, source_only:$('source-only').checked, access_code:$('access-code').value})});
    addMessage('assistant', data.answer, data.citations, data.mode === 'ai' ? `AI response · ${(data.latency_ms / 1000).toFixed(1)}s · Check the cited source` : 'Source search · No AI answer generated');
    }
  } catch(error) { showError(error.message); $('question').value = question; }
  finally { busy = false; $('send').disabled = false; $('progress').hidden = true; $('question').focus(); }
});
document.querySelectorAll('.modes button').forEach(button => button.addEventListener('click', () => setMode(button.dataset.mode)));
document.querySelectorAll('[data-question]').forEach(button => button.addEventListener('click', () => {setMode(button.dataset.mode || 'explain'); $('question').value = button.dataset.question; $('question').focus();}));
$('question').addEventListener('keydown', event => {if(event.key === 'Enter' && !event.shiftKey){event.preventDefault(); $('composer').requestSubmit();}});
$('close-source').addEventListener('click', () => {$('source-panel').hidden = true;});
async function resetConversation() {
  if(busy || !canReplaceWorkspace()) return;
  busy = true;
  try { await api('/api/reset', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); $('messages').replaceChildren(); $('welcome').hidden = false; $('source-panel').hidden = true; showError(''); await refresh(); }
  catch(error) {showError(error.message);}
  finally {busy = false;}
}
$('reset').addEventListener('click', resetConversation);
$('reset-mobile').addEventListener('click', resetConversation);
$('archive').addEventListener('change', async event => {
  const file = event.target.files[0]; if(!file || busy || !canReplaceWorkspace()) {event.target.value = ''; return;}
  if(file.size > 2 * 1024 * 1024) return showError('Choose a ZIP smaller than 2 MB.');
  const body = new FormData(); body.append('file', file);
  busy = true; $('send').disabled = true; showError('');
  try {await api('/api/upload',{method:'POST',body}); $('messages').replaceChildren(); $('welcome').hidden = true; $('source-panel').hidden = true; await refresh(); addMessage('assistant', `Your project is ready: ${state.files.length} files and ${state.chunks} code chunks. Ask about a function, file, or feature.`);}
  catch(error){showError(error.message);}
  finally{busy = false; $('send').disabled = false; event.target.value = '';}
});
refresh().then(() => {for(const message of state.history) addMessage(message.role, message.content);}).catch(error => showError(error.message));

function filterFiles() {
  const query = $('file-filter').value.toLowerCase();
  for (const button of $('files').children) button.hidden = !button.title.toLowerCase().includes(query);
}
$('file-filter').addEventListener('input', filterFiles);
function renderProposal(proposal) {
  $('review-panel').hidden = !proposal;
  $('change-files').replaceChildren();
  if (!proposal) return;
  const pending = proposal.changes.filter(c => c.status === 'pending').length;
  $('review-count').textContent = `${pending} pending / ${proposal.changes.length} files`;
  $('review-summary').replaceChildren(formatAnswer(proposal.summary));
  if (!localFiles && state.workspace_kind !== 'local' && proposal.changes.some(c=>c.status==='accepted')) notice('Accepted files are stored in this session. Download them to keep them. Browser folder connections must be reselected after a page reload.');
  $('review-destination').textContent = state.workspace_kind === 'local'
    ? 'Accept writes this file to your selected repository.'
    : localFiles ? 'Accept approves the edit. Then Save to laptop checks for conflicts and writes it.' : 'Accept updates this session. Download each accepted file or export current source.';
  for (const change of proposal.changes) {
    const card = document.createElement('details'); card.className = 'change-card'; card.open = change.status === 'pending' || (change.status === 'accepted' && !delivered.has(reviewKey(proposal.id,change.path)));
    const heading = document.createElement('summary');
    heading.textContent = `${change.path}  +${change.additions} −${change.deletions}`;
    const status = document.createElement('span'); status.className = `change-status ${change.status}`;
    status.textContent = `${change.kind} · ${change.status}`;
    const diff = document.createElement('pre'); diff.className = 'diff';
    for (const line of change.diff.split('\n')) {
      const row = document.createElement('div'); row.textContent = line || ' ';
      row.className = line.startsWith('@@') ? 'diff-hunk' : line.startsWith('+') && !line.startsWith('+++') ? 'diff-add' : line.startsWith('-') && !line.startsWith('---') ? 'diff-remove' : '';
      diff.append(row);
    }
    card.append(heading, status, diff);
    if (change.status === 'pending') {
      const actions = document.createElement('div'); actions.className = 'change-actions';
      for (const decision of ['reject', 'accept']) {
        const button = document.createElement('button'); button.type = 'button';
        button.className = decision; button.textContent = decision === 'accept' ? 'Accept file' : 'Reject file';
        button.setAttribute('aria-label', `${decision} changes to ${change.path}`);
        button.addEventListener('click', async () => {
          if (busy) return;
          busy = true; $('send').disabled = true; showError('');
          actions.querySelectorAll('button').forEach(b => b.disabled = true);
          try {
            await api('/api/changes/decision', {method:'POST', headers:{'Content-Type':'application/json'},
              body:JSON.stringify({proposal_id:proposal.id, path:change.path, decision})});
            await refresh();
          } catch (error) { showError(error.message); actions.querySelectorAll('button').forEach(b => b.disabled = false); }
          finally { busy = false; $('send').disabled = false; }
        });
        actions.append(button);
      }
      card.append(actions);
    }
    if (change.status === 'accepted' && state.workspace_kind !== 'local') addSaveActions(card, proposal, change);
    $('change-files').append(card);
  }
}
$('open-repository').addEventListener('click', () => {
  if (busy || !state || !canReplaceWorkspace()) return;
  $('repository-error').textContent = '';
  $('repository-path').disabled = !state.local_edit_enabled;
  $('connect-repository').disabled = !state.local_edit_enabled;
  $('local-help').textContent = state.local_edit_enabled
    ? 'Accepted edits are written to this folder. Source files may be sent to Groq. Hidden files, configuration, and dependency folders are excluded. Opening a folder replaces this session and its pending review.'
    : 'This server has local editing disabled. Run scripts/start_local.py on your computer to enable it. Here, use Open a project ZIP, review changes, then download the updated source.';
  $('repository-dialog').showModal();
});
$('cancel-repository').addEventListener('click', () => $('repository-dialog').close());
$('repository-form').addEventListener('submit', async event => {
  event.preventDefault(); if (busy) return;
  busy = true; $('connect-repository').disabled = true; $('send').disabled = true;
  $('repository-error').textContent = '';
  try {
    await api('/api/repository', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({path:$('repository-path').value.trim()})});
    $('messages').replaceChildren(); $('welcome').hidden = false; $('source-panel').hidden = true;
    await refresh(); $('repository-dialog').close(); showError('');
  } catch (error) { $('repository-error').textContent = error.message; }
  finally { busy = false; $('connect-repository').disabled = false; $('send').disabled = false; }
});

function canReplaceWorkspace() {
  if (!state?.proposal) return true;
  const unfinished = state.proposal.changes.some(c => c.status === 'pending' ||
    (c.status === 'accepted' && state.workspace_kind !== 'local' && !delivered.has(reviewKey(state.proposal.id,c.path))));
  return !unfinished || window.confirm('This replaces your pending review and any edits not yet saved or downloaded. Continue?');
}
function download(content, filename, type='text/plain;charset=utf-8') {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const link = document.createElement('a'); link.href=url; link.download=filename;
  document.body.append(link); link.click(); link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
}
async function approvedFile(proposal, change) {
  return api('/api/changes/file?'+new URLSearchParams({workspace_id:state.workspace_id,proposal_id:proposal.id,path:change.path}));
}
function addSaveActions(card, proposal, change) {
  const actions=document.createElement('div'); actions.className='change-actions save-actions';
  const key=reviewKey(proposal.id,change.path);
  if(delivered.has(key)) {
    const label=document.createElement('span'); label.className='save-result'; label.textContent=delivered.get(key); actions.append(label);
  }
  if(localFiles?.canSave(change.path,change.kind==='delete') && !delivered.has(key)) {
    const save=document.createElement('button'); save.type='button'; save.className='accept';
    save.textContent=change.kind==='delete'?'Delete from laptop':'Save to laptop';
    save.addEventListener('click',async()=>{
      if(busy) return;
      busy=true; save.disabled=true; $('send').disabled=true; showError('');
      try {
        await localFiles.permission(change.path);
        const data=await approvedFile(proposal,change);
        await localFiles.save(data);
        delivered.set(key,'Saved to laptop'); notice(change.path+(change.kind==='delete'?' deleted from your selected folder.':' saved to your laptop.'));
        renderProposal(state.proposal);
      } catch(error) { showError(error.message); save.disabled=false; }
      finally {busy=false; $('send').disabled=false;}
    });
    actions.append(save);
  }
  const get=document.createElement('button'); get.type='button';
  get.textContent=change.kind==='delete'?'Download deletion patch':'Download file';
  get.addEventListener('click',async()=>{
    if(busy) return; busy=true; get.disabled=true; showError('');
    try {
      const data=await approvedFile(proposal,change);
      if(data.after===null) {
        download(change.diff+'\n',change.path.split('/').pop()+'.delete.patch');
        notice('Deletion patch downloaded. The original file is still on your laptop until you remove it or use folder saving.');
      } else {
        download(data.after,change.path.split('/').pop());
        notice('Download requested. Place the file at '+change.path+' in your project.');
      }
      delivered.set(key,'Download requested'); renderProposal(state.proposal);
    } catch(error) {showError(error.message); get.disabled=false;}
    finally {busy=false;}
  }); actions.append(get);
  if(change.kind!=='create') {
    const backup=document.createElement('button'); backup.type='button'; backup.textContent='Original backup';
    backup.addEventListener('click',async()=>{
      if(busy) return; busy=true; backup.disabled=true;
      try {const data=await approvedFile(proposal,change); download(data.before,change.path.split('/').pop()+'.original');}
      catch(error){showError(error.message);}
      finally {busy=false; backup.disabled=false;}
    }); actions.append(backup);
  }
  card.append(actions);
}
function previewImport(bridge, files, name) {
  pendingImport={bridge,files,name};
  $('import-list').replaceChildren(); $('import-error').textContent='';
  $('import-description').textContent=`${name}: ${files.length} supported files. Only checked files enter the workspace. Opening replaces the current conversation.`;
  for(const file of files) {
    const label=document.createElement('label'); const input=document.createElement('input');
    input.type='checkbox'; input.checked=true; input.value=file.path;
    const text=document.createElement('span'); text.textContent=file.path;
    label.append(input,text); $('import-list').append(label);
  }
  $('import-dialog').showModal();
}
async function chooseFiles(kind) {
  if(busy || !canReplaceWorkspace()) return;
  showError('');
  if(kind==='folder' && !window.showDirectoryPicker) { $('folder-files').click(); return; }
  if(kind==='files' && !window.showOpenFilePicker) { $('plain-files').click(); return; }
  busy=true; $('send').disabled=true;
  try {
    const bridge=new CodePilotFiles.Bridge();
    if(kind==='folder') {
      const directory=await window.showDirectoryPicker({mode:'read'});
      const files=await bridge.fromDirectory(directory);
      previewImport(bridge,files,directory.name);
    } else {
      const handles=await window.showOpenFilePicker({multiple:true});
      const files=await bridge.load(handles.map(handle=>({path:handle.name,handle})));
      previewImport(bridge,files,handles.length===1?handles[0].name:'Selected files');
    }
  } catch(error) { if(error.name!=='AbortError') showError(error.message+' You can also use Upload files.'); }
  finally {busy=false; $('send').disabled=false;}
}
$('open-folder').addEventListener('click',()=>chooseFiles('folder'));
$('open-files').addEventListener('click',()=>chooseFiles('files'));
for(const id of ['plain-files','folder-files']) {
  $(id).addEventListener('change',async event=>{
    if(busy || !event.target.files.length || !canReplaceWorkspace()) {event.target.value=''; return;}
    busy=true; $('send').disabled=true;
    try {
      const bridge=new CodePilotFiles.Bridge();
      const selected=Array.from(event.target.files);
      const files=await bridge.load(selected.map(file=>({file,path:file.webkitRelativePath ? file.webkitRelativePath.split('/').slice(1).join('/') : file.name})));
      previewImport(bridge,files,id==='folder-files'?selected[0].webkitRelativePath.split('/')[0]:'Uploaded files');
    } catch(error) {showError(error.message);}
    finally {busy=false; $('send').disabled=false; event.target.value='';}
  });
}
$('select-all-files').addEventListener('click',()=>{for(const item of $('import-list').querySelectorAll('input')) item.checked=true;});
$('select-no-files').addEventListener('click',()=>{for(const item of $('import-list').querySelectorAll('input')) item.checked=false;});
$('cancel-import').addEventListener('click',()=>{$('import-dialog').close(); pendingImport=null;});
$('import-form').addEventListener('submit',async event=>{
  event.preventDefault(); if(busy || !pendingImport) return;
  const selected=new Set(Array.from($('import-list').querySelectorAll('input:checked'),input=>input.value));
  if(!selected.size) {$('import-error').textContent='Select at least one file.'; return;}
  busy=true; $('confirm-import').disabled=true; $('send').disabled=true; $('import-error').textContent='';
  try {
    const result=await api('/api/files',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name:pendingImport.name,files:pendingImport.files.filter(f=>selected.has(f.path))})});
    localFiles=pendingImport.bridge; localFiles.workspaceId=result.workspace_id;
    if(!localFiles.directory && !localFiles.handles.size) localFiles=null;
    delivered.clear(); $('messages').replaceChildren(); $('welcome').hidden=false; $('source-panel').hidden=true;
    await refresh(); $('import-dialog').close(); pendingImport=null;
    notice(`${result.files.length} files ready. Choose Make changes, review the diff, then accept and save or download.`);
  } catch(error) {$('import-error').textContent=error.message;}
  finally {busy=false; $('confirm-import').disabled=false; $('send').disabled=false;}
});
window.addEventListener('beforeunload',event=>{
  if(state?.proposal?.changes.some(c=>c.status==='accepted' && state.workspace_kind!=='local' && !delivered.has(reviewKey(state.proposal.id,c.path)))) {
    event.preventDefault(); event.returnValue='';
  }
});
$('export-source').addEventListener('click',async event=>{
  event.preventDefault(); if(busy) return; busy=true;
  try {
    const response=await fetch('/api/export',{credentials:'same-origin'});
    if(!response.ok) throw new Error('Could not export this workspace. Try again.');
    const content=await response.blob(); download(content,'codepilot-source.zip','application/zip');
    for(const change of state.proposal?.changes || []) if(change.status==='accepted' && change.kind!=='delete') delivered.set(reviewKey(state.proposal.id,change.path),'Source ZIP download requested');
    renderProposal(state.proposal);
    notice('Source ZIP download requested. It contains supported files only. Download deletion patches separately if needed.');
  } catch(error) {showError(error.message);}
  finally {busy=false;}
});
