import sys
import urllib.request
from pathlib import Path

if not Path("/tmp/keys-ready").exists():
    sys.exit(1)
with urllib.request.urlopen("http://127.0.0.1:4000/health/liveliness", timeout=3) as response:
    sys.exit(0 if response.status == 200 else 1)
