"""Batched faster-whisper transcription: one "[mm:ss] text" line per segment, feeding the GPU several VAD chunks
at once (about 2x faster than sequential decoding at the same quality).

usage: trascrivi_batch.py AUDIO... --outdir DIR --lang it|en [--batch 4] [--beam 5]
Locally run it through trascrivi.sh (venv and CUDA libraries); on Colab colab_avvia.py starts it.
Resumable: an existing OUTDIR/<name>.txt is skipped; work in progress goes to .part and is renamed only when done.
No initial prompt on purpose: in batched mode the prompt leaks into the text and words get dropped, so names are
fixed afterwards (prepara_notebooklm.py).
"""
import argparse
import subprocess
import time
from pathlib import Path

import numpy as np
from faster_whisper import BatchedInferencePipeline, WhisperModel

MIN_MB = 4500  # system RAM to keep free before starting a file; below it we wait instead of risking OOM


def mem_available_mb() -> int:
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def load_audio(path: Path) -> np.ndarray:
    """16 kHz mono float32 via ffmpeg: what Whisper uses internally, without depending on the PyAV version
    (faster-whisper 1.2.1 passes `metadata_errors` to av.open, which recent PyAV no longer accepts)."""
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1",
                          "-ar", "16000", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


p = argparse.ArgumentParser()
p.add_argument("audio", nargs="+")
p.add_argument("--outdir", required=True)
p.add_argument("--lang", required=True, help="language spoken in the lectures, e.g. it or en")
p.add_argument("--model", default="large-v3")
p.add_argument("--batch", type=int, default=4, help="4 fits a 6 GB GPU; 8 on a Colab T4 (15 GB)")
p.add_argument("--beam", type=int, default=5)
a = p.parse_args()

outdir = Path(a.outdir)
outdir.mkdir(parents=True, exist_ok=True)
todo = [Path(f) for f in a.audio if not (outdir / (Path(f).stem + ".txt")).exists()]
if not todo:
    print("FINE: niente da fare", flush=True)
    raise SystemExit
pipe = BatchedInferencePipeline(WhisperModel(a.model, device="cuda", compute_type="float16"))

for audio in todo:
    out = outdir / (audio.stem + ".txt")
    part = out.with_name(out.name + ".part")
    while mem_available_mb() < MIN_MB:
        print(f"ATTESA RAM {time.strftime('%T')}: meno di {MIN_MB} MB liberi, riprovo tra 60 s", flush=True)
        time.sleep(60)
    print(f"INIZIO {time.strftime('%T')} {audio.stem}", flush=True)
    t0 = time.time()
    try:
        segments, info = pipe.transcribe(load_audio(audio), language=a.lang, batch_size=a.batch, beam_size=a.beam,
                                         vad_filter=True)
        n = 0
        with open(part, "w") as f:
            for s in segments:
                m, sec = divmod(int(s.start), 60)
                f.write(f"[{m:02d}:{sec:02d}] {s.text.strip()}\n")
                n += 1
        part.rename(out)
        dt = time.time() - t0
        print(f"OK {time.strftime('%T')} {audio.stem} ({n} segmenti, {info.duration / dt:.0f}x tempo reale)", flush=True)
    except Exception as e:  # keep going with the next file; a rerun retries this one
        print(f"ERRORE {time.strftime('%T')} {audio.stem}: {type(e).__name__}: {e}", flush=True)

done = len(list(outdir.glob("*.txt")))
print(f"FINE {time.strftime('%T')}: {done} trascrizioni in {outdir}", flush=True)
