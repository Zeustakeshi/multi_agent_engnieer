#!/bin/bash
# Run both backend and frontend together
# Usage: ./run_all.sh

echo "======================================"
echo "  Multi-Agent Website - Starting..."
echo "======================================"

echo ""
echo "[1/2] Starting Backend (port 8000)..."
export PYTHONPATH="."
export NO_COLOR="1"
uvicorn backend.main:app --reload --port 8000 &
BACKEND_PID=$!

echo "[2/2] Starting Frontend (port 5173)..."
cd web_ui && npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "======================================"
echo "  Services are starting!"
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:5173"
echo "======================================"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Cleanup function
cleanup() {
    echo ""
    echo "Stopping services..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "Done!"
    exit 0
}

trap cleanup SIGINT SIGTERM

# Wait for both processes
wait $BACKEND_PID $FRONTEND_PID
