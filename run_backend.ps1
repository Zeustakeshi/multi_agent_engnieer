# Run backend from project root
$env:PYTHONPATH = "."
uvicorn backend.main:app --reload --port 8000
