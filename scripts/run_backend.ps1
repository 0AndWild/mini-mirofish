$ErrorActionPreference = "Stop"

$python = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
& $python -m uvicorn backend.api:app --host 127.0.0.1 --port 8011 --reload
