$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
& ./.venv/Scripts/python.exe -m ruff check backend pipeline src scripts tests
if ($LASTEXITCODE -ne 0) { throw 'Python lint failed' }
& ./.venv/Scripts/python.exe -m mypy backend/app pipeline src --explicit-package-bases
if ($LASTEXITCODE -ne 0) { throw 'Python typing failed' }
& ./.venv/Scripts/python.exe -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Python tests failed' }
& ./.venv/Scripts/python.exe scripts/export_openapi.py
if ($LASTEXITCODE -ne 0) { throw 'OpenAPI export failed' }
Push-Location frontend
try {
    npm run types:api
    if ($LASTEXITCODE -ne 0) { throw 'API type generation failed' }
    npm run lint
    if ($LASTEXITCODE -ne 0) { throw 'Frontend lint failed' }
    npm run test:unit
    if ($LASTEXITCODE -ne 0) { throw 'Frontend unit tests failed' }
    npm run typecheck
    if ($LASTEXITCODE -ne 0) { throw 'TypeScript failed' }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
} finally { Pop-Location }
& ./.venv/Scripts/python.exe scripts/smoke.py
if ($LASTEXITCODE -ne 0) { throw 'Browser checks failed' }
