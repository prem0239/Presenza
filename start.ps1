# Run from PowerShell in an extracted project or Git clone.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE) { throw "Install Python 3.12 with the Windows launcher." }
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw "Dependency installation failed. Check the pip output." }
}
if (-not (Test-Path "data\org-campus.sqlite3") -and -not (Test-Path ".env")) {
    & $python -m backend.manage demo campus
    if ($LASTEXITCODE) { throw "Sample workspace could not be created." }
} elseif (-not (Test-Path ".env") -and (Test-Path "data\org-campus.sqlite3")) {
    & $python -m backend.manage migrate campus
    if ($LASTEXITCODE) { throw "Migration failed." }
}
Write-Host "Open http://127.0.0.1:8000 in your browser."
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
