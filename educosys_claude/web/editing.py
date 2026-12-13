"""Reviewable edits. Model output is data; it never becomes a command or a path authority."""
import ast
from dataclasses import dataclass, field
import difflib
import os
from pathlib import Path, PurePosixPath
import secrets
import tempfile

from .retrieval import CodeIndex, MAX_FILES, MAX_SOURCE_BYTES, SKIP

EXTENSIONS = {'.py', '.js', '.jsx', '.ts', '.tsx', '.html', '.css', '.md', '.txt',
              '.java', '.go', '.rs', '.cpp', '.c', '.cs', '.rb', '.php', '.swift', '.kt'}
IGNORED = SKIP | {'.github', '.idea', '.vscode', '.next', '.cache', 'coverage', 'vendor', 'data'}
MAX_FILE_BYTES = 120_000


def safe_path(name):
    if (not isinstance(name, str) or not name
            or any(c in name for c in '\\:<>"|?*') or any(ord(c) < 32 for c in name)):
        raise ValueError('Invalid source path')
    path = PurePosixPath(name)
    if path.is_absolute() or any(p in {'', '.', '..'} or p.startswith('.') or p in IGNORED
                                 or p.endswith((' ', '.')) for p in name.split('/')):
        raise ValueError('Paths must stay inside the repository and exclude hidden/generated files')
    if path.suffix.lower() not in EXTENSIONS:
        raise ValueError('Only supported source and Markdown files can be edited')
    reserved = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(10)), *(f'LPT{i}' for i in range(10))}
    if any(p.split('.')[0].upper() in reserved for p in path.parts):
        raise ValueError('Reserved filenames are not supported')
    return path


def target_path(root, name):
    path = safe_path(name)
    target = root.joinpath(*path.parts)
    for node in [root, *target.parents, target]:
        if node == root or root in node.parents:
            if node.is_symlink() or (hasattr(node, 'is_junction') and node.is_junction()):
                raise ValueError('Linked directories and files cannot be edited')
    if not target.resolve().is_relative_to(root):
        raise ValueError('File is outside the repository')
    return target


def read_repository(directory):
    raw = Path(directory).expanduser()
    if not raw.is_absolute():
        raise ValueError('Enter an absolute repository folder path')
    root = raw.resolve(strict=True)
    if not root.is_dir() or root == Path(root.anchor):
        raise ValueError('Choose a repository folder, not a drive root')
    documents = {}
    total = 0
    visited = 0
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED and not d.startswith('.')
                         and not Path(folder, d).is_symlink()
                         and not (hasattr(Path(folder, d), 'is_junction') and Path(folder, d).is_junction()))
        for filename in sorted(files):
            visited += 1
            if visited > 10_000:
                raise ValueError('Repository is too large; select a smaller source folder')
            path = Path(folder, filename)
            name = path.relative_to(root).as_posix()
            try:
                safe_path(name)
            except ValueError:
                continue
            target = target_path(root, name)
            if target.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f'{name} exceeds the 120 KB per-file limit')
            data = target.read_bytes()
            if b'\x00' in data:
                continue
            try:
                content = data.decode('utf-8')
            except UnicodeError:
                continue
            total += len(data)
            if total > MAX_SOURCE_BYTES or len(documents) >= MAX_FILES:
                raise ValueError('Select a smaller folder: maximum 150 source files and 1 MB of source')
            documents[name] = content
    if not documents:
        raise ValueError('No supported UTF-8 source files found')
    return Workspace(documents, root=root, name=root.name)


