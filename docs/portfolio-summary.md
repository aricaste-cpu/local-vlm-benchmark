# Portfolio Summary

## A. CV / portfolio version

Built a reproducible benchmark for comparing locally hosted vision-language models across image datasets. Implemented sequential GPU-safe execution, JSON Schema Structured Outputs, semantic validation, raw-response auditing, and latency/error reporting; the evaluation demonstrates that structured-output compliance alone does not establish task accuracy.

## B. Project-page version

Local VLM Benchmark is a Windows-first, dependency-light evaluation harness for comparing locally hosted multimodal models on controlled image datasets. It processes images sequentially through Ollama, applies an external versioned prompt and JSON Schema, records full API responses and timing, and validates both machine-readable structure and transparent semantic quality rules without repairing model output.

In **Case study: FDM 3D-printing defect diagnosis**, the project evaluated Qwen3-VL thinking and instruct variants alongside MiniCPM-V. The official instruct model solved the original runaway-thinking failure and supported constrained vision output, while MiniCPM-V produced faster responses in the two recorded samples. However, the models continued to confuse defect categories and introduce unsupported causes or printer parameters. The work therefore documents a negative but valuable engineering result: local inference and valid JSON are necessary integration milestones, but neither proves that a model is accurate or safe enough for an application.

The benchmark is designed for extension with expert-labeled datasets, additional local models, multi-view images, and formal accuracy and calibration metrics.

## Hardware used

Hardware details were not captured in the project artifacts, so the recorded latencies are not a reproducible hardware benchmark. CPU, GPU, VRAM, RAM, operating-system build, Ollama version, model digest, and accelerator/runtime configuration are unknown for these runs.
