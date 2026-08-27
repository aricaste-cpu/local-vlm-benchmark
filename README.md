# Local VLM Benchmark

A reproducible benchmark for evaluating locally hosted vision-language models across image datasets with consistent prompts, Structured Outputs, semantic validation, and performance metrics.

Local VLM Benchmark sends image cases to models hosted by [Ollama](https://ollama.com/), captures complete API responses, measures inference time, enforces a JSON Schema, and validates whether each response is usable by downstream software. It supports repeatable comparisons between models, prompts, datasets, and runtime configurations without changing source images or repairing model output.

> **Successful structured output compliance does not imply diagnostic accuracy.**

## What this project evaluates

A useful multimodal model must do more than produce fluent text: it must follow a stable response contract, identify visible evidence consistently, avoid unsupported explanations, terminate correctly, and fail transparently when uncertain.

This benchmark separates API compatibility, Structured Output compliance, semantic quality, latency, termination behavior, and—once expert labels exist—task accuracy. It records enough request, response, timing, and validation context to compare local VLMs and configurations reproducibly.

## Case study: FDM 3D-printing defect diagnosis

The included prompt, examples, and recorded findings use FDM defect diagnosis as one demanding visual case study. Stringing, spaghetti failure, warping, layer defects, and structural collapse can look similar from a single view, making the dataset useful for testing evidence quality and uncertainty. FDM is an example application, not the benchmark's exclusive purpose; other datasets can supply their own prompt, schema, semantic rules, and ground truth.

## Architecture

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

## Technology

- Ollama local HTTP API (`POST /api/chat`)
- PowerShell 5.1+ runner for native Windows use
- Python 3 runner using only the standard library
- Vision-language models distributed through Ollama
- JSON Schema structured outputs
- Deterministic generation (`temperature: 0`)
- JSON result artifacts with explicit validation states

No Python packages are required.

## Models evaluated

- `qwen3-vl:8b`
- `qwen3-vl:8b-instruct`
- `minicpm-v:8b`
- Experimental local renderer/parser variant `qwen3vl8b-renderer-experiment`, retained only to document why renderer changes do not replace instruct-trained weights

The repository does not download models automatically.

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

## Structured outputs

The current request uses a closed JSON Schema with fields for global geometry, the principal structural anomaly, exactly three visual observations, a short primary diagnostic label, visual confidence, up to three unique secondary labels, and one short alternative label or `null`.

```json
{
  "temperature": 0,
  "num_predict": 512
}
```

The image context is not reduced. The complete schema and generation settings are embedded in every result artifact.

## Validation

A response is accepted only if it is pure JSON, has exactly the required fields and types, contains exactly three evidence strings, uses allowed enum values, respects label length and uniqueness rules, avoids causal or prescriptive language in evidence, and finishes with `done_reason: stop`.

Invalid responses are preserved unchanged and marked `invalid_output`. Transport or API failures are marked `error`. The benchmark never invents, rewrites, or repairs a diagnosis.

## Recorded performance

The comparable ten-image Qwen run took **640.336 seconds total**, averaging **64.034 seconds per image**. All ten responses were rejected by the current validation: six for semantic violations and four after reaching the generation limit. Two MiniCPM-V single-case trials took **31.687–37.386 seconds** and both were rejected semantically.

Earlier experiments are documented in [docs/results.md](docs/results.md). Hardware details were not captured, so these latency measurements must not be generalized across systems.

## Main findings

- Original `qwen3-vl:8b` consumed its generation budget in `message.thinking`, returned empty final content, and stopped with `done_reason: length`.
- Changing only the local Qwen renderer/parser moved reasoning into `message.content`; it did not create a reliable instruct model.
- Official `qwen3-vl:8b-instruct` eliminated the thinking-output failure and supported vision plus JSON Schema.
- Structured generation reduced output size and latency substantially, but semantic compliance remained inconsistent.
- MiniCPM-V accepted the same schema and was faster in the two recorded trials, but both outputs violated the semantic evidence rules.
- Manual review found confusion among stringing, spaghetti failure, warping, structural failure, and layer defects.
- Machine-readable output can still be visually wrong, overconfident, internally inconsistent, or unsupported by the image.

No accuracy percentage is reported because the local ground-truth workspace is not yet expert-labeled and is intentionally excluded from the public repository.

## Engineering decisions

- **Sequential execution:** predictable GPU utilization and comparable timing.
- **External immutable inputs:** prompts and images remain independent of code.
- **Raw-response retention:** failures remain auditable.
- **No repair pipeline:** validation measures the model, not a postprocessor.
- **Schema plus semantic checks:** syntax alone is insufficient for production integration.
- **Explicit failure states:** `valid`, `invalid_output`, and `error` distinguish model quality from runtime reliability.
- **Standard-library implementations:** minimal setup and no unnecessary dependencies.
- **Private data by default:** real images, results, and local ground truth are ignored by Git.

## Requirements

- Windows with PowerShell 5.1+, or Python 3
- A running local Ollama server at `http://127.0.0.1:11434`
- A locally installed vision model
- Test images stored in `images/` or an external directory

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
├── prompts/prompt_v2.txt
├── images/                  # private images ignored; README retained
├── results/                 # local full results ignored
├── examples/                # sanitized public artifacts
├── docs/
├── modelfiles/              # reproducibility artifact for a failed experiment
├── ground_truth.example.json
├── .gitignore
└── PORTFOLIO_REVIEW.md
```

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
- Add automated tests for schema and validator edge cases.

## License

Copyright © 2026 aricaste. All rights reserved.

This repository is publicly available for portfolio and demonstration purposes. No permission is granted to copy, modify, distribute, or use the source code without prior authorization.
