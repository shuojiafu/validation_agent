#!/bin/bash
# Stop the public validation UI

echo "🛑 Stopping Public Validation System"
echo "====================================="
echo ""

# Stop streamlit
if [ -f .streamlit.pid ]; then
    STREAMLIT_PID=$(cat .streamlit.pid)
    if ps -p $STREAMLIT_PID > /dev/null 2>&1; then
        echo "Stopping Streamlit (PID: $STREAMLIT_PID)..."
        kill $STREAMLIT_PID
        echo "✅ Streamlit stopped"
    else
        echo "⚠️  Streamlit process not found"
    fi
    rm .streamlit.pid
else
    echo "⚠️  No Streamlit PID file found"
fi

# Stop ngrok
if [ -f .ngrok.pid ]; then
    NGROK_PID=$(cat .ngrok.pid)
    if ps -p $NGROK_PID > /dev/null 2>&1; then
        echo "Stopping ngrok (PID: $NGROK_PID)..."
        kill $NGROK_PID
        echo "✅ ngrok stopped"
    else
        echo "⚠️  ngrok process not found"
    fi
    rm .ngrok.pid
else
    echo "⚠️  No ngrok PID file found"
fi

# Fallback: kill any remaining processes
echo ""
echo "🧹 Cleaning up any remaining processes..."
pkill -f "streamlit run validation_ui.py" 2>/dev/null && echo "  Killed remaining Streamlit processes" || true
pkill -f "ngrok http" 2>/dev/null && echo "  Killed remaining ngrok processes" || true

echo ""
echo "✅ All services stopped"
