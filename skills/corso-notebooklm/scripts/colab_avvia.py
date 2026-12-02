"""Runs ON the Colab runtime: installs faster-whisper and the CUDA 12 libraries it needs, then starts N background
workers of trascrivi_batch.py over /content/audio/*.m4a and returns at once.

usage (from execute_code): subprocess.run(["python", "/content/colab_avvia.py", "--lang", "it"], ...)
Expects /content/trascrivi_batch.py and the audio in /content/audio (upload them with colab_upload.py).
Workers write /content/transcripts/<name>.txt and log to /content/log_w<i>.txt; follow them with colab_pull.sh.
Files are split by duration, longest first onto the least loaded worker. Two workers share a T4 well (about 16x
real time each); batch 8 fits its 15 GB.
"""
import argparse
import glob
import importlib
import os
import subprocess
import sys

p = argparse.ArgumentParser()
p.add_argument("--lang", required=True)
p.add_argument("--workers", type=int, default=2)
p.add_argument("--batch", type=int, default=8)
a = p.parse_args()

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper", "nvidia-cublas-cu12",
                "nvidia-cudnn-cu12==9.*"], check=True)
importlib.invalidate_caches()
# Colab ships CUDA 13; ctranslate2 needs the CUDA 12 cuBLAS/cuDNN from pip (namespace packages: use __path__)
libs = [os.path.join(list(importlib.import_module(m).__path__)[0], "lib") for m in ("nvidia.cublas", "nvidia.cudnn")]
env = dict(os.environ, LD_LIBRARY_PATH=":".join(libs + [os.environ.get("LD_LIBRARY_PATH", "")]))


def duration(f: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


done = {os.path.basename(t)[:-4] for t in glob.glob("/content/transcripts/*.txt")}
files = [f for f in glob.glob("/content/audio/*.m4a") if os.path.basename(f)[:-4] not in done]
dur = {f: duration(f) for f in files}
groups, load = [[] for _ in range(a.workers)], [0.0] * a.workers
for f in sorted(files, key=dur.get, reverse=True):
    i = load.index(min(load))
    groups[i].append(f)
    load[i] += dur[f]
os.makedirs("/content/transcripts", exist_ok=True)
for i, g in enumerate(groups):
    log = open(f"/content/log_w{i}.txt", "w")
    if not g:  # fewer files than workers: colab_pull.sh still waits for one FINE per worker
        log.write("FINE: niente da fare\n")
        continue
    proc = subprocess.Popen([sys.executable, "/content/trascrivi_batch.py", *g, "--outdir", "/content/transcripts",
                             "--lang", a.lang, "--batch", str(a.batch)], stdin=subprocess.DEVNULL, stdout=log,
                            stderr=subprocess.STDOUT, start_new_session=True, env=env)
    print(f"worker {i}: {len(g)} file, {load[i] / 3600:.1f} h di audio, pid {proc.pid}, log /content/log_w{i}.txt")
print(f"{len(files)} file da trascrivere, {len(done)} già fatti")
