/* Browser-only filesystem bridge. Handles never leave the user's browser. */
(function(root) {
  'use strict';
  const extensions = new Set(['py','js','jsx','ts','tsx','html','css','md','txt','java','go','rs','cpp','c','cs','rb','php','swift','kt']);
  const ignored = new Set(['node_modules','dist','build','venv','__pycache__','coverage','vendor','data']);
  function safePath(path) {
    if(typeof path!=='string' || !path || /[\\:<>"|?*\x00-\x1f]/.test(path)) throw new Error('Invalid file path');
    const parts=path.split('/');
    if(parts.some(p=>!p || p.startsWith('.') || /[ .]$/.test(p) || ignored.has(p) || /^(con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|$)/i.test(p)) || !extensions.has(parts.at(-1).split('.').at(-1).toLowerCase())) throw new Error('Unsupported or excluded file: '+path);
    return parts;
  }
  function supported(path) { try { safePath(path); return true; } catch { return false; } }
  async function read(file) {
    if(file.size>120000) throw new Error(file.name+' exceeds 120 KB. Select a smaller file.');
    const content=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
    if(content.includes('\0')) throw new Error(file.name+' is not a text file');
    return content;
  }
  class Bridge {
    constructor() { this.directory=null; this.handles=new Map(); this.baselines=new Map(); this.workspaceId=null; this.saved=new Set(); }
    async load(entries, directory=null) {
      const files=[], seen=new Set(); let total=0;
      this.directory=directory;
      for (const entry of entries) {
        if(!supported(entry.path)) continue;
        if(files.length>=150) throw new Error('Choose a smaller folder: maximum 150 supported files.');
        if(seen.has(entry.path.toLowerCase())) throw new Error('Duplicate filenames. Select their parent folder instead.');
        seen.add(entry.path.toLowerCase());
        const file=entry.file || await entry.handle.getFile();
        total+=file.size;
        if(total>1048576) throw new Error('Choose a smaller selection: maximum 1 MB of source.');
        const content=await read(file);
        files.push({path:entry.path,content}); this.baselines.set(entry.path,content);
        if(entry.handle) this.handles.set(entry.path,entry.handle);
      }
      if(!files.length) throw new Error('No supported UTF-8 source, Markdown, or text files selected.');
      return files;
    }
    async fromDirectory(directory) {
      const entries=[]; let visited=0;
      const walk=async (folder,prefix='')=>{
        for await(const handle of folder.values()) {
          if(++visited>10000) throw new Error('Folder is too large. Select a smaller source folder.');
          if(handle.name.startsWith('.') || ignored.has(handle.name)) continue;
          const path=prefix+handle.name;
          if(handle.kind==='directory') await walk(handle,path+'/');
          else if(supported(path)) {
            entries.push({path,handle});
            if(entries.length>150) throw new Error('Choose a smaller folder: maximum 150 supported files.');
          }
        }
      };
      await walk(directory); return this.load(entries,directory);
    }
    canSave(path, deletion=false) { return Boolean(this.directory || (!deletion && this.handles.has(path))); }
    async permission(path) {
      const handle=this.directory || this.handles.get(path);
      if(!handle) throw new Error('No local handle. Download the file instead.');
      // Call directly from the user's Save click, before any network request.
      if(await handle.requestPermission({mode:'readwrite'})!=='granted') throw new Error('Write permission was not granted. Your local files are unchanged.');
    }
    async locate(path, create=false) {
      const parts=safePath(path), name=parts.pop();
      if(!this.directory) return {handle:this.handles.get(path)||null, parent:null, name};
      let parent=this.directory;
      try {
        for(const part of parts) parent=await parent.getDirectoryHandle(part,{create});
        const handle=await parent.getFileHandle(name,{create});
        return {handle,parent,name};
      } catch(error) {
        if(error.name==='NotFoundError' && !create) return {handle:null,parent:null,name};
        throw error;
      }
    }
    async save(change) {
      safePath(change.path);
      if(change.workspace_id!==this.workspaceId) throw new Error('Workspace changed. Reopen the files before saving.');
      if((this.baselines.get(change.path) ?? null)!==change.before) throw new Error('The approved edit does not match the selected local file. Reopen the folder.');
      let target=await this.locate(change.path);
      const current=target.handle ? await read(await target.handle.getFile()) : null;
      if(current!==change.before) {
        // A retry is safe only when this exact reviewed result is already on disk.
        if(current===change.after) { this.baselines.set(change.path,change.after); return; }
        throw new Error('Conflict: '+change.path+' changed on your laptop. Nothing was overwritten. Reopen the folder and regenerate the change.');
      }
      if(change.after===null) {
        if(!target.parent) throw new Error('Deleting files requires folder access. Remove this file manually.');
        await target.parent.removeEntry(target.name);
        this.handles.delete(change.path);
      } else {
        if(!target.handle) target=await this.locate(change.path,true);
        if(!target.handle) throw new Error('Select a folder to create files, or download this file.');
        const stream=await target.handle.createWritable();
        try {
          // Recheck after permission/stream setup before committing the write.
          const latest=await read(await target.handle.getFile());
          if(latest!==(change.before ?? '')) throw new Error('File changed during save. Nothing was overwritten.');
          await stream.write(new TextEncoder().encode(change.after));
          await stream.close();
        } catch(error) {
          try { await stream.abort(); } catch {}
          throw error;
        }
        this.handles.set(change.path,target.handle);
      }
      this.baselines.set(change.path,change.after);
    }
  }
  const api={Bridge,safePath,supported,read};
  if(typeof module!=='undefined' && module.exports) module.exports=api;
  else root.CodePilotFiles=api;
})(typeof window!=='undefined'?window:globalThis);
