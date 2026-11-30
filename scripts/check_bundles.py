"""Verify both packaging modes with disposable state and mocked platform services."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from main.core.update_service import extract_bundle
from main.config.environment import STATE_DIR

for name in ('cortex-core.zip','cortex-release.zip'):
    with tempfile.TemporaryDirectory(prefix='cortex-bundle-') as directory:
        destination=Path(directory)
        extract_bundle(ROOT/'dist'/name,destination)
        environment=dict(os.environ, **{STATE_DIR: str(destination/'state'), 'PYTHONPATH': directory})
        if name=='cortex-core.zip':
            assert not (destination/'webui').exists()
            assert not (destination/'main/webui_bridge.py').exists()
            code=(ROOT/'scripts/smoke_core.py').read_text()
        else:
            code="from fastapi.testclient import TestClient; from main.api.app import create_app; client=TestClient(create_app(),base_url='http://localhost'); assert client.get('/health').status_code==200; assert client.get('/console/editor').status_code==200; print('Full bundle: extension backend and frontend passed')"
        subprocess.run([sys.executable,'-c',code],cwd=destination,env=environment,check=True)
