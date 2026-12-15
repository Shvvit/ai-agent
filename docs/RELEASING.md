# Astra AI releases

## Release contract

A release is published only from an explicitly created version tag (v*) after the release workflow passes all six CI combinations: Ubuntu, Windows and macOS with Python 3.12 and 3.13. The workflow compiles the package, runs pytest, audits installed dependencies, builds a wheel and source distribution, creates SHA-256 checksums, and attaches the artifacts to a GitHub Release.

The release workflow does not run on ordinary branch pushes. The regular CI matrix separately builds wheel and source packages, installs the wheel in a fresh virtual environment on each OS/Python combination, starts both installed entry points, and verifies package uninstallation. Creating a version tag is an explicit release action. Do not tag or publish a release while Stage 1 is incomplete or while the branch's required tests are queued or failing.

## Install on Windows

From PowerShell, after a verified Astra version is published:

    Set-ExecutionPolicy -Scope Process Bypass
    ./scripts/install.ps1 -VersionTag v0.2.0

The installer requires Python 3.12 or 3.13 and the Python Launcher. It downloads the wheel and SHA256SUMS from the selected release, verifies the wheel digest, creates an isolated .venv, and installs Astra without administrator privileges.

## Install on Linux or macOS

    bash scripts/install.sh v0.2.0

The installer requires Python 3.12 or 3.13, curl and either shasum (macOS default) or sha256sum (common on Linux). It downloads the wheel and checksum from the selected release, verifies the digest, creates an isolated .venv, and installs Astra for the current OS user. If environment creation or installation fails, the newly created .venv is removed.

## First launch

- Windows: AstraAI\.venv\Scripts\astra.exe
- Linux/macOS: AstraAI/.venv/bin/astra

The model connector remains disabled by default. Installing the package does not configure API credentials, enable paid inference, publish websites or contact customers.

## Important

A GitHub Release is not evidence that every product feature is complete. Do not publish a release until the complete Stage 1 implementation, security review and required CI checks have passed. Local acceptance testing on supported user hardware remains necessary.


## Uninstall

- Windows: run `scripts/uninstall.ps1 -InstallDirectory <path>` in PowerShell and type `REMOVE` when prompted.
- Linux/macOS: run `bash scripts/uninstall.sh <path>` and type `REMOVE` when prompted.
- The uninstallers remove only the selected installation's `.venv` directory. They intentionally preserve the workspace, generated products, database, backups and other user data. Review and remove those files separately if desired.
- Installers refuse to overwrite an existing `.venv`. A transactional in-place upgrade workflow is not yet provided.
