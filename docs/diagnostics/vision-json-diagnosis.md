# Vision JSON diagnosis

Production defaults remain unchanged: output budget 256, context 1024, existing prompt and preprocessing. No malformed JSON repair was added. The existing parser accepts fences and prose surrounding a complete JSON object; it does not complete truncated JSON.

The original six-scenario report did not retain raw content or completion metrics on parse failure. A JSONDecodeError alone cannot distinguish empty, truncated, invalid, or wrapped output. Historical causes must not be inferred from scenario names.

## Instrumentation and reporting

- Gateway logs content length, JSON classification, completion status/reason, timings and actual generated token count. No images, thinking, prompts, model values, or upstream error messages are logged.
- `ASSORTI_VISION_DEBUG=1` enables a maximum 512-character syntax-only preview. All words, string values and numbers are redacted. This is a local diagnostic aid, not a raw content dump.
- Truncation is confirmed only by Ollama's `done_reason=length`. Syntax-based classification alone is a suspicion. Empty output is classified separately.
- Parse failures retain timing and token evidence in benchmark rows. Transport/model errors are separate from JSON failures.
- Failed baseline comparisons are explicitly unavailable (`changed_vs_baseline: null`). Successful variants are compared pairwise across all declared and returned fields, including nulls and omitted keys.
- Syntactic JSON validity, required-key completeness, uncertainty, and disagreements with supplied human-reviewed ground truth are separate measures. Null does not prove a value incorrect. Missing keys are recorded separately from null values.

## Reproduction

Run with `DEBUG=false PYTHONPATH=backend .venv/bin/python scripts/benchmark_ollama_local.py` and these arguments:

```text
--run --vision-experiments --image /path/to/garment.jpg --json-out /tmp/vision-experiments.json
--run --token-validation-runs 3 --garment-images /path/to/a.jpg /path/to/b.jpg --ground-truth /path/to/review.json --json-out /tmp/vision-tokens.json
```

Ground truth is a JSON object keyed by image filename with reviewed fields such as bucket, layer_role, material, sleeve, neckline, length, pattern and accents. Omit fields without a reliable judgment. Review material composition cautiously; an image often cannot establish fiber content.

Use multiple garment categories, lengths, patterns, textures and image sizes. A valid response on a single image is insufficient evidence for changing production limits. Timings from overlapping local runs are diagnostic only and should not be used for performance comparisons.

## Initial synthetic measurement

Production prompt, configured `qwen3-vl:2b-instruct`, one blank synthetic image, one run per budget:

| Budget | Generated tokens | Completion reason | JSON |
| --- | --- | --- | --- |
| 256 | 172 | stop | valid |
| 192 | 176 | stop | valid |
| 160 | 160 | length | truncated |

This demonstrates that the response does not reliably fit within 160 generated tokens even for this simple input. The model invented garment details on a blank image; these runs do not establish semantic accuracy. The prompt also generated an unrequested `Cues` key, so JSON validity is insufficient to establish contract adherence.

## Production scope

The mounted clothing-item API and background analysis jobs use the provider factory, `OllamaVisionProvider`, and the shared analyzer parser. The experiments use the same prompt, output format, temperature, token limit and parser, but their `current` case sends the original image directly. Production normalizes the Vision image to a longest edge of 768. Therefore the experiment named `current` is not an exact production preprocessing baseline. The separate token-validation path uses production normalization.

An older `GarmentVisionService` also exists, but its `app.api.clothing` router is not mounted in `main.py`. It uses a different schema and model; it is not the path measured here.

## Supplied garment: production preprocessing

One run each on the supplied `04772220800-e1.jpg`, normalized from 2048×3072 to 511×768:

| Budget | Generated tokens | Completion reason | JSON |
| --- | --- | --- | --- |
| 256 | 172 | stop | valid |
| 192 | 172 | stop | valid |
| 160 | 160 | length | truncated (445 characters) |

Both complete responses were identical. They classified a black sleeveless mini dress with crew neckline, slim fit, base layer role, satin material, smooth texture, solid pattern, medium pattern scale, and no accents. They returned a scalar `conf: 0.98` and copied the `Cues` instruction into an unexpected output key.

Visual review by the coding agent (not human-reviewed ground truth):

