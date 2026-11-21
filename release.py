#!/usr/bin/env python3
"""Update pinned dependencies, build the package and publish it to PyPI.

Usage: .venv/bin/python release.py [--dry-run]

--dry-run does everything except the upload.
Upload credentials come from ~/.pypirc or TWINE_USERNAME / TWINE_PASSWORD.
"""

import json
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYPROJECT = ROOT / "pyproject.toml"
REQUIREMENTS = [ROOT / "requirements.txt", ROOT / "requirements-minimal.txt"]
PIN = re.compile(r"^([A-Za-z0-9._-]+)==(.+)$")


def run(*args):
    print("$", " ".join(args), flush=True)
    subprocess.run(args, cwd=ROOT, check=True)


def pypi(name):
    """Return the PyPI metadata of a project, or None if it does not exist."""
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json") as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def main():
    dry_run = "--dry-run" in sys.argv[1:]
    text = PYPROJECT.read_text()
    project = tomllib.loads(text)["project"]

    # 1. Pin every dependency to its latest release.
    pins = {}
    for dep in project["dependencies"]:
        match = PIN.match(dep)
        if not match:
            sys.exit(f"dependency is not pinned with '==': {dep}")
        name, old = match.groups()
        new = pypi(name)["info"]["version"]
        pins[name] = new
        print(f"{name}: {old}" + (f" -> {new}" if new != old else " (up to date)"))
        text = text.replace(f'"{name}=={old}"', f'"{name}=={new}"')

    # 2. Bump the patch version if the current one is already on PyPI.
    version = project["version"]
    published = pypi(project["name"])
    if published and version in published["releases"]:
        major, minor, patch = version.split(".")
        bumped = f"{major}.{minor}.{int(patch) + 1}"
        print(f"version: {version} -> {bumped}")
        text = text.replace(f'version = "{version}"', f'version = "{bumped}"', 1)
        version = bumped
    else:
        print(f"version: {version} (not yet published)")

    PYPROJECT.write_text(text)
    pinned = "".join(f"{name}=={v}\n" for name, v in pins.items())
    for path in REQUIREMENTS:
        path.write_text(pinned)

    # 3. Install the new pins and make sure the package still imports.
    py = sys.executable
    run(py, "-m", "pip", "install", "--quiet", "--upgrade", "build", "twine")
    run(py, "-m", "pip", "install", "--quiet", "--editable", ".")
    run(py, "-c", "import hoop_diagram")

    # 4. Build and publish.
    shutil.rmtree(ROOT / "dist", ignore_errors=True)
    run(py, "-m", "build")
    run(py, "-m", "twine", "check", "dist/*")
    if dry_run:
        print(f"dry run: built {version}, skipping upload")
        return
    run(py, "-m", "twine", "upload", "dist/*")
    print(f"published {project['name']} {version}")


if __name__ == "__main__":
    main()
