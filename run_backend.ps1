# Run backend from project root
$env:PYTHONPATH = "."

# Use the project's own Python environment when setup_and_run.ps1 has created it
$venv = "$env:LOCALAPPDATA\nckh-venv\Scripts"
if (Test-Path "$venv\python.exe") { $env:PATH = "$venv;$env:PATH" }
python -m uvicorn backend.main:app --reload --port 8000
