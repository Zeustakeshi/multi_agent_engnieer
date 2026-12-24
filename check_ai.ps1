# Check the AI key, address and model in .env
Set-Location $PSScriptRoot
$venv = "$env:LOCALAPPDATA\nckh-venv\Scripts"
if (Test-Path "$venv\python.exe") { $env:PATH = "$venv;$env:PATH" }
python -m backend.agents.check_llm
