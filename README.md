# Local VLM Benchmark

**A dependency-light benchmark for evaluating local vision-language models (VLMs) on image datasets under repeatable conditions.**

Local VLM Benchmark runs the same images, prompt, JSON Schema, and generation settings against models served by [Ollama](https://ollama.com/). It records raw REST API responses, validates structure and semantic constraints, measures latency and termination behavior, and preserves failures without repairing model output.

| At a glance | Details |
|---|---|
| **Purpose** | Reproducible comparison of locally hosted VLMs on controlled image datasets |
| **Core stack** | Python 3.10+, PowerShell 5.1+, Ollama REST API, JSON Schema |
| **Evaluation signals** | Structured-output compliance, semantic validity, latency, termination, and errors |
| **Execution model** | Sequential, one image and one request at a time |
| **Included case study** | FDM 3D-printing defect diagnosis |
| **Dependencies** | Python standard library only; no PowerShell modules required |

> **Successful structured output compliance does not imply diagnostic accuracy.**

## Problem

A useful multimodal model must do more than produce fluent text: it must follow a stable response contract, identify visible evidence consistently, avoid unsupported explanations, terminate correctly, and fail transparently when uncertain.

Ad hoc model tests are difficult to compare: prompts drift, requests use different settings, invalid output gets silently repaired, and successful JSON is easily mistaken for a correct answer. This benchmark fixes the evaluation conditions and keeps unsuccessful first attempts, making model and configuration differences auditable.

It separates API compatibility, Structured Output compliance, semantic quality, latency, termination behavior, and—once expert labels exist—task accuracy. Each result retains the request contract, prompt, raw response, timing, validation state, and failure reason needed to reproduce or review a comparison.

## Case study: FDM 3D-printing defect diagnosis

The included prompt, examples, and recorded findings use FDM defect diagnosis as one demanding visual case study. Stringing, spaghetti failure, warping, layer defects, and structural collapse can look similar from a single view, making the dataset useful for testing evidence quality and uncertainty. FDM is an example application, not the benchmark's exclusive purpose; other datasets can supply their own prompt, schema, semantic rules, and ground truth.

## Architecture and data flow

```mermaid
flowchart LR
    A[External image dataset] --> B[Sequential benchmark runner]
    C[External prompt file] --> B
    D[JSON Schema] --> B
    B --> E[Ollama /api/chat]
    E --> F[Raw model response]
    F --> G[Structural and semantic validation]
    G --> H[Per-case JSON result]
    H --> I[Optional offline aggregation]
```

Each image is processed only after the previous request has completed, preventing concurrent GPU load. Source images are read in place and are never renamed, copied, moved, or modified. The current runners write per-case files; the recorded global summary was produced as a separate aggregation step. See [docs/architecture.md](docs/architecture.md) for the component-level design.

## Technical scope

- Ollama local HTTP API (`POST /api/chat`)
- PowerShell 5.1+ runner for native Windows use
- Python 3.10+ runner using only the standard library
- Local vision-language model inference through Ollama
- JSON Schema structured outputs
- Deterministic generation (`temperature: 0`)
- JSON result artifacts with explicit validation states
- Defensive error handling for API, transport, parsing, validation, filesystem, and timeout failures
- Git/GitHub-oriented separation of public examples from ignored local datasets and raw results

No Python packages are required.

## Models evaluated

- `qwen3-vl:8b`
- `qwen3-vl:8b-instruct`
- `minicpm-v:8b`
- Experimental local renderer/parser variant `qwen3vl8b-renderer-experiment`, retained only to document why renderer changes do not replace instruct-trained weights

The repository does not download models automatically.

## Key features

- **Controlled comparisons:** the same ordered dataset, prompt, schema, and generation options can be reused across models.
- **Two equivalent runners:** native PowerShell for Windows workflows and a Python standard-library implementation.
- **Structured Outputs:** the JSON Schema is sent through Ollama's `/api/chat` `format` field.
- **Two-stage validation:** exact structural checks plus explicit semantic guardrails for visual evidence and labels.
- **Auditable failures:** raw responses and validation reasons are retained; outputs are never rewritten to pass.
- **Performance measurement:** client-observed duration and Ollama timing/termination metadata are stored per case.
- **Operational predictability:** sequential execution avoids overlapping local GPU requests; there are no automatic retries.
- **Portable data handling:** images can remain outside the repository and are read in place.

## Benchmark flow

1. Discover supported images (`.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`) case-insensitively.
2. Load one external prompt and reuse its exact content for every selected case.
3. Verify that Ollama responds and the requested model exists.
4. Base64-encode one image in memory.
5. Send one non-streaming `/api/chat` request with `think: false`, the JSON Schema, and generation options.
6. Preserve the raw Ollama response and timing metadata.
7. Parse and validate the model's literal output without repairing it.
8. Write one JSON artifact before continuing to the next image.

There are no automatic retries.

## Structured Outputs and validation

The current request uses a closed JSON Schema with fields for global geometry, the principal structural anomaly, exactly three visual observations, a short primary diagnostic label, visual confidence, up to three unique secondary labels, and one short alternative label or `null`.

```json
{
  "temperature": 0,
  "num_predict": 512
}
```

The image context is not reduced. The complete schema and generation settings are embedded in every result artifact.

A response is accepted only if it is pure JSON, has exactly the required fields and types, contains exactly three evidence strings, uses allowed enum values, respects label length and uniqueness rules, avoids causal or prescriptive language in evidence, and finishes with `done_reason: stop`.

Invalid responses are preserved unchanged and marked `invalid_output`. Transport or API failures are marked `error`. The benchmark never invents, rewrites, or repairs a diagnosis.

## Experimental results

| Evaluation | Cases | Valid | Invalid | Client-observed latency | Main failure signal |
|---|---:|---:|---:|---:|---|
| `qwen3-vl:8b-instruct`, comparable run | 10 | 0 | 10 | 640.336 s total; 64.034 s mean | 6 semantic rejections; 4 `length` stops |
| `minicpm-v:8b`, single-case trials | 2 | 0 | 2 | 31.687–37.386 s; 34.537 s mean | Causal/speculative evidence and weak labels |

These are negative experimental results, not hidden setup failures: the benchmark exposed structural compliance problems, unsupported reasoning, generation-limit failures, latency differences, and output-quality limitations. Earlier renderer and thinking experiments are documented in [docs/results.md](docs/results.md).

Hardware details were not captured, so these latency measurements describe this recorded environment only and must not be generalized across systems.

## Main findings

- Original `qwen3-vl:8b` consumed its generation budget in `message.thinking`, returned empty final content, and stopped with `done_reason: length`.
- Changing only the local Qwen renderer/parser moved reasoning into `message.content`; it did not create a reliable instruct model.
- Official `qwen3-vl:8b-instruct` eliminated the thinking-output failure and supported vision plus JSON Schema.
- Structured generation reduced output size and latency substantially, but semantic compliance remained inconsistent.
- MiniCPM-V accepted the same schema and was faster in the two recorded trials, but both outputs violated the semantic evidence rules.
- Manual review found confusion among stringing, spaghetti failure, warping, structural failure, and layer defects.
- Machine-readable output can still be visually wrong, overconfident, internally inconsistent, or unsupported by the image.

No accuracy percentage is reported because the local ground-truth workspace is not yet expert-labeled and is intentionally excluded from the public repository.

## Engineering decisions and demonstrated competencies

- **Sequential execution:** predictable GPU utilization and comparable timing.
- **External immutable inputs:** prompts and images remain independent of code.
- **Raw-response retention:** failures remain auditable.
- **No repair pipeline:** validation measures the model, not a postprocessor.
- **Schema plus semantic checks:** syntax alone is insufficient for production integration.
- **Explicit failure states:** `valid`, `invalid_output`, and `error` distinguish model quality from runtime reliability.
- **Standard-library implementations:** minimal setup and no unnecessary dependencies.
- **Private data by default:** real images, results, and local ground truth are ignored by Git.

Together, these choices demonstrate practical work with Python, PowerShell, REST APIs, Ollama-hosted VLMs, JSON Schema Structured Outputs, data validation, reproducible benchmarking, defensive error handling, performance measurement, and Git/GitHub repository hygiene.

## Requirements and installation

- Windows with PowerShell 5.1+, or Python 3.10+
- A running local Ollama server at `http://127.0.0.1:11434`
- A locally installed vision model
- Test images stored in `images/` or an external directory

Clone the repository and enter it:

```powershell
git clone https://github.com/aricaste-cpu/local-vlm-benchmark.git
Set-Location .\local-vlm-benchmark
```

Install [Ollama](https://ollama.com/), then install a compatible vision model separately. The benchmark deliberately does not download models or start the Ollama service. For example:

```powershell
ollama pull qwen3-vl:8b-instruct
```

No `pip install`, virtual environment, or PowerShell module installation is required.

Both runners default to `qwen3-vl:8b-instruct`; use `-Model` or `--model` to select another installed model.

## Usage

Keep private images outside the repository when possible:

```powershell
$env:LOCAL_VLM_IMAGES_DIR = '..\datasets\fdm-test-images'
```

List cases without inference:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\benchmark.ps1 -List
```

Run one case first:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\benchmark.ps1 `
  -ImagesDir '..\datasets\fdm-test-images' `
  -Only 1.png `
  -Model qwen3-vl:8b-instruct `
  -PromptFile .\prompts\prompt_v2.txt
```

Run all detected cases sequentially:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\benchmark.ps1 `
  -ImagesDir '..\datasets\fdm-test-images' `
  -Model qwen3-vl:8b-instruct
```

Python exposes equivalent options:

```powershell
python benchmark.py --images-dir '..\datasets\fdm-test-images' `
  --only 1.png --model qwen3-vl:8b-instruct
```

Both runners return a non-zero exit code when one or more cases fail validation. That behavior makes failed comparisons visible in scripts and CI rather than treating invalid model output as success.

## Result format

Each image produces one JSON file in `results/`, named from the image stem, a timestamp, and a random identifier so that earlier results are not overwritten. The artifact includes:

| Field group | Recorded information |
|---|---|
| Input identity | Model name, image name/path, prompt, start time |
| Request contract | Endpoint, streaming/thinking flags, JSON Schema, generation options |
| Model output | Literal response, parsed structure when valid, thinking field, full Ollama response |
| Performance | Client-observed duration plus Ollama-provided timing and token metadata |
| Validation | `output_status`, `valid_diagnosis`, `done_reason`, error, invalidation reasons |

`output_status` is `valid` when every check passes, `invalid_output` when Ollama responded but generation or validation failed, and `error` when no usable model response was returned. See the sanitized [valid Qwen example](examples/qwen-valid-result.example.json) and [invalid MiniCPM-V example](examples/minicpm-invalid-result.example.json).

## Methodology

Comparisons use one request at a time, an immutable prompt per run, identical source images, `temperature: 0`, `num_predict: 512`, non-streaming responses, no retries, and no output repair. The runner measures wall-clock duration, records Ollama metadata, validates the literal assistant content, persists the full case record, and only then proceeds to the next image.

This design improves repeatability but does not claim bit-for-bit determinism across hardware, Ollama versions, or model builds. Full controls and threats to validity are documented in [docs/methodology.md](docs/methodology.md).

## Extending the benchmark

### Add a model

Install it manually with Ollama, confirm its exact name with `ollama list`, then pass that name through `-Model` or `--model`. Always run one compatibility case before a full comparison. Models are never pulled by the benchmark.

### Add test cases

Add supported files to a private dataset directory and create matching expert labels in your local `ground_truth.json`. Use [ground_truth.example.json](ground_truth.example.json) as the public schema example. Numeric filenames are processed in natural order.

### Change the prompt

Create another file under `prompts/` and select it with `-PromptFile` or `--prompt-file`. Keep each benchmark run tied to one immutable prompt version; its full content is stored with every result.

## Repository structure

```text
local-vlm-benchmark/
├── benchmark.ps1
├── benchmark.py
├── prompts/                 # external, versionable evaluation prompts
├── images/                  # private images ignored; usage note retained
├── results/                 # raw local results ignored; .gitkeep retained
├── examples/                # sanitized public result artifacts
├── docs/                    # architecture, methodology, results, portfolio summary
├── modelfiles/              # reproducibility artifact for a failed experiment
├── ground_truth.example.json
└── .gitignore
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

The regression tests run both runners against a simulated Ollama on `127.0.0.1`. No model is loaded, so they are not benchmark results and say nothing about model quality. PowerShell tests are skipped when the corresponding shell is unavailable.

## Limitations

- Expert ground truth is incomplete, so the project reports compliance and qualitative failure modes rather than accuracy scores.
- Single-view images can be ambiguous.
- Latency depends heavily on unrecorded hardware and Ollama runtime settings.
- The prompt asks for broader diagnostic detail than the compact schema exposes. This tension can increase invalid outputs.
- Transparent phrase rules catch obvious semantic leakage but cannot establish truth.
- `temperature: 0` improves repeatability but does not guarantee identical output across runtime versions or hardware.

## Next steps

- Produce expert-reviewed, versioned ground truth with an explicit FDM defect taxonomy.
- Record GPU, CPU, RAM, Ollama version, model digest, and runtime configuration per run.
- Add run manifests and automatically generated summaries.
- Add accuracy, per-class precision/recall, calibration, abstention, and inter-rater agreement metrics.
- Evaluate multi-view inputs and image-quality controls.
- Compare specialist fine-tunes and hybrid vision plus rule-based systems.
- Extend automated tests to more schema and validator edge cases.

## License

Copyright © 2026 aricaste. All rights reserved.

This repository is publicly available for portfolio and demonstration purposes. No permission is granted to copy, modify, distribute, or use the source code without prior authorization.
