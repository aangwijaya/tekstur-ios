#!/usr/bin/env bash
# Menyiapkan alat Uji Warna di folder ini saja, tanpa sudo.
set -euo pipefail
cd "$(dirname "$0")"

MODEL_URL=https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
MODEL_SHA=64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff

if [ ! -x .venv/bin/pip ]; then
  python3 -m venv --without-pip .venv
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -sSfL https://bootstrap.pypa.io/get-pip.py -o "$tmp/get-pip.py"
  .venv/bin/python "$tmp/get-pip.py" -q
fi
.venv/bin/pip install -q -r requirements.txt

[ -f face_landmarker.task ] || curl -sSfL "$MODEL_URL" -o face_landmarker.task
echo "$MODEL_SHA  face_landmarker.task" | sha256sum --check --quiet
echo "Siap. Lanjutkan dengan PANDUAN.md."
