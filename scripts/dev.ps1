param([ValidateSet('backend','frontend')][string]$Component = 'backend')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if ($Component -eq 'backend') {
    & ./.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
} else {
    Set-Location frontend
    npm run dev
}
exit $LASTEXITCODE