| Field | Assessment |
| --- | --- |
| Dress vs top | Dress is supported by the connected bodice and skirt. |
| Layer role | Standalone is plausible; base is not a demonstrated factual error. Needs the intended layering convention reviewed. |
| Material | Satin/fiber specificity is unsupported by the photograph alone; mark uncertain. |
| Sleeve | Sleeveless/cap-shoulder construction; sleeveless is plausible within the current vocabulary. |
| Neckline | Crew/round neckline is supported. |
| Length | Mini appears plausible from garment proportions; no wearer scale is available. |
| Pattern | Main panels appear solid, with an embellished/openwork waist panel. `solid` loses that detail, and `pattern_scale=medium` contradicts the prompt's condition for patterned garments. |
| Accents | No clear contrasting textile color; reflective waist embellishments need human review before calling silver/gold. |

The prompt's confidence contract is not met by a scalar. The extra `Cues` key is instruction copying. These are semantic/contract issues, separate from successful JSON parsing. No human-reviewed ground truth was supplied, so no accuracy percentage is asserted. See `vision-real-token-results.json` for measured completion evidence. No production Vision optimization is approved by these results.

## Six-scenario reproduction: exact observed failure modes

The supplied image reproduced **6 scenarios, 2 successes, 4 JSONDecodeError failures, 0 timeouts**.

| Scenario | Response characters | Ollama done | Finish reason | Generated tokens | Observed failure |
| --- | --- | --- | --- | --- | --- |
| current (256) | 1 | false | absent | absent | Incomplete JSON from an incomplete Ollama completion |
| compact_prompt (256) | 1 | false | absent | absent | Incomplete JSON from an incomplete Ollama completion |
| reduced_tokens_160 | 1 | false | absent | absent | Incomplete JSON from an incomplete Ollama completion |
| downscale_512_compact_prompt_tokens_128 | 383 | true | length | 128 | Confirmed output-budget truncation |

The first three are not empty, markdown-wrapped, prose-prefixed, transport failures, or demonstrated token-budget exhaustion. Ollama returned a nonterminal response envelope despite `stream=false`; the underlying reason for its nonterminal high-resolution-image behavior is not exposed by the response. Do not claim an internal Ollama/model root cause without server-side evidence. Their parsing failure is incomplete JSON, with completion status making the difference from the fourth failure explicit.

The 640-pixel production-prompt variant succeeded in **198 tokens**, exceeding 192. The 640-pixel compact-prompt variant succeeded in **138 tokens**, but returned invalid controlled-vocabulary values and types. Both successful outputs have baseline comparison unavailable, and pairwise comparison reports **13 changed fields**, including fields omitted by the previous comparison.

The compact result uses `scene="product photography"`, `subtype="sleeveless"`, `layer_role="top"`, `material="fabric"`, `sleeve="none"`, `neckline="round"`, `length="short"`, `fit="tight"`, and `accents="beaded waistband"`. These do not meet the production metadata vocabulary/type contract. The beaded waist observation is useful evidence, but putting it in a color-list field is incorrect. The production-prompt result uses scoop neckline versus crew in the normalized 768-pixel run, indicating semantic instability. See `vision-real-experiment-results.json` for retained bounded diagnostics, pairwise comparisons, and offline vocabulary checks.

## Recommendation and validation

Keep production defaults unchanged. The 160 limit fails even after production preprocessing; 192 fits this normalized image but fails to cover the observed 198-token response at 640 pixels. A budget of 256 is not sufficient to prevent the incomplete high-resolution completions, and changing it does not address the nonterminal-envelope issue. Use production preprocessing as the reference in future experiments, collect Ollama server/version evidence for incomplete envelopes, and evaluate a representative human-reviewed image set before changing prompts, resizing, or token limits.

Focused tests cover empty, truncated, invalid, wrapped/prose JSON and unexpected structure, missing fields versus uncertainty, completion metrics, failed baseline, full metadata differences, pairwise summary, invalid vocabulary, and semantic contradictions. Mobile files were not touched; TypeScript checks do not apply.

Final verification: **76 focused tests passed** across benchmark, Vision provider, garment analyzer, Ollama gateway, and garment analysis contract tests. Targeted Ruff import, unused-code, and bug-risk checks passed for the diagnostic helper and benchmark/test files. Live runs intentionally exit nonzero when individual scenarios fail; those failures are captured results, not test-suite failures.
