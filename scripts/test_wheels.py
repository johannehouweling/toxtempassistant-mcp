"""Install and exercise both wheels outside the workspace on all desktop platforms."""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    wheels = sorted((root / "dist").glob("*.whl"))
    if len(wheels) != 2:
        raise SystemExit("Expected two wheels; start with an empty dist directory")
    version = tomllib.loads((root / "packages/mcp/pyproject.toml").read_text())[
        "project"
    ]["version"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        env = folder / "installed"
        windows = os.name == "nt"
        bin_dir = env / ("Scripts" if windows else "bin")
        python = bin_dir / ("python.exe" if windows else "python")
        cli = bin_dir / (
            "toxtempassistant-mcp.exe" if windows else "toxtempassistant-mcp"
        )
        shutil.copytree(
            root / "tests", folder / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        subprocess.run(
            ["uv", "venv", "--python", sys.executable, env], check=True, cwd=folder
        )
        subprocess.run(
            ["uv", "pip", "install", "--python", python, *wheels, "pytest"],
            check=True,
            cwd=folder,
        )
        subprocess.run([python, "-m", "pytest", "-q", "tests"], check=True, cwd=folder)
        subprocess.run([cli, "--help"], check=True, cwd=folder)
        if (
            subprocess.check_output([cli, "--version"], text=True, cwd=folder).strip()
            != version
        ):
            raise SystemExit("Installed CLI reports the wrong version")


if __name__ == "__main__":
    main()
