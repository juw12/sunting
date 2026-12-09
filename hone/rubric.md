# Sunting rubric (frozen 2026-12-08, before scoring)

## Gates (pass or fail; a failed gate means the version cannot be the best one)

- G1 Unit tests: `python -m pytest -q` all pass.
- G2 UI walk-through: `python tests/ui_flow.py` all checks pass, no console errors, no failed requests.
- G3 Render is frame-exact: frame count equals the planned count and picture and sound have the same length.
- G4 Security audit (`secure.py audit`) has no high finding.
- G5 Local only: no upload of footage, no API key needed.

## Criteria (scored 1 to 10)

- C1 First cut quality (w=0.25): 4 = clips joined in shooting order; 7 = hook, day card, talk and b-roll in a template order, weak shots left out, retakes removed, captions timed to speech, every cut has a reason; 10 = on real camera footage an editor would publish the first cut after three fixes or fewer.
- C2 Style control (w=0.20): 4 = fixed presets only; 7 = live sliders shown on the user's own frame, own styles saved, pace and colour numbers learned from a reference video; 10 = a learned style is hard to tell from the reference in side-by-side stills.
- C3 Review board (w=0.20): 4 = a list of cuts; 7 = reason on each cut, good / fix / drop, reorder, trim, swap shot, caption and title editing, autosave, preview render; 10 = also plays each cut in place with frame-accurate scrubbing and has undo.
- C4 Titles and render (w=0.20): 4 = one title engine, renders usually work; 7 = three engines (built-in, Remotion, HyperFrames) proven on the same edit, renders frame-exact, versions kept; 10 = motion design on the level of a hand-made Remotion piece.
- C5 Honest and usable docs (w=0.15): 4 = a README exists; 7 = README says what "AI" means here, the limits, which platforms were not tested and what to do behind a blocked network; 10 = a new user finishes a first video from the README alone, shown by a test with a real user.
