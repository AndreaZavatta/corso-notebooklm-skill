#!/usr/bin/env bash
# Transcribe every .m4a in AUDIO_DIR into OUT_DIR on the local GPU (resumable: finished files are skipped).
# usage: trascrivi.sh AUDIO_DIR OUT_DIR --lang it|en [--batch 4] [--beam 5]
# Uses the venv of the trascrivi-audio skill; the CUDA 12 libraries come from its pip packages.
set -eu
V=~/.local/share/whisper-venv
NV=$(echo "$V"/lib/python3*/site-packages/nvidia)
export LD_LIBRARY_PATH=$NV/cublas/lib:$NV/cudnn/lib
IN=$1 OUT=$2; shift 2
mapfile -t FILES < <(LC_ALL=C ls "$IN"/*.m4a)
exec "$V/bin/python" "$(dirname "$0")/trascrivi_batch.py" "${FILES[@]}" --outdir "$OUT" "$@"
