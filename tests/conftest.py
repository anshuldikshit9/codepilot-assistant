import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_directory = tempfile.TemporaryDirectory(prefix="codepilot-tests-")
os.environ["APP_DATA_DIR"] = _directory.name
os.environ["APP_SESSION_SECRET"] = "test-only-session-secret"
