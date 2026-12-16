# MaddipStudio Adaptive Visual Library 1.0 (experimental)
Standalone module, not an installed skill. No external dependencies or API.

- library.json: 1000 structured textual directions, not reference photographs. IDs are stable within this release; do not renumber when extending.
- build.py: reproducible library builder. Entries are combinations of curated base concepts and modifiers, not 1000 unrelated base concepts.
- select_visuals.py: keyword relevance plus seeded variation, locks identity and styling across three model frames, rotates background families and base concepts, excludes supplied history IDs. Flat lay matches approved hero. It does not generate images or inspect garment fidelity; GPT must review compatibility, preserve original product and accessories, and generate one frame per request. Styling suggestions must never override source/hero.
- validation.json: exact count and normalized exact duplicate checks; semantic near-duplicates are not checked.
- example_selection.json: example output.

Run: python select_visuals.py --validate
Run: python select_visuals.py --brief "modest retro editorial" --seed 12 --history BG-001,PS-001
History must be supplied manually; no persistent usage tracking. A seed makes selection reproducible. Do not submit the entire plan as one image generation instruction. Use each frame separately. Review lighting, pose and camera compatibility before generation. No guarantee against collage or identity drift.
