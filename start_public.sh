#!/bin/bash
# Start Validation UI and expose it publicly via ngrok

echo "🚀 Starting Validation System with Public Access"
echo "=============================================="
echo ""

# Check if ngrok is installed
if ! command -v ngrok &> /dev/null; then
    echo "❌ ngrok is not installed"
    echo "Install it from: https://ngrok.com/download"
    exit 1
fi

# Check if streamlit is installed
if ! command -v streamlit &> /dev/null; then
    echo "⚠️  Streamlit not found in PATH. Trying with venv..."
    if [ -d "venv" ]; then
        source venv/bin/activate
    else
        echo "❌ Virtual environment not found. Please run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
        exit 1
    fi
fi

# Kill any existing streamlit processes
pkill -f "streamlit run validation_ui.py" 2>/dev/null || true

# Start Streamlit in background
echo "📊 Starting Streamlit UI..."
STREAMLIT_SERVER_HEADLESS=true streamlit run validation_ui.py --server.headless=true --server.port=8501 > streamlit.log 2>&1 &
STREAMLIT_PID=$!

# Wait for Streamlit to start
echo "⏳ Waiting for Streamlit to initialize..."
sleep 5

# Check if Streamlit started successfully
if ! ps -p $STREAMLIT_PID > /dev/null; then
    echo "❌ Failed to start Streamlit. Check streamlit.log for details"
    exit 1
fi

echo "✅ Streamlit running on http://localhost:8501"
echo ""

# Start ngrok
echo "🌐 Starting ngrok tunnel..."
ngrok http 8501 --log=stdout > ngrok.log 2>&1 &
NGROK_PID=$!

# Wait for ngrok to start
sleep 3

# Get the public URL
echo ""
echo "🎉 Public URLs:"
echo "=============================================="
curl -s http://localhost:4040/api/tunnels | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for tunnel in data['tunnels']:
        print(f\"  {tunnel['proto']}: {tunnel['public_url']}\")
except:
    print('  Run this command to get URLs: curl http://localhost:4040/api/tunnels')
" 2>/dev/null || echo "  Check ngrok dashboard: http://localhost:4040"

echo "=============================================="
echo ""
echo "📝 Process IDs:"
echo "  Streamlit PID: $STREAMLIT_PID"
echo "  Ngrok PID: $NGROK_PID"
echo ""
echo "🎛️  Management:"
echo "  View logs: tail -f streamlit.log ngrok.log"
echo "  ngrok dashboard: http://localhost:4040"
echo "  Stop: ./stop_public.sh or kill $STREAMLIT_PID $NGROK_PID"
echo ""
echo "✨ Your validation system is now publicly accessible!"
echo "   Share the HTTPS URL above with your team"
echo ""

# Save PIDs for cleanup
echo "$STREAMLIT_PID" > .streamlit.pid
echo "$NGROK_PID" > .ngrok.pid
