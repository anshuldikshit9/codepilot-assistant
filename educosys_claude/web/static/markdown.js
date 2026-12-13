/* Small safe Markdown subset. Raw HTML is always escaped; no external scripts. */
(function(root) {
  'use strict';
  const escape = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function inline(text) {
    const pattern = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\([^\s)]+\))/g;
    let out = '', offset = 0;
    for (const match of text.matchAll(pattern)) {
      out += escape(text.slice(offset, match.index));
      const token = match[0];
      if (token.startsWith('`')) out += '<code>' + escape(token.slice(1,-1)) + '</code>';
      else if (token.startsWith('**')) out += '<strong>' + escape(token.slice(2,-2)) + '</strong>';
      else if (token.startsWith('*')) out += '<em>' + escape(token.slice(1,-1)) + '</em>';
      else {
        const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token);
        out += /^https?:\/\//i.test(link[2])
          ? '<a href="' + escape(link[2]) + '" target="_blank" rel="noopener noreferrer">' + escape(link[1]) + '</a>'
          : escape(token);
      }
      offset = match.index + token.length;
    }
    return out + escape(text.slice(offset));
  }
  function cells(line) {
    let value = line.trim();
    if (value.startsWith('|')) value = value.slice(1);
    if (value.endsWith('|') && !value.endsWith('\\|')) value = value.slice(0,-1);
    const parts = []; let cell = '', code = false;
    for (let i=0; i<value.length; i++) {
      if (value[i] === '\\' && value[i+1] === '|') { cell += '|'; i++; }
      else if (value[i] === '`') { code = !code; cell += '`'; }
      else if (value[i] === '|' && !code) { parts.push(cell.trim()); cell = ''; }
      else cell += value[i];
    }
    parts.push(cell.trim()); return parts;
  }
  function render(text) {
    const lines = String(text).replace(/\r\n/g,'\n').split('\n');
    const out = []; let i=0;
    while (i<lines.length) {
      const line = lines[i];
      const fence = /^\s*(```+|~~~+)(.*)$/.exec(line);
      if (fence) {
        const body = []; i++;
        while (i<lines.length && !lines[i].trimStart().startsWith(fence[1])) body.push(lines[i++]);
        if (i<lines.length) i++;
        out.push('<pre class="answer-code"><code>'+escape(body.join('\n'))+'</code></pre>'); continue;
      }
      if (!line.trim()) { i++; continue; }
      if (i+1<lines.length && line.includes('|')) {
        const header = cells(line), separators = cells(lines[i+1]);
        if (header.length === separators.length && separators.every(c => /^:?-{3,}:?$/.test(c))) {
          out.push('<div class="table-scroll" role="region" aria-label="Answer table" tabindex="0"><table><thead><tr>'+header.map(c=>'<th scope="col">'+inline(c)+'</th>').join('')+'</tr></thead><tbody>');
          i+=2;
          while (i<lines.length && lines[i].includes('|') && lines[i].trim()) {
            const row=cells(lines[i++]);
            out.push('<tr>'+header.map((_,j)=>'<td>'+inline(row[j]||'')+'</td>').join('')+'</tr>');
          }
          out.push('</tbody></table></div>'); continue;
        }
      }
      const heading=/^(#{1,6})\s+(.+)$/.exec(line);
      if (heading) { const level=Math.min(6,heading[1].length+1); out.push(`<h${level}>${inline(heading[2])}</h${level}>`); i++; continue; }
      if (/^\s*([-*_])\1{2,}\s*$/.test(line)) { out.push('<hr>'); i++; continue; }
      if (/^\s*>/.test(line)) {
        const quote=[]; while(i<lines.length && /^\s*>/.test(lines[i])) quote.push(lines[i++].replace(/^\s*>\s?/,''));
        out.push('<blockquote>'+quote.map(inline).join('<br>')+'</blockquote>'); continue;
      }
      const list=/^\s*(?:([-+*])|(\d+)[.)])\s+(.+)$/.exec(line);
      if (list) {
        const tag=list[2]?'ol':'ul'; out.push('<'+tag+'>');
        while(i<lines.length) {
          const item=/^\s*(?:([-+*])|(\d+)[.)])\s+(.+)$/.exec(lines[i]);
          if(!item || Boolean(item[2])!==Boolean(list[2])) break;
          out.push('<li>'+inline(item[3])+'</li>'); i++;
        }
        out.push('</'+tag+'>'); continue;
      }
      out.push('<p>'+inline(line)+'</p>'); i++;
    }
    return out.join('\n');
  }
  const api={render, inline, cells};
  if(typeof module!=='undefined' && module.exports) module.exports=api;
  else root.CodePilotMarkdown=api;
})(typeof window!=='undefined'?window:globalThis);
