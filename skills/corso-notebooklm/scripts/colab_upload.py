"""Upload files to a Colab runtime through its Jupyter contents API, without passing bytes through Claude.

usage: COLAB_URL=... COLAB_TOKEN=... python3 -I colab_upload.py REMOTE_DIR FILE...
REMOTE_DIR is absolute without the leading slash (e.g. content/audio); it must already exist.
Files go up in chunks of 30 MB (under the 50 MB per-request limit once base64-encoded).
"""
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL, TOKEN = os.environ["COLAB_URL"].rstrip("/"), os.environ["COLAB_TOKEN"]
CHUNK = 30 * 1024 * 1024


def put(path: str, body: dict) -> None:
    req = urllib.request.Request(f"{URL}/api/contents/{urllib.parse.quote(path)}", method="PUT",
                                 data=json.dumps(body).encode(),
                                 headers={"X-Colab-Runtime-Proxy-Token": TOKEN, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        assert r.status in (200, 201), r.status


remote_dir, files = sys.argv[1], sys.argv[2:]
for f in map(Path, files):
    data, dest = f.read_bytes(), f"{remote_dir}/{f.name}"
    pieces = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)] or [b""]
    for n, piece in enumerate(pieces, 1):
        body = {"type": "file", "format": "base64", "content": base64.b64encode(piece).decode()}
        if len(pieces) > 1:
            body["chunk"] = -1 if n == len(pieces) else n
        put(dest, body)
    print(f"OK {f.name} ({len(data) / 1e6:.0f} MB, {len(pieces)} pezzi)", flush=True)
