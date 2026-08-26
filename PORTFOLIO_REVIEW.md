# Portfolio Publication Review

## Review outcome

The source code and documentation are prepared for a public portfolio repository, subject to a final staged-file review after Git is initialized. The working directory still contains private/local artifacts by design; they were not deleted and must remain excluded.

No inference was executed during this portfolio pass. Ollama, installed models, prompts, source images, raw results, and `ground_truth.json` were not modified.

### Final publication-audit correction

The final audit corrected one factual phrase in `README.md`: “checked-in ground truth” was replaced with “local ground-truth workspace” because the private `ground_truth.json` is intentionally ignored and should not be part of the public repository. No metrics, experimental conclusions, code behavior, or private artifacts changed.

## Files created

- `.gitignore` — excludes private images, complete local results, private ground truth, caches, editor files, logs, and local configuration.
- `LICENSE` — MIT license for benchmark code and documentation.
- `ground_truth.example.json` — synthetic public annotation template; it contains no real label.
- `docs/architecture.md` — real component boundaries, data flow, persistence, failure states, and portability.
- `docs/methodology.md` — research question, controls, procedure, ground-truth status, and threats to validity.
- `docs/results.md` — comparison based only on recorded artifacts.
- `docs/portfolio-summary.md` — short CV version and extended project-page version.
- `examples/qwen-valid-result.example.json` — sanitized, shortened illustrative Qwen artifact.
- `examples/minicpm-invalid-result.example.json` — sanitized, shortened illustrative MiniCPM-V failure artifact.
- `PORTFOLIO_REVIEW.md` — this publication checklist.

## Files modified

- `README.md` — replaced the original local setup notes with a professional English portfolio README.
- `benchmark.ps1` — removed the hard-coded private image path; inputs now resolve from an explicit argument, `PRINTSHERPA_IMAGES_DIR`, or repository-local `images/`. Added two focused comments explaining the schema and non-rewriting semantic guard.
- `benchmark.py` — made input, prompt, and result defaults resolve portably from the script directory or `PRINTSHERPA_IMAGES_DIR`. Added equivalent focused comments.
- `images/README.md` — removed the private dataset path and documented safe local-data usage.

The inference request, JSON Schema, generation options, validation rules, sequential execution, and no-retry behavior were not changed during this portfolio pass.

## Files intentionally left unchanged

- `prompts/prompt_v2.txt`
- `ground_truth.json`
- every file under `results/`
- every original test image outside this repository
- `modelfiles/printsherpa-qwen3vl8b-instruct.Modelfile`

## Information that should not be uploaded

### Complete local results

`results/*.json` contains raw model text, absolute local paths, prompts, timing metadata, and full Ollama responses. These files are valuable audit evidence but are not suitable for indiscriminate publication. `.gitignore` excludes them while preserving `results/.gitkeep`.

### Real test images

The source dataset may reveal private content, origin metadata, or licensing constraints. Image extensions are ignored globally, and `images/README.md` is explicitly retained.

### Local ground truth

`ground_truth.json` is excluded. Publish a reviewed and licensed annotation set only after confirming image rights, taxonomy, reviewer consent, and whether labels reveal proprietary PrintSherpa knowledge.

### Machine and user identifiers

Absolute paths such as local drive locations and user-profile directories must not be committed. A scan of the intended public files found no project-specific drive path or Windows username. Sanitized examples use `/data/fdm-test-images/...`.

### Raw responses and hashes

Raw responses may contain unintended or sensitive text and should be reviewed individually before publication. Local file hashes and model-layer digests add little portfolio value and may expose environment details; none were added to the public documentation.

## Validation completed

- `benchmark.ps1` parses successfully with the PowerShell language parser.
- All public example JSON and `ground_truth.example.json` parse successfully.
- Intended public files contain no known personal drive path or username.
- Metrics in `docs/results.md` were calculated from existing result artifacts only.
- Hardware is explicitly marked as unavailable rather than inferred.
- Results make no accuracy claim because expert ground truth is unfinished.

Python could not be executed in the current environment because no Python interpreter is installed. Its changes are small, mirrored from the validated PowerShell runner, and should receive syntax and smoke tests on a machine with Python 3 before publication.

## Required before GitHub

1. Initialize Git only when ready, then inspect `git status --ignored` and the exact staged set.
2. Confirm that no file under `results/`, no real image, and no `ground_truth.json` is staged.
3. Run `python -m py_compile benchmark.py` and a non-inference `--list` smoke test on a Python 3 environment.
4. Decide whether the experimental Modelfile adds useful context or unnecessary confusion; it is documented as a failed experiment.
5. Replace the generic MIT copyright holder if a personal or company legal name is preferred.
6. Confirm rights to publish `prompt_v2.txt`, the PrintSherpa name, model-generated excerpts, and any future dataset annotations.
7. Optionally add CI tests for schema validation and sensitive-path scanning.
8. Add hardware and runtime metadata only after retrieving it from a reproducible run manifest.

## Publication readiness

**Conditionally ready.** The intended public source set is documented, portable, and sanitized. It should not be pushed until the ignored/staged-file audit and Python validation above are completed. The presence of private artifacts in the working directory is acceptable only because they are excluded; Git staging must be checked carefully before the first commit.
