# Install, check and start everything. Usage: .\setup_and_run.ps1
# Output of every step is saved to setup.log
Set-Location $PSScriptRoot
$env:PYTHONPATH = "."
$env:PYTHONIOENCODING = "utf-8"
$log = "setup.log"
cmd /c "echo Setup started %DATE% %TIME% > $log"

function Step($title, $command) {
    Write-Host "`n== $title" -ForegroundColor Cyan
    cmd /c "echo == $title >> $log"
    cmd /c "$command >> $log 2>&1"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAILED: $title" -ForegroundColor Red
        Get-Content $log -Tail 15 -Encoding UTF8
        Write-Host "`nFull output is in setup.log" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "OK" -ForegroundColor Green
}

# Separate environment, so packages of other projects cannot break this one.
# Kept outside OneDrive to avoid syncing thousands of files.
$venv = "$env:LOCALAPPDATA\nckh-venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) {
    Step "Create Python environment" "python -m venv %LOCALAPPDATA%\nckh-venv"
}
$env:PATH = "$venv\Scripts;$env:PATH"

Step "Python version" "python -m pip --version"
Step "Install libraries (may take a few minutes)" "python -m pip install -U -r requirements.txt"
Step "Check backend" "python -m backend.main"
if (-not (Test-Path ".template_ready")) {
    Step "Create E2B template (once, may take a few minutes)" "python -m backend.sandbox.build_template"
    New-Item ".template_ready" -ItemType File | Out-Null
}
& "$PSScriptRoot\run_all.ps1"
