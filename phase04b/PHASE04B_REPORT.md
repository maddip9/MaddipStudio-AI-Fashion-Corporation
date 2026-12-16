# Phase 04-B - Smart Click integration testing
Experimental private local HTTP UI; no final skill change.
42/42 existing core tests and 8/8 HTTP integration tests passed in this environment. HTTP tests use synthetic mock images and explicit simulated reviews; no new fashion generation or visual approval. Tests cover full four-stage workflow and ZIP, stale/double click, ordering/fifth frame/early export, incomplete review, selective revision/rollback, restart, CSRF and baseline. Original checkpoint remains pre-final Flat Lay approval; do not invent granular QC. Open a copy and explicitly complete its checklist. No paid API, GPU or remote Codex session. Streamlit and Flask unavailable; standard library HTTPServer alternative added, original draft retained. Loopback only, trusted single operator, not public hosting. Browser visual/mobile layout and actual browser file picker not tested; HTTP endpoints tested. Concurrent external writers not supported; use one server per DB. Export is fresh per request, no cached stale ZIP. No PPCE new visual tests. Core and baseline unchanged.

Run from extracted private directory with Python and existing core dependencies:
```
python -m unittest discover -s tests -p test_core.py
python tests/test_web.py
cp recovery/production.sqlite recovery/working.sqlite
python smart_click_web.py --db recovery/working.sqlite --run 08ede133c2ad4202b7584adcdd327507
```
Open http://127.0.0.1:8765 on the same machine. For phone-only use, a private hosted environment and secure access would need separate setup; do not expose this server publicly. The final Flat Lay approval is recorded historically but detailed feature checklist still requires operator review on recovered copy. Do not modify original checkpoint. No new skill installation.
