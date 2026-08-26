# Results

## Scope

This document summarizes only artifacts present in the local project. It does not infer missing hardware details or claim accuracy against unfinished ground truth.

## Model comparison

| Model | Recorded runs used | Approximate duration | Thinking behavior | Structured Outputs | Main observed problems | Conclusion |
|---|---:|---:|---|---|---|---|
| `qwen3-vl:8b` | 1 smoke test | 445.994 s | 12,707 characters in `message.thinking`; empty `message.content` | Not tested in that run | Exhausted generation budget; `done_reason: length`; no final diagnosis | Unsuitable in its tested thinking configuration |
| `printsherpa-qwen3vl8b-instruct` | 1 smoke test | 445.878 s | No separate thinking field, but a literal `<think>` block leaked into content | Not tested in that run | Exhausted budget; renderer/parser change did not create true instruct behavior | Failed experiment; retained as an engineering lesson |
| `qwen3-vl:8b-instruct` | 10-case comparable run | 640.336 s total; 64.034 s mean; 49.342–71.348 s | No thinking content in official instruct tests | API accepted JSON Schema | 0/10 passed the hardened validator; 6 semantic rejections and 4 `length` stops; qualitative class confusion | Best API compatibility tested, but not reliable enough as a sole diagnostic engine |
| `minicpm-v:8b` | 2 single-case tests | 31.687–37.386 s; 34.537 s mean | No thinking content | API accepted JSON Schema in both runs | 0/2 passed semantic validation; causal/speculative evidence and weak labels | Faster in these samples, but output quality remained insufficient |

Durations are client-observed and hardware-specific. Hardware information was not recorded.

## Qwen ten-case run

| Metric | Value |
|---|---:|
| Cases | 10 |
| Valid diagnoses | 0 |
| Invalid outputs | 10 |
| Runtime errors | 0 |
| `done_reason: stop` | 6 |
| `done_reason: length` | 4 |
| Total duration | 640.336 s |
| Mean duration | 64.034 s |

The six normally terminated responses failed semantic validation because evidence included causal or parameter language. The four length-limited responses were preserved and invalidated without retry.

## Structured-output experiment

Before semantic rules were hardened, one Qwen structured response completed in 69.373 seconds, parsed successfully, and met the structural schema. Manual inspection nevertheless found duplicated labels, causal claims inside evidence, and questionable diagnostic content. This motivated the stricter validator.

After hardening, a repeat of the same case completed in 49.762 seconds but was correctly marked `invalid_output`. This illustrates the central result:

> **Successful structured output compliance does not imply diagnostic accuracy.**

## Qualitative diagnostic findings

Manual review identified recurring confusion among stringing, spaghetti failure, warping, structural collapse, and layer adhesion or generic visible-layer artifacts. Models also generated unsupported process explanations involving temperature, speed, flow, and calibration. These observations are not accuracy metrics and require confirmation against completed expert ground truth.

## Interpretation

The experiments demonstrated local deployability, vision API compatibility, structured decoding, and auditable failure handling. They did not demonstrate production-grade visual reliability. A safe PrintSherpa design should avoid treating these models as a sole authority until expert-labeled evaluation establishes acceptable accuracy and calibration.
