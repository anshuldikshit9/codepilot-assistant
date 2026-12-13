"""Small BM25 retrieval baseline for free CPU hosting. No uploaded code is executed."""
from collections import Counter
from dataclasses import asdict
import io
import math
from pathlib import Path, PurePosixPath
import re
import tempfile
import zipfile

from educosys_claude.context.indexers.code_parser import ALL_EXTENSIONS, get_source_files, parse_file

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
MAX_SOURCE_BYTES = 1024 * 1024
MAX_FILES = 150
SKIP = {".git", ".venv", "venv", "node_modules", "dist", "build", ".educosys", "__pycache__"}
STOP_WORDS = {"the", "a", "an", "is", "are", "to", "of", "in", "how", "what", "does", "this", "it", "and", "can", "for", "with"}


def tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return [part for part in re.findall(r"[a-z0-9]+", text.lower()) if part not in STOP_WORDS]


class CodeIndex:
    def __init__(self, chunks, documents=None):
        self.chunks = chunks
        self.documents = documents or {}
        self.counts = [Counter(tokens(c["content"] + " " + c["source"] + " " + c["name"])) for c in chunks]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / max(len(self.lengths), 1)
        self.frequency = Counter(token for count in self.counts for token in count)

    @classmethod
    def from_directory(cls, directory):
        root = Path(directory).resolve()
        chunks = []
        documents = {}
        for file in sorted(get_source_files(str(root))):
            documents[Path(file).relative_to(root).as_posix()] = Path(file).read_bytes().decode('utf-8')
            try:
                parsed = parse_file(file)
            except (SyntaxError, ValueError, UnicodeError):
                continue
            for chunk in parsed:
                record = asdict(chunk)
                record["source"] = Path(file).relative_to(root).as_posix()
                chunks.append(record)
        return cls(chunks, documents)

    @classmethod
    def from_documents(cls, documents):
        chunks = []
        for path, content in sorted(documents.items()):
            lines = content.splitlines()
            for start in range(0, max(1, len(lines)), 40):
                chunks.append({'source': path, 'name': path, 'type': 'block',
                               'start_line': start + 1, 'end_line': min(start + 50, len(lines)),
                               'content': '\n'.join(lines[start:start + 50])})
        return cls(chunks, dict(documents))

    @classmethod
    def from_zip(cls, content):
        if len(content) > MAX_ARCHIVE_BYTES:
            raise ValueError("ZIP files must be 2 MB or smaller")
        selected, total = [], 0
        try:
            archive = zipfile.ZipFile(io.BytesIO(content))
            with archive:
                if len(archive.infolist()) > 1000:
                    raise ValueError("Archive contains too many entries")
                for info in archive.infolist():
                    name = info.filename.replace("\\", "/")
                    path = PurePosixPath(name)
                    if path.is_absolute() or ".." in path.parts or ":" in name:
                        raise ValueError("Archive paths must stay inside the project")
                    if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                        raise ValueError("Symbolic links are not supported")
                    if info.is_dir() or any(part in SKIP or part.startswith(".") for part in path.parts):
                        continue
                    if path.suffix.lower() not in ALL_EXTENSIONS | {'.html', '.css'}:
                        continue
                    # Configuration files may contain credentials. The demo accepts source and Markdown only.
                    if path.suffix.lower() in {".json", ".yaml", ".yml", ".toml", ".txt"}:
                        continue
                    if info.flag_bits & 1:
                        raise ValueError("Encrypted archives are not supported")
                    total += info.file_size
                    if total > MAX_SOURCE_BYTES or len(selected) >= MAX_FILES:
                        raise ValueError("Use at most 150 source files and 1 MB of uncompressed source")
                    data = archive.read(info)
                    if b"\0" in data:
                        continue
                    data.decode("utf-8")
                    selected.append((path, data))
        except (zipfile.BadZipFile, UnicodeError, RuntimeError) as error:
            raise ValueError("Upload a valid ZIP containing UTF-8 source files") from error
        if not selected:
            raise ValueError("No supported source files found in the archive")
        with tempfile.TemporaryDirectory(prefix="codepilot-") as folder:
            for path, data in selected:
                target = Path(folder).joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            result = cls.from_directory(folder)
        result.documents = {path.as_posix(): data.decode('utf-8') for path, data in selected}
        missing = {p: text for p, text in result.documents.items() if p not in {c['source'] for c in result.chunks}}
        if missing:
            result = cls(result.chunks + cls.from_documents(missing).chunks, result.documents)
        if not result.chunks:
            raise ValueError("No indexable code found")
        return result

    def search(self, query, k=4):
        query_tokens = set(tokens(query))
        n = len(self.chunks)
        scored = []
        for position, counts in enumerate(self.counts):
            score = 0.0
            for token in query_tokens:
                frequency = counts.get(token, 0)
                if not frequency:
                    continue
                df = self.frequency[token]
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                normalization = frequency + 1.5 * (0.25 + 0.75 * self.lengths[position] / max(self.average, 1))
                score += idf * frequency * 2.5 / normalization
            if score > 0:
                scored.append((score, position))
        scored.sort(reverse=True)
        return [{**self.chunks[pos], "score": round(score, 4)} for score, pos in scored[:k]]

    def files(self):
        return sorted(self.documents or set(chunk["source"] for chunk in self.chunks))
