from __future__ import annotations

import importlib.metadata
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def run(command: list[str], *, cwd: Path, input_text: str | None = None, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, cwd=cwd, input=input_text, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=timeout, check=True,
    )


def main() -> None:
    dist = Path("dist")
    wheels = sorted(dist.glob("astra_ai-*-py3-none-any.whl"))
    sdists = sorted(dist.glob("astra_ai-*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit("Expected exactly one pure-Python wheel and one source distribution.")
    wheel = wheels[0].resolve()
    if wheel.stat().st_size == 0 or sdists[0].stat().st_size == 0:
        raise SystemExit("Built package artifact is empty.")

    with tempfile.TemporaryDirectory(prefix="astra-package-smoke-") as directory:
        root = Path(directory)
        environment = root / ".venv"
        run([sys.executable, "-m", "venv", str(environment)], cwd=root)
        if os.name == "nt":
            python = environment / "Scripts" / "python.exe"
            scripts = environment / "Scripts"
            astra = scripts / "astra.exe"
            worker = scripts / "astra-worker.exe"
            api_entry = scripts / "astra-api.exe"
        else:
            python = environment / "bin" / "python"
            scripts = environment / "bin"
            astra = scripts / "astra"
            worker = scripts / "astra-worker"
            api_entry = scripts / "astra-api"

        run([str(python), "-m", "pip", "install", str(wheel)], cwd=root, timeout=180)
        version = run(
            [str(python), "-c", "import importlib.metadata; print(importlib.metadata.version('astra-ai'))"],
            cwd=root,
        )
        if not version.stdout.strip():
            raise SystemExit("Installed distribution metadata is missing.")

        run([str(worker), "--help"], cwd=root)
        if not api_entry.is_file():
            raise SystemExit("Installed Astra API entry point is missing.")
        assets = run(
            [str(python), "-c",
             "from pathlib import Path; import api.web_app; "
             "p=Path(api.web_app.__file__).resolve().parents[1]/'apps'/'web'; "
             "assert all((p/n).is_file() for n in ('index.html','app.js','styles.css'))"],
            cwd=root,
        )
        cli = run([str(astra)], cwd=root, input_text="/exit\n", timeout=30)
        if "ASTRA AI" not in cli.stdout:
            raise SystemExit("Installed CLI did not start or did not show its startup banner.")

        run([str(python), "-m", "pip", "uninstall", "-y", "astra-ai"], cwd=root)
        check = subprocess.run(
            [str(python), "-c", "import importlib.metadata; importlib.metadata.version('astra-ai')"],
            cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if check.returncode == 0:
            raise SystemExit("Package remained installed after pip uninstall.")

    print("Package smoke test passed: wheel install, CLI startup, worker entry point and uninstall.")


if __name__ == "__main__":
    main()
