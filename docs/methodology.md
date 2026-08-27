# Methodology

## Research question

How reliably can locally hosted vision-language models produce machine-readable, semantically valid responses for a controlled image dataset under consistent prompts and generation settings?

The acceptance bar is intentionally higher than “the model produced an answer.” A production candidate must handle images, terminate normally, obey a stable contract, distinguish observation from speculation, and agree with expert labels.

## Experimental controls

- One model request at a time.
- One immutable prompt per run.
- Identical image files across model comparisons.
- `temperature: 0` for the current structured benchmark.
- `num_predict: 512` for the compact schema.
- Non-streaming responses for atomic persistence.
- No automatic retries.
- Raw responses preserved unchanged.
- No diagnostic postprocessing or repair.

The included prompt and recorded artifacts support **Case study: FDM 3D-printing defect diagnosis**. The benchmark design itself is dataset-agnostic; other visual evaluation tasks can use their own versioned prompt, schema, validator, and annotations.

## Procedure

1. Confirm the Ollama service and exact model name.
2. Enumerate supported images and optionally select one smoke-test case.
3. Capture the prompt verbatim.
4. Send the image, prompt, schema, and generation options to `/api/chat`.
5. Measure client-observed wall-clock duration.
6. Capture Ollama's termination and token-timing metadata.
7. Validate the literal assistant content.
8. Persist the full record, including failures.
9. Continue only after persistence completes.

## Structured-output contract

The schema deliberately contains observation and classification fields only. It excludes causes, temperatures, printer settings, and recommendations. Evidence must remain visual; short diagnosis fields act as labels rather than prose reports.

JSON Schema constrains syntax and selected values, while local validation enforces exact evidence count, uniqueness, label length, and simple semantic exclusions.

## Why failed outputs are retained

Discarding or repairing invalid responses would inflate apparent performance. Keeping them supports auditability, regression analysis, parser testing, and honest first-attempt success rates.

## Ground truth and accuracy

The local `ground_truth.json` is currently a labeling workspace, not a completed expert reference. Consequently:

- no accuracy, precision, recall, or F1 score is claimed;
- `valid_diagnosis` means contract-valid, not diagnostically correct;
- defect-confusion findings are qualitative observations from manual review;
- future accuracy evaluation must use versioned expert annotations and a defined taxonomy.

This distinction is central: **successful structured output compliance does not imply diagnostic accuracy.**

## Threats to validity

- Single images may not expose the base, reverse face, scale, or print orientation.
- Photo lighting, focus, viewpoint, and background can affect predictions.
- Hardware was not recorded, so latency comparisons apply only to this test environment.
- Model and Ollama versions can alter templating, preprocessing, and constrained decoding.
- Prompt and schema requirements are not identical: the prompt requests broader technical detail, while the compact schema isolates visual diagnosis.
- Phrase-based semantic checks catch obvious leakage but cannot establish truth.

## Future evaluation design

A production-oriented next phase should define a defect ontology, annotate multiple views with expert adjudication, record environmental metadata, measure class-level performance and abstention, and separate detection, classification, severity, and remediation into independently scored tasks.
