const $ = id => document.getElementById(id);
let mode = 'explain', busy = false, state = null;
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
  document.querySelectorAll('.modes button').forEach(button => {
    const selected = button.dataset.mode === value;
    button.classList.toggle('active', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
}
function formatAnswer(text) {
  const fragment = document.createDocumentFragment();
  let code = null;
  for (const line of text.split('\n')) {
    if (line.trimStart().startsWith('```')) {
      if (code) { fragment.append(code); code = null; }
      else { code = document.createElement('pre'); code.className = 'answer-code'; }
      continue;
    }
    if (code) { code.append(document.createTextNode(line + '\n')); continue; }
    const heading = /^#{1,4}\s+/.test(line);
    const element = document.createElement(heading ? 'h3' : 'div');
    const content = heading ? line.replace(/^#{1,4}\s+/, '') : line;
    const matcher = /(`[^`]+`|\*\*[^*]+\*\*)/g;
    let end = 0;
    for (const match of content.matchAll(matcher)) {
      element.append(document.createTextNode(content.slice(end, match.index)));
      const inline = document.createElement(match[0].startsWith('`') ? 'code' : 'strong');
      inline.textContent = match[0].startsWith('`') ? match[0].slice(1, -1) : match[0].slice(2, -2);
      element.append(inline); end = match.index + match[0].length;
    }
    element.append(document.createTextNode(content.slice(end) || (content ? '' : '\u00a0')));
    fragment.append(element);
  }
  if (code) fragment.append(code);
  return fragment;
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
    $('source-content').textContent = result.chunks.map(chunk => `${chunk.name} · lines ${chunk.start_line}–${chunk.end_line}\n` + chunk.content.split('\n').map((line, i) => `${String(chunk.start_line + i).padStart(3)}  ${line}`).join('\n')).join('\n\n');
    $('source-panel').hidden = false;
  } catch (error) { showError(error.message); }
}
async function refresh() {
  state = await api('/api/session');
  $('project').textContent = state.project; $('stats').textContent = `${state.files.length} files · ${state.chunks} code chunks`;
  $('connection').textContent = state.ai_connected ? 'AI connected' : 'Source search available';
  $('source-only').checked = !state.ai_connected;
  $('access-code').hidden = !state.access_code_required;
  $('files').replaceChildren();
  for (const file of state.files) {
    const button = document.createElement('button'); button.textContent = `⌑  ${file}`;
    button.title = file; button.addEventListener('click', () => showSource(file)); $('files').append(button);
  }
}
$('composer').addEventListener('submit', async event => {
  event.preventDefault(); if (busy) return;
  const question = $('question').value.trim(); if (question.length < 3) return showError('Enter a question with at least three characters.');
  busy = true; $('send').disabled = true; $('progress').hidden = false; showError('');
  addMessage('user', question); $('question').value = '';
  try {
    const data = await api('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({question, mode, source_only:$('source-only').checked, access_code:$('access-code').value})});
    addMessage('assistant', data.answer, data.citations, data.mode === 'ai' ? `AI response · ${(data.latency_ms / 1000).toFixed(1)}s · Check the cited source` : 'Source search · No AI answer generated');
  } catch(error) { showError(error.message); $('question').value = question; }
  finally { busy = false; $('send').disabled = false; $('progress').hidden = true; $('question').focus(); }
});
document.querySelectorAll('.modes button').forEach(button => button.addEventListener('click', () => setMode(button.dataset.mode)));
document.querySelectorAll('[data-question]').forEach(button => button.addEventListener('click', () => {setMode(button.dataset.mode || 'explain'); $('question').value = button.dataset.question; $('question').focus();}));
$('question').addEventListener('keydown', event => {if(event.key === 'Enter' && !event.shiftKey){event.preventDefault(); $('composer').requestSubmit();}});
$('close-source').addEventListener('click', () => {$('source-panel').hidden = true;});
$('reset').addEventListener('click', async () => {
  if(busy) return;
  try { await api('/api/reset', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); $('messages').replaceChildren(); $('welcome').hidden = false; $('source-panel').hidden = true; showError(''); await refresh(); }
  catch(error) {showError(error.message);}
});
$('archive').addEventListener('change', async event => {
  const file = event.target.files[0]; if(!file || busy) return;
  if(file.size > 2 * 1024 * 1024) return showError('Choose a ZIP smaller than 2 MB.');
  const body = new FormData(); body.append('file', file);
  busy = true; $('send').disabled = true; showError('');
  try {await api('/api/upload',{method:'POST',body}); $('messages').replaceChildren(); $('welcome').hidden = true; $('source-panel').hidden = true; await refresh(); addMessage('assistant', `Your project is ready: ${state.files.length} files and ${state.chunks} code chunks. Ask about a function, file, or feature.`);}
  catch(error){showError(error.message);}
  finally{busy = false; $('send').disabled = false; event.target.value = '';}
});
refresh().then(() => {for(const message of state.history) addMessage(message.role, message.content);}).catch(error => showError(error.message));
