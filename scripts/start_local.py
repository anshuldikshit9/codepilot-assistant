"""Start the repository-editing UI on loopback only."""
import os
from pathlib import Path
import sys

import uvicorn

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ['CODEPILOT_LOCAL_EDIT'] = '1'
    uvicorn.run('educosys_claude.web.app:app', host='127.0.0.1', port=8765)
