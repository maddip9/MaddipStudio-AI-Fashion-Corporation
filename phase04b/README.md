# MaddipStudio Core Engine — Phase 02
Private experimental staging package, **not** an installed skill. Contains original user-reference photos. Do not publish.
## Run locally in private Codex workspace
Extract package and open its root. With Python 3.12 and existing Pillow, NumPy, SciPy, OpenCV:
```bash
python tests/test_core.py
python tests/run_phase01.py
python demo.py --workspace ./private_mock_run
```
Use a new directory for each demo. No API key, GPU, network, or real image generation. Demo exports four synthetic images labelled MOCK ONLY. These are tests, not commercial photos. Native OpenCV 4.10 C backend tested; Python cv2 branch retained but not tested here. See audit/environment.txt.
## Structure
- baseline/ + BASELINE_SHA256.json: Phase 01 snapshot, unchanged 107 files.
- audit/module_inventory.json: 27 existing modules; archived/historical items remain referenced.
- core/engine.py: typed Product DNA/feature checks, SQLite state and history, isolated reference context, technical file gate, explicit visual checklist, revision transaction and rollback, manual import + mock adapter.
- core/ppce_safe.py: strict guided PPCE wrapper, input/output protection, independent pixel QC, CPU.
- tests/: regression suites including Phase 01 baseline replay.
## Production API (operator-controlled, no interactive GUI)
`Production(db, baseline_root)` opens a private local SQLite database. Create a run using `new_run(dna, refs, seed=42, mode="manual_import")`. refs is a mapping of stable reference ID to image bytes. DNA schema: product_id, brief, items; each item has id, name, references, features. Six groups: color, silhouette, construction, texture, branding, accessories. Each has state (visible/absent/unknown), value, evidence (reference IDs), required_in (shot IDs requiring visibility). Unknown must have null value, empty evidence and required_in. No fabricated product details.
- `context(run, shot)` returns only that product's original references, immutable DNA/plan and approved hero (for later stages), plus selected previous approved frame on revision. Use it for human-guided ChatGPT image requests; no model call is implemented.
- `submit(run, shot, png_bytes)` validates individual file: RGB PNG, one frame, exact 9:16, at least 720 px width; rejects duplicate bytes across shots. A valid file becomes REVIEW_REQUIRED; software cannot detect collage, fake model identity, watermark or fidelity visually.
- `review(run, shot, candidate_id, reviewer, checks, feature_checks)` requires explicit complete checklist (see engine.py COMMON/MODEL/FLAT) plus review of every DNA feature; accepted only after human confirmation. Never call mock_review in real production. The reviewer name is an operator assertion, not authentication. A failed review requires retry or STOP. Maximum 2 attempts per cycle.
- `correct_ppce(run, shot, pending_candidate_id, reference_id, calibration, workspace)` accepts guided PPCE 5.0-G calibration bound to a pending original and same product reference hashes. If technically eligible, writes a new candidate while preserving original. New candidate still REVIEW_REQUIRED. A failed actual PPCE attempt spends the remaining production attempt, leaving original pending for optional review. Calibration unsupported: STOP; no automatic re-render. A separately runnable SafePPCE wrapper replays historical approximate ratios without resizing them.
- `revise(run, shot, aspects, reason)` after all four approved; one selected shot only, preserve other approved IDs. `rollback_revision` restores prior approved pointer; max two revision cycles per shot. Requires extra scope checklist; visual scope preservation is manual except PPCE pixel masks.
- `export(run, new_directory)` only when all four approved; manifest records mode and SHA256 for four files, written last. Existing directory refused. No image resizing.
## Limits
SQLite is an operator-trusted local ledger, not a multi-user authenticated or tamper-proof service. Context isolation is data handoff, not a guarantee about an external image model's context. The generator is intentionally not connected; use separate ChatGPT image generation manually later. Selector uses exact ID exclusion across runs and disallows previous run's background families; exhaustion stops and needs human policy review. It does not detect semantic duplicates or visual match. Real product QC, nonplanar PPCE, portability and new-product holdout require Phase 03. No final skill built.
