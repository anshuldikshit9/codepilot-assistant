import io
from pathlib import Path
import zipfile
import pytest
from educosys_claude.web.retrieval import CodeIndex
from educosys_claude.context.indexers.code_parser import parse_file


def archive(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as handle:
        for name, text in entries.items():
            handle.writestr(name, text)
    return buffer.getvalue()


def test_python_non_ascii_source_preserved(tmp_path):
    file = tmp_path / 'sample.py'
    file.write_text('# नमस्ते\ndef greet():\n    return "हैलो"\n', encoding='utf-8')
    chunks = parse_file(str(file))
    assert chunks[0].name == 'greet'
    assert 'हैलो' in chunks[0].content
    assert chunks[0].start_line == 2


@pytest.mark.parametrize('name', ['../escape.py', '/absolute.py', 'C:/escape.py', '..\\escape.py'])
def test_zip_traversal_rejected(name):
    with pytest.raises(ValueError, match='paths'):
        CodeIndex.from_zip(archive({name: 'print(1)'}))


def test_source_index_excludes_secrets_and_dependencies():
    index = CodeIndex.from_zip(archive({'project/app.py':'def reserve_stock():\n    return True',
        'project/.env':'SECRET=hidden', 'project/config.yaml':'password: hidden',
        'project/node_modules/dependency.js':'const secret = "hidden"'}))
    assert index.files() == ['project/app.py']
    assert index.search('reserve stock')[0]['name'] == 'reserve_stock'
    assert index.search('unicorn galaxy') == []


def test_source_size_limit():
    with pytest.raises(ValueError, match='uncompressed'):
        CodeIndex.from_zip(archive({'huge.py': 'x' * (1024 * 1024 + 1)}))


def test_invalid_zip_rejected():
    with pytest.raises(ValueError):
        CodeIndex.from_zip(b'not a zip')
