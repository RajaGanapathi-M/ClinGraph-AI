$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env; Write-Host 'Edit backend/.env password before Docker start' }
python -m venv backend\.venv
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
& backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-ai.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
Write-Host 'Setup complete. Follow README.md.'
