# Feature: Batch upload — "Add several items" (beta MUST)

Owner-approved, 2026-11-24. Replaces and extends the beta item "background removal for garment photos" (phase 3.5b-3).
Design rules: docs/design/DESIGN_SPEC.md, REVISION 3 ("Quiet luxury"), English only, Light and Dark.

## Before writing code
1. Read docs/design/DESIGN_SPEC.md and the existing upload + garment-analysis code (Ollama vision, image-token serving).
2. Propose a short plan: which models, which files change, how it fits the existing code, rough cost/speed on a MacBook Air (Apple Silicon, 16GB-class RAM). **Wait for the owner's approval before writing code.**
3. Branch beta-launch, small commits, update docs/LAUNCH_PROGRESS.md after each commit.

## Goal
The user lays 2–10 garments on a surface (bed, floor), takes ONE photo, and the system:
1. detects each item separately;
2. crops it and removes the background;
3. tags it (type, colour and the other existing fields, reusing the existing taxonomy/analysis);
4. shows all items for review; the user approves everything with one click.

A 100-piece wardrobe takes 10–15 photos instead of 100.

## UX
- **Entry:** "Add several items" next to the single "Add a piece".
- **Short tips screen before capture:** plain surface in a colour different from the clothes, items not overlapping, good light, up to 10 items. "Don't show again".
- **Processing:** a real progress state with steps (e.g. "Finding items… 3 of 6 cleaned…"), never an endless spinner. Screen-reader status updates (`aria-live="polite"`).
- **Review screen:** grid of all detected items. Each item:
  - cropped, background-removed image, with a toggle to see the original;
  - suggested tags, editable;
  - remove (not a garment, or a duplicate);
  - manual crop adjustment if the cut is wrong (reuse the crop tool from revision 3 item 9).
- **Save:** one "Save all (N)" button at the end.
- **Failure:** if no item is detected or detection fails, fall back automatically to the single-item flow with manual crop and a friendly message. No technical error screen.
- **Design:** REVISION 3, English only, Dark mode supported.
- **Accessibility:** WCAG 2.1 AA; full keyboard navigation in the review grid; visible focus; alt text per item (from its tags); live status messages during processing.

## Technical requirements
- **Pipeline:** detection → segmentation → background removal → tagging. Propose local models and explain trade-offs. Options to evaluate (prefer the lightest that works):
  - Detection: the already-installed vision model (`qwen3-vl:2b-instruct`) asked for bounding boxes as JSON (Qwen-VL supports grounding), vs. an open-vocabulary detector (e.g. Grounding DINO / OWLv2).
  - Segmentation / background removal per crop: `rembg` with a small model (u2netp / isnet-general-use / BiRefNet-lite), optionally SAM 2 tiny / MobileSAM refined by the detected box.
  - Tagging: the existing garment-analysis path, run per crop.
- **Abstraction:** each stage behind one interface (e.g. `Detector`, `Segmenter`, `BackgroundRemover`, `Tagger`) so phase 4 can swap in a cloud provider without rewriting the logic. Ollama stays for development.
- **Keep originals:** store the original photo, each item's crop rectangle, mask and cleaned image, so the user can always go back to the original.
- **Privacy:** strip metadata (EXIF, especially GPS) before storing. Serve images through the existing secure image-token mechanism. Photos never leave our server.
- **Limits:** max file size, max items per photo (10), timeout per stage, rate limit per user (to control cost before phase 4). Process off the request thread; the client polls or streams progress.
- **Edge cases:**
  - overlapping items;
  - a pair of shoes = one item, not two;
  - small accessories (belts, jewellery);
  - a person in the photo → friendly message that this feature is for clothes laid flat (suggest single upload instead).

## Tests
- Test set of ~10 varied photos (different backgrounds, counts, overlaps) of clothes the owner photographed herself — never images from websites. Keep them OUT of git (e.g. `~/Development/assorti-private-assets/batch-test/`, path via env var); the benchmark script reads them from there.
- A small benchmark script reporting, per photo: items present (owner provides the ground-truth count in a sidecar JSON), items detected, correct, missed, false positives, and processing time. Report the totals to the owner.
- Unit tests for the pipeline stages (with tiny synthetic images) and for the fallback path.

## Out of scope for now
- Garment detection from mirror selfies (maybe after beta).
- Scanning receipts or importing from emails.
- Any use of images from store websites.
