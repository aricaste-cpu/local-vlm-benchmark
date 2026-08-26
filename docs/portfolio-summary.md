# Portfolio Summary

## A. CV / portfolio version

Built a reproducible local benchmark for evaluating Ollama vision-language models on FDM 3D-print defect diagnosis. Implemented sequential GPU-safe execution, JSON Schema constrained outputs, semantic validation, raw-response auditing, and latency/error reporting; the evaluation demonstrated that structured-output compliance alone does not establish production diagnostic accuracy.

## B. Project-page version

PrintSherpa Vision Benchmark is a Windows-first, dependency-light evaluation harness for testing whether locally hosted multimodal models can diagnose FDM 3D-print failures reliably enough for production. It processes images sequentially through Ollama, applies an external versioned prompt and JSON Schema, records full API responses and timing, and validates both machine-readable structure and simple semantic quality rules without repairing model output.

The project evaluated Qwen3-VL thinking and instruct variants alongside MiniCPM-V. The official instruct model solved the original runaway-thinking failure and supported constrained vision output, while MiniCPM-V produced faster responses in the two recorded samples. However, the models continued to confuse defect categories and introduce unsupported causes or printer parameters. The work therefore documents a negative but valuable engineering result: local inference and valid JSON are necessary integration milestones, but neither proves that a model is accurate or safe enough to act as the sole diagnostic engine.

The benchmark is designed for extension with expert-labeled datasets, additional local models, multi-view images, and formal accuracy and calibration metrics.

## Hardware used

Hardware details were not captured in the project artifacts. Add CPU, GPU, VRAM, RAM, operating-system build, Ollama version, model digest, and accelerator/runtime configuration before presenting latency as a reproducible hardware benchmark.
