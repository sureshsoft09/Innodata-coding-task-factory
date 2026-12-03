# Windows setup: creates .venv and installs the core + dev dependencies.
# Usage (PowerShell, from the task-factory folder):  .\scripts\setup.ps1   [-All]
param([switch]$All)
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
if ($All) { & $py -m pip install -e ".[all]" } else { & $py -m pip install -e ".[dev]" }
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env from .env.example - add your keys." }
Write-Host "Done. Try:  $py -m pipeline.cli smoke"
