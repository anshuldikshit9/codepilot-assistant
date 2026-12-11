from pathlib import Path
import pytest
import yaml
from educosys_claude.config import UniqueKeyLoader
from educosys_claude.mcp.educosys_mcp_config import load_educosys_mcp_configs
from educosys_claude.workspace import workspace_path


def test_yaml_rejects_duplicate_keys():
    with pytest.raises(ValueError, match='Duplicate'):
        yaml.load('vector_store: 1\nvector_store: 2\n', Loader=UniqueKeyLoader)


def test_windows_mcp_paths_and_quotes_are_preserved(monkeypatch):
    monkeypatch.setenv('WORKSPACE_ROOT', 'C:\\Users\\Anshul\\Code')
    monkeypatch.setenv('GITHUB_TOKEN', 'quoted"value\\slash')
    config = load_educosys_mcp_configs()
    assert config['filesystem']['args'][-1] == 'C:\\Users\\Anshul\\Code'
    assert config['github']['env']['GITHUB_PERSONAL_ACCESS_TOKEN'] == 'quoted"value\\slash'


def test_workspace_rejects_escape_and_secret_paths(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKSPACE_ROOT', str(tmp_path))
    assert workspace_path('src/main.py') == tmp_path / 'src/main.py'
    for name in ['../escape.py', '.env', '.env.production', '.git/config', '.educosys/tasks.db']:
        with pytest.raises(ValueError):
            workspace_path(name)
