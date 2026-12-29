#!/usr/bin/env python3
"""Benchmark secuencial de modelos de visión servidos por Ollama."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_IMAGES_DIR = Path(os.environ["LOCAL_VLM_IMAGES_DIR"]) if os.environ.get("LOCAL_VLM_IMAGES_DIR") else SCRIPT_DIR / "images"
DEFAULT_MODEL = "qwen3-vl:8b-instruct"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
# Sent directly to Ollama's /api/chat `format` field.
RESPONSE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "geometria_global": {"type": "object", "additionalProperties": False, "properties": {"estado": {"type": "string", "enum": ["normal", "anomala"]}, "descripcion": {"type": "string"}}, "required": ["estado", "descripcion"]},
        "anomalia_estructural_principal": {"type": "string"},
        "evidencias": {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "string"}},
        "defecto_principal_mas_compatible": {"type": "string", "maxLength": 80},
        "confianza_visual": {"type": "string", "enum": ["baja", "media", "alta"]},
        "defectos_secundarios": {"type": "array", "maxItems": 3, "uniqueItems": True, "items": {"type": "string", "maxLength": 80}},
        "alternativa": {"oneOf": [{"type": "null"}, {"type": "string", "maxLength": 80}]},
    },
    "required": ["geometria_global", "anomalia_estructural_principal", "evidencias", "defecto_principal_mas_compatible", "confianza_visual", "defectos_secundarios", "alternativa"],
}
GENERATION_OPTIONS = {"temperature": 0, "num_predict": 512}


def validate_structured_response(text: str) -> dict:
    value = json.loads(text)
    if not isinstance(value, dict) or set(value) != set(RESPONSE_SCHEMA["required"]):
        raise ValueError("JSON estructurado: campos raíz ausentes o adicionales")
    geometry = value["geometria_global"]
    if not isinstance(geometry, dict) or set(geometry) != {"estado", "descripcion"}:
        raise ValueError("JSON estructurado: geometria_global inválida")
    if geometry["estado"] not in {"normal", "anomala"} or not isinstance(geometry["descripcion"], str):
        raise ValueError("JSON estructurado: estado o descripcion inválidos")
    for name in ("anomalia_estructural_principal", "defecto_principal_mas_compatible"):
        if not isinstance(value[name], str): raise ValueError(f"JSON estructurado: {name} no es string")
    if len(value["defecto_principal_mas_compatible"]) > 80:
        raise ValueError("JSON semántico: defecto_principal_mas_compatible supera 80 caracteres")
    if not isinstance(value["evidencias"], list) or len(value["evidencias"]) != 3 or not all(isinstance(x, str) for x in value["evidencias"]):
        raise ValueError("JSON estructurado: evidencias debe contener exactamente 3 strings")
    # Reject causal or prescriptive language without rewriting the response.
    forbidden = ("sugiere que", "debido a", "provocado por", "indica una posible causa", "causado por", "causada por", "temperatura", "velocidad", "recomend", "solución", "solucion", "ajustar", "reducir", "aumentar", "calibrar", "corregir", "por falta de", "podría deberse", "podria deberse", "lo que indica", "lo que sugiere", "posible falla", "posible fallo")
    if any(any(term in evidence.casefold() for term in forbidden) for evidence in value["evidencias"]):
        raise ValueError("JSON semántico: una evidencia contiene causas, soluciones o parámetros")
    if value["confianza_visual"] not in {"baja", "media", "alta"}: raise ValueError("JSON estructurado: confianza_visual inválida")
    secondary = value["defectos_secundarios"]
    if not isinstance(secondary, list) or len(secondary) > 3 or not all(isinstance(x, str) and len(x) <= 80 for x in secondary):
        raise ValueError("JSON estructurado: defectos_secundarios debe contener 0-3 etiquetas breves")
    if len(secondary) != len(set(secondary)):
        raise ValueError("JSON semántico: defectos_secundarios contiene duplicados exactos")
    alternative = value["alternativa"]
    if alternative is not None:
        if not isinstance(alternative, str) or len(alternative) > 80:
            raise ValueError("JSON semántico: alternativa debe ser null o una etiqueta de hasta 80 caracteres")
        if any(mark in alternative for mark in "\r\n.!?;:") or len(alternative.split()) > 10:
            raise ValueError("JSON semántico: alternativa contiene una explicación o frase larga")
    return value


def natural_key(path: Path) -> tuple[int, int | str]:
    return (0, int(path.stem)) if path.stem.isdigit() else (1, path.name.lower())


def discover_images(directory: Path) -> list[Path]:
    if not directory.is_dir():
        raise FileNotFoundError(f"No existe la carpeta de imágenes: {directory}")
    return sorted(
        (p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS),
        key=natural_key,
    )


def request_json(url: str, method: str = "GET", payload: dict | None = None, timeout: int = 30) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def check_ollama(base_url: str, model: str) -> None:
    try:
        response = request_json(f"{base_url.rstrip('/')}/api/tags", timeout=10)
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Ollama no responde en {base_url}: {exc}") from exc

    names = {item.get("name") for item in response.get("models", [])}
    if model not in names and f"{model}:latest" not in names:
        available = ", ".join(sorted(name for name in names if name)) or "ninguno"
        raise RuntimeError(f"El modelo {model!r} no está disponible. Modelos detectados: {available}")


def run_case(image: Path, prompt: str, model: str, base_url: str, timeout: int, think: bool) -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    response_text = None
    thinking_text = None
    raw_response = None
    structured_response = None
    error = None

    try:
        encoded_image = base64.b64encode(image.read_bytes()).decode("ascii")
        raw_response = request_json(
            f"{base_url.rstrip('/')}/api/chat",
            method="POST",
            payload={
                "model": model,
                "stream": False,
                "think": think,
                "format": RESPONSE_SCHEMA,
                "options": GENERATION_OPTIONS,
                "messages": [{"role": "user", "content": prompt, "images": [encoded_image]}],
            },
            timeout=timeout,
        )
        response_text = raw_response.get("message", {}).get("content", "")
        thinking_text = raw_response.get("message", {}).get("thinking")
        if raw_response.get("done_reason") == "length" and not (response_text or "").strip():
            raise RuntimeError("Fallo de generación: Ollama terminó con done_reason='length' y message.content vacío")
        if not think and raw_response.get("done_reason") == "length" and response_text.lstrip().startswith("<think>"):
            raise RuntimeError("Fallo de generación: thinking se filtró dentro de message.content y agotó el límite")
        if raw_response.get("done_reason") != "stop":
            raise RuntimeError(f"Fallo de generación: done_reason={raw_response.get('done_reason')!r}")
        structured_response = validate_structured_response(response_text)
    except Exception as exc:  # El error se registra y el benchmark puede continuar.
        error = f"{type(exc).__name__}: {exc}"

    return {
        "model": model,
        "image": image.name,
        "image_path": str(image.resolve()),
        "prompt": prompt,
        "request_settings": {"endpoint": "/api/chat", "stream": False, "think": think, "format": "json_schema"},
        "response_schema": RESPONSE_SCHEMA,
        "generation_options": GENERATION_OPTIONS,
        "response": response_text,
        "structured_response": structured_response,
        "thinking": thinking_text,
        "duration_seconds": round(time.perf_counter() - start, 3),
        "started_at_utc": started_at,
        "error": error,
        "output_status": "valid" if error is None else ("invalid_output" if raw_response and (response_text or "").strip() else "error"),
        "invalidation_reasons": [error] if error is not None and raw_response is not None else [],
        "done_reason": raw_response.get("done_reason") if raw_response else None,
        "valid_diagnosis": error is None and structured_response is not None,
        "ollama_response": raw_response,
    }


def write_result(output_dir: Path, result: dict) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    target = output_dir / f"{Path(result['image']).stem}_{timestamp}_{uuid.uuid4().hex}.json"
    content = json.dumps(result, ensure_ascii=False, indent=2)
    # "x" fails instead of overwriting if the name already exists.
    with target.open("x", encoding="utf-8") as handle:
        handle.write(content)
    return target


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images-dir", type=Path, default=DEFAULT_IMAGES_DIR)
    parser.add_argument("--prompt-file", type=Path, default=SCRIPT_DIR / "prompts" / "prompt_v2.txt")
    parser.add_argument("--results-dir", type=Path, default=SCRIPT_DIR / "results")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL)
    parser.add_argument("--only", metavar="ARCHIVO", help="Procesa solo una imagen, por ejemplo 1.jpg")
    parser.add_argument("--timeout", type=int, default=600, help="Timeout por caso en segundos")
    parser.add_argument("--think", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--list", action="store_true", help="Solo detecta y muestra las imágenes")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        images = discover_images(args.images_dir)
        if args.only:
            images = [p for p in images if p.name.lower() == args.only.lower()]
            if not images:
                raise FileNotFoundError(f"No se encontró {args.only!r} en {args.images_dir}")

        if not images:
            raise RuntimeError("No se detectaron imágenes compatibles")

        print(f"Imágenes detectadas ({len(images)}): {', '.join(p.name for p in images)}")
        if args.list:
            return 0

        prompt = args.prompt_file.read_text(encoding="utf-8").strip()
        if not prompt:
            raise RuntimeError(f"El prompt está vacío: {args.prompt_file}")

        check_ollama(args.ollama_url, args.model)
        print(f"Ollama disponible; modelo encontrado: {args.model}")

        failures = 0
        for index, image in enumerate(images, start=1):
            print(f"[{index}/{len(images)}] Procesando {image.name}...")
            result = run_case(image, prompt, args.model, args.ollama_url, args.timeout, args.think)
            target = write_result(args.results_dir, result)
            if result["error"]:
                failures += 1
                print(f"  Error: {result['error']}", file=sys.stderr)
            print(f"  Resultado: {target} ({result['duration_seconds']} s)")

        return 1 if failures else 0
    except (OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
