"""Build a standalone GitHub Pages directory from an explicit list of public files."""

import argparse
import base64
import hashlib
import io
import json
import shutil
import tarfile
from pathlib import Path
from urllib.request import urlopen

from grounded import check
from grounded.examples import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
VERSION = "314.0.8"
INTEGRITY = "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
MODULES = ("__init__", "rules", "hours", "limits", "modality", "roles", "split")


def runtime(target):
    """Include only the pinned WebAssembly runtime, standard library and notices."""
    target.mkdir()
    url = f"https://registry.npmjs.org/pyodide/-/pyodide-{VERSION}.tgz"
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha512(data).digest() != base64.b64decode(INTEGRITY):
        raise ValueError("Unexpected Pyodide package checksum")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for file in (
            "pyodide.mjs",
            "pyodide.asm.mjs",
            "pyodide.asm.wasm",
            "pyodide-lock.json",
            "python_stdlib.zip",
        ):
            (target / file).write_bytes(archive.extractfile(f"package/{file}").read())
    for project, version in (("pyodide/pyodide", VERSION), ("python/cpython", "v3.14.2")):
        source = f"https://github.com/{project}/tree/{version}"
        with urlopen(
            f"https://raw.githubusercontent.com/{project}/{version}/LICENSE", timeout=30
        ) as response:
            notice = f"Source: {source}\n\n" + response.read().decode()
        (target / (project.split("/")[-1] + "-license.txt")).write_text(notice, encoding="utf8")


def build(target: Path):
    # Refuse to publish into a directory containing unrelated files.
    target.mkdir(parents=True, exist_ok=False)
    web = ROOT / "web"
    for name in ("app.js", "style.css", "pages.js", "check-worker.js"):
        shutil.copyfile(web / name, target / name)
    html = (web / "index.html").read_text(encoding="utf8")
    html = html.replace(
        '<script src="app.js"', '<script src="pages.js" defer></script>\n    <script src="app.js"'
    )
    (target / "index.html").write_text(html, encoding="utf8")
    (target / ".nojekyll").touch()
    sources = {name: (ROOT / "grounded" / f"{name}.py").read_text(encoding="utf8") for name in MODULES}
    (target / "checker.json").write_text(json.dumps(sources), encoding="utf8")
    # The bundled examples open instantly, even on a slow first load.
    examples = [{**e, "report": check(e["reference"], e["answer"], e["required"])} for e in EXAMPLES]
    (target / "examples.json").write_text(
        json.dumps({"examples": examples, "jev_available": False}), encoding="utf8"
    )
    runtime(target / "runtime")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the site")
    build(parser.parse_args().output)