@dataclass
class Workspace:
    documents: dict
    root: Path | None = None
    name: str = 'Sample commerce application'
    id: str = field(default_factory=lambda: secrets.token_hex(12))
    proposal: dict | None = None

    def index(self):
        index = CodeIndex.from_documents(self.documents)
        index.workspace = self
        return index

    def propose(self, result, allowed):
        if not isinstance(result, dict) or not isinstance(result.get('summary'), str):
            raise ValueError('The model did not return a valid change proposal')
        changes = result.get('changes')
        if not isinstance(changes, list) or not 1 <= len(changes) <= 8:
            raise ValueError('A proposal must contain between 1 and 8 files')
        edits, seen = [], set()
        for change in changes:
            if not isinstance(change, dict):
                raise ValueError('Invalid file change')
            path, after = change.get('path'), change.get('content')
            safe_path(path)
            if path.casefold() in seen:
                raise ValueError('Duplicate file changes are not allowed')
            seen.add(path.casefold())
            if path not in self.documents and path.casefold() in {p.casefold() for p in self.documents}:
                raise ValueError('A filename differs only in letter case')
            if path in self.documents and path not in allowed:
                raise ValueError('The model tried to edit a file it had not read')
            if after is not None and (not isinstance(after, str) or '\x00' in after
                                      or len(after.encode('utf-8')) > MAX_FILE_BYTES):
                raise ValueError('Invalid or oversized replacement content')
            before = self.documents.get(path)
            if before == after:
                continue
            # Preserve the existing Windows line-ending convention.
            if before and '\r\n' in before and after is not None:
                after = after.replace('\r\n', '\n').replace('\n', '\r\n')
            if before and before.startswith('\ufeff') and after is not None and not after.startswith('\ufeff'):
                after = '\ufeff' + after
            if after is not None and len(after.encode('utf-8')) > MAX_FILE_BYTES:
                raise ValueError('Replacement exceeds 120 KB after preserving file encoding')
            if before == after:
                continue
            if path.lower().endswith('.py') and after is not None:
                try:
                    ast.parse(after.lstrip('\ufeff'))
                except SyntaxError as exc:
                    raise ValueError(f'Proposed Python syntax error in {path}: {exc.msg}') from exc
            diff = list(difflib.unified_diff((before or '').splitlines(), (after or '').splitlines(),
                        fromfile='a/' + path if before is not None else '/dev/null',
                        tofile='b/' + path if after is not None else '/dev/null', lineterm=''))
            edits.append({'path': path, 'before': before, 'after': after, 'diff': '\n'.join(diff),
                          'status': 'pending', 'kind': 'create' if before is None else 'delete' if after is None else 'modify',
                          'additions': sum(s.startswith('+') and not s.startswith('+++') for s in diff),
                          'deletions': sum(s.startswith('-') and not s.startswith('---') for s in diff)})
        if not edits:
            raise ValueError('The proposal contains no changes')
        projected = dict(self.documents)
        for edit in edits:
            if edit['after'] is None:
                projected.pop(edit['path'], None)
            else:
                projected[edit['path']] = edit['after']
        if len(projected) > MAX_FILES or sum(len(v.encode('utf-8')) for v in projected.values()) > MAX_SOURCE_BYTES:
            raise ValueError('The proposed workspace exceeds the source size limit')
        self.proposal = {'id': secrets.token_hex(16), 'summary': result['summary'][:3000], 'changes': edits}
        return self.public_proposal()

    def public_proposal(self):
        if not self.proposal:
            return None
        return {**self.proposal, 'changes': [{k: v for k, v in c.items() if k not in {'before', 'after'}}
                                           for c in self.proposal['changes']]}

    def decide(self, proposal_id, name, decision):
        if not self.proposal or self.proposal['id'] != proposal_id:
            raise ValueError('This proposal is no longer available')
        edit = next((c for c in self.proposal['changes'] if c['path'] == name), None)
        if not edit or edit['status'] != 'pending':
            raise ValueError('This file has already been reviewed or is not in the proposal')
        if decision == 'reject':
            edit['status'] = 'rejected'
            return
        if decision != 'accept':
            raise ValueError('Unknown review decision')
        if self.documents.get(name) != edit['before']:
            raise ValueError('The workspace changed. Generate a fresh proposal')
        if self.root:
            target = target_path(self.root, name)
            current = target.read_bytes().decode('utf-8') if target.is_file() else None
            if current != edit['before'] or (target.exists() and not target.is_file()):
                raise ValueError(f'{name} changed on disk. Reopen the repository and generate a fresh proposal')
            if target.is_file() and target.stat().st_nlink > 1:
                raise ValueError('Hard-linked files cannot be edited')
            if edit['after'] is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                fd, temporary = tempfile.mkstemp(prefix='.codepilot-', dir=target.parent)
                try:
                    with os.fdopen(fd, 'wb') as handle:
                        handle.write(edit['after'].encode('utf-8'))
                    if target.exists():
                        os.chmod(temporary, target.stat().st_mode)
                    os.replace(temporary, target)
                finally:
                    Path(temporary).unlink(missing_ok=True)
        if edit['after'] is None:
            self.documents.pop(name, None)
        else:
            self.documents[name] = edit['after']
        edit['status'] = 'accepted'
