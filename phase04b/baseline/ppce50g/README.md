# MaddipStudio PPCE 5.0-G — Guided Adaptive Calibration (experimental)
Status: PROTOTYPE / TECHNICAL PASS / VISUAL REVIEW REQUIRED, 16 December 2026.
PPCE 4.1 baseline and final MaddipStudio skill remain unchanged.

## Run on CPU
Python 3.11+, NumPy, SciPy, Pillow, OpenCV. On a machine with cv2 use
`pip install -r requirements.txt`. The current Linux workspace used the native
OpenCV 4.10 C API (libopencv_core.so.410, libopencv_imgproc.so.410), since cv2
was unavailable; that route is tested. No GPU or paid API.
Run `python test_engine.py` to replay all tests, or:
```
python engine.py cases/hero.json --out new_run/hero
python engine.py cases/alternative.json --out new_run/alternative
```
Use a fresh output directory for each run; no approved photo is overwritten.
The case files lock input file SHA-256 and include manually inspected landmarks.
For a new product, prepare new source/target and guided landmarks/masks; do not
reuse the Urban Olive coordinates. JSON case files are examples of the manifest.

## What works
- Input provenance, guided structure/side/visibility/source quality/anchor gates.
- Local pink-component proposals (unverified, not automatic semantic anchors).
- Simplest sufficient similarity/affine/homography selection with separate
  check points; geometry and extent guard, no mirrored or folded mapping.
- Independent old/destination/protected masks frozen and hashed before compose.
- Gold glyph extraction, local harmonic fill, 8× ROI sampling, single OpenCV
  area downsampling; PNG lossless, verify unchanged outside locked mask.
- Candidate, source matte, RGBA type layer, all masks, detail crop, JSON report.
- STOP on failing gate; guided approvals are not inferred or automatically granted.
- 2 attempt field limit; each run begins from original, not previous output.
- 17/17 tests passed (3 synthetic geometry, 2 real replay, 12 negative gates).

## Important limitations
This is guided-first, not an automatic universal brand detector. Actual
product/side/visibility/source-quality review is supplied by the operator; the
script verifies that review is asserted and rejects incompatible manifests, but
does not recognize product identity on its own. Anchor coordinates are manually
measured approximations and independent check points are NOT certified ground
truth. Gold profile and pink proposals are case-specific; printed, embroidered
and nonplanar new products remain untested; no adaptive universal color matte is
claimed. Nonplanar folds/occlusion are rejected, not warped. The test only
corrects lateral SPEZIAL/Trefoil, not tongue label. Harmonic fill may soften
texture, and native microtype remains limited. The experimental candidate must
not replace PPCE 4.1 approved outputs before visual approval.

The first Alternative attempt raised STOP owing to a rasterized mask boundary.
A fixed 2-pixel geometric antialias allowance was introduced for both cases
before composition and tests re-run from original; protected overlap remains
strictly forbidden. Not an after-the-fact enlargement of a saved output mask.

## Status
The technical test counts are not a measured real-world success rate; both
real targets are from existing Test 02, not independent holdout products.
For a novel product, use guided landmarks and a new config after reviewing
reference and target. Generic semantic matching, source matte extraction and
surface curvature support are the next prototype stages. Visual user approval
is external to this CLI. Final skill not changed.
