# Architecture

## System boundary

PrintSherpa Vision Benchmark is an offline evaluation harness. It does not train models, modify Ollama, or alter test images. Its boundary contains input discovery, request construction, sequential orchestration, validation, and result persistence. Model execution belongs to the local Ollama service.

## Components

### Input layer

- **Image directory:** private dataset, read in place.
- **Prompt file:** loaded once per run and reused verbatim.
- **CLI configuration:** model, Ollama URL, input path, output path, timeout, and optional single-file selection.

### Runner

`benchmark.ps1` is the primary Windows implementation. `benchmark.py` provides an equivalent standard-library implementation. Both discover files case-insensitively, sort numeric stems naturally, verify Ollama and the model, process one image at a time, encode bytes only in memory, apply identical schema and generation settings, and persist a result before continuing.

### Ollama adapter

Requests target `POST /api/chat` and contain one user message, one base64 image, `stream: false`, `think: false`, the JSON Schema in `format`, and generation settings `temperature: 0` and `num_predict: 512`. The full API object is preserved as `ollama_response`.

### Validation layer

Validation has two stages:

1. **Structural:** valid JSON, exact properties, types, cardinalities, enums, uniqueness, and length limits.
2. **Semantic guardrails:** transparent phrase checks reject obvious causes, corrective actions, temperatures, speeds, or explanatory alternatives where only visual observations or short labels are allowed.

The validator never mutates a response. A failed parse or rule produces `invalid_output` when an API response exists; transport failures produce `error`.

### Persistence layer

Each case writes an independent JSON artifact containing input identity, model, prompt, request settings, schema, generation options, raw text, parsed structured response when valid, timing, termination reason, validation state, errors, and the complete Ollama response.

The current scripts do not automatically create a run manifest or aggregate summary. The recorded ten-case summary was calculated after the run from its per-case artifacts; built-in aggregation remains a planned improvement.

## Data flow

```text
image + prompt + model configuration
              |
              v
       sequential runner
              |
              v
      Ollama local API
              |
              v
 raw response + runtime metadata
              |
              v
 structural/semantic validation
              |
              v
 immutable per-case result JSON
```

## Failure model

- **`valid`:** response completed with `stop` and passed every validator rule.
- **`invalid_output`:** Ollama returned content, but generation or validation failed.
- **`error`:** no usable model response was returned because of runtime, API, filesystem, or timeout failure.

No retry policy is implemented, because retries would change the sample count and obscure first-attempt reliability.

## Portability

No personal path is required. Input resolution follows explicit `-ImagesDir` / `--images-dir`, then `PRINTSHERPA_IMAGES_DIR`, then repository-local `images/`. PowerShell and Python use only platform or standard-library functionality.
