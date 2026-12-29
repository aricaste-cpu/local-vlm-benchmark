"""Regression tests with a simulated Ollama on 127.0.0.1.

No model is loaded and no inference happens: these tests exercise the runners,
not model quality. Standard library only:

    python -m unittest discover -s tests -v
"""

import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import benchmark  # noqa: E402

DEFAULT_MODEL = "qwen3-vl:8b-instruct"


def diagnosis(first_evidence="Hilos finos visibles entre dos torres."):
    return json.dumps(
        {
            "geometria_global": {"estado": "normal", "descripcion": "Forma completa."},
            "anomalia_estructural_principal": "Hilos entre torres",
            "evidencias": [first_evidence, "Superficie irregular.", "Borde superior fino."],
            "defecto_principal_mas_compatible": "Stringing",
            "confianza_visual": "media",
            "defectos_secundarios": [],
            "alternativa": None,
        },
        ensure_ascii=False,
    )


def chat(content, done_reason="stop"):
    return 200, {"message": {"role": "assistant", "content": content}, "done_reason": done_reason}


EMPTY_LENGTH = "done_reason='length' y message.content vacío"
THINK_LEAK = "thinking se filtró"

# (name, simulated reply, output_status, fragment expected in `error`)
CASES = [
    ("stop_valid", chat(diagnosis()), "valid", None),
    ("length_empty", chat("", "length"), "error", EMPTY_LENGTH),
    ("length_blank", chat("  \n", "length"), "error", EMPTY_LENGTH),
    ("length_think", chat(" <think>razonando", "length"), "invalid_output", THINK_LEAK),
    ("length_partial", chat('{"geometria', "length"), "invalid_output", "done_reason='length'"),
    ("other_reason", chat(diagnosis(), "load"), "invalid_output", "done_reason='load'"),
    ("stop_bad_json", chat("no es JSON"), "invalid_output", ""),
    ("stop_solucion", chat(diagnosis("Se ve una solución aplicada.")), "invalid_output", "JSON sem"),
    ("stop_podria", chat(diagnosis("Marca que podría deberse al flujo.")), "invalid_output", "JSON sem"),
    ("http_500", (500, {"error": "simulated failure"}), "error", "500"),
]


class MockOllama:
    def __init__(self, replies=(), models=(DEFAULT_MODEL,)):
        self.replies = list(replies)
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, status, body):
                data = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self.send(200, {"models": [{"name": name} for name in models]})

            def do_POST(self):
                length = int(self.headers["Content-Length"])
                owner.requests.append(json.loads(self.rfile.read(length)))
                self.send(*owner.replies.pop(0))

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


class TempDirTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.images = self.tmp / "images"
        self.results = self.tmp / "results"
        self.images.mkdir()

    def add_image(self, name):
        (self.images / name).write_bytes(b"not a real image")

    def read_results(self):
        # utf-8-sig: Windows PowerShell 5.1 writes a BOM.
        return [json.loads(p.read_text(encoding="utf-8-sig")) for p in self.results.glob("*.json")]


class WriteResultTests(TempDirTest):
    def test_same_name_same_instant_keeps_both(self):
        frozen = mock.Mock(wraps=datetime)
        frozen.now.return_value = datetime(2026, 1, 1, 12, 0, 0)
        with mock.patch.object(benchmark, "datetime", frozen):
            first = benchmark.write_result(self.results, {"image": "1.jpg", "marker": "first"})
            second = benchmark.write_result(self.results, {"image": "1.jpg", "marker": "second"})
        self.assertNotEqual(first, second)
        self.assertEqual(sorted(r["marker"] for r in self.read_results()), ["first", "second"])

    def test_never_overwrites_an_existing_file(self):
        fixed = mock.Mock(wraps=datetime)
        fixed.now.return_value = datetime(2026, 1, 1, 12, 0, 0)
        with mock.patch.object(benchmark, "datetime", fixed), \
                mock.patch("uuid.uuid4", return_value=mock.Mock(hex="0" * 32)):
            first = benchmark.write_result(self.results, {"image": "1.jpg", "marker": "first"})
            with self.assertRaises(FileExistsError):
                benchmark.write_result(self.results, {"image": "1.jpg", "marker": "second"})
        self.assertIn("first", first.read_text(encoding="utf-8"))


class RunnerContract:
    """Run through the real command-line entry point of each runner."""

    def command(self, url, images):
        raise NotImplementedError

    def run_runner(self, url, images=None):
        return subprocess.run(
            self.command(url, images or self.images), capture_output=True, timeout=120
        )

    def test_length_stop_and_error_cases(self):
        for index, case in enumerate(CASES, start=1):
            self.add_image(f"{index}.jpg")
        with MockOllama([case[1] for case in CASES]) as server:
            process = self.run_runner(server.url)
        self.assertEqual(process.returncode, 1, process.stderr)
        by_image = {r["image"]: r for r in self.read_results()}
        self.assertEqual(len(by_image), len(CASES))
        for index, (name, _, status, fragment) in enumerate(CASES, start=1):
            with self.subTest(name):
                result = by_image[f"{index}.jpg"]
                self.assertEqual(result["output_status"], status, result["error"])
                self.assertEqual(result["valid_diagnosis"], status == "valid")
                self.assertIsInstance(result["invalidation_reasons"], list)
                if fragment is None:
                    self.assertIsNone(result["error"])
                    self.assertEqual(result["invalidation_reasons"], [])
                else:
                    self.assertIn(fragment, result["error"])

    def test_default_model_and_same_stem_keeps_both(self):
        self.add_image("1.jpg")
        self.add_image("1.png")
        with MockOllama([chat(diagnosis()), chat(diagnosis())]) as server:
            process = self.run_runner(server.url)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual([r["model"] for r in server.requests], [DEFAULT_MODEL] * 2)
        self.assertEqual(sorted(r["image"] for r in self.read_results()), ["1.jpg", "1.png"])

    def test_setup_error_exits_2(self):
        with MockOllama() as server:
            process = self.run_runner(server.url, self.tmp / "missing")
        self.assertEqual(process.returncode, 2, process.stderr)
        self.assertEqual(server.requests, [])


class PythonRunnerTests(RunnerContract, TempDirTest):
    def command(self, url, images):
        return [sys.executable, "-B", str(ROOT / "benchmark.py"), "--images-dir", str(images),
                "--results-dir", str(self.results), "--ollama-url", url]


class PowerShellContract(RunnerContract):
    executable = None

    def command(self, url, images):
        return [self.executable, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                str(ROOT / "benchmark.ps1"), "-ImagesDir", str(images),
                "-ResultsDir", str(self.results), "-OllamaUrl", url]


@unittest.skipUnless(shutil.which("powershell"), "Windows PowerShell not available")
class WindowsPowerShellRunnerTests(PowerShellContract, TempDirTest):
    executable = shutil.which("powershell")


@unittest.skipUnless(shutil.which("pwsh"), "PowerShell 7 not available")
class PowerShell7RunnerTests(PowerShellContract, TempDirTest):
    executable = shutil.which("pwsh")


if __name__ == "__main__":
    unittest.main()
