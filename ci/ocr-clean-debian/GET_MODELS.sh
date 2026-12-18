#!/bin/sh
# Model-only provisioning. Test/inference commands do not call this.
set -eu
dest=${1:-../tessdata}
mkdir -p "$dest"
for name in eng.traineddata chi_sim.traineddata LICENSE; do
  curl -fSL --proto '=https' --retry 2 --max-time 120 "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$name" -o "$dest/$name"
done
(cd "$dest"; sha256sum -c <<'SUMS'
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  eng.traineddata
a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730  chi_sim.traineddata
cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30  LICENSE
SUMS
)
