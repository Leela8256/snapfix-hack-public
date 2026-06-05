#!/bin/bash
# SnapFix — start backend + frontend in separate terminals

ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "Starting SnapFix backend on :8000 ..."
cd "$ROOT/backend"
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate
pip install -r requirements.txt -q
uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!

echo "Starting SnapFix frontend on :5173 ..."
cd "$ROOT/frontend"
npm install -q
npm run dev &
FRONTEND_PID=$!

echo ""
echo "  Backend  → http://localhost:8000/health"
echo "  Frontend → http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both."
wait $BACKEND_PID $FRONTEND_PID
