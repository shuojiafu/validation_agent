#!/bin/bash
# Get the current public ngrok URL

echo "📡 Fetching public URL..."
echo ""

# Check if ngrok is running
if ! pgrep -f "ngrok http" > /dev/null; then
    echo "❌ ngrok is not running"
    echo "Start it with: ./start_public.sh"
    exit 1
fi

# Try to get URL from ngrok API
echo "🌐 Public URLs:"
echo "=============================================="

curl -s http://localhost:4040/api/tunnels 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    if 'tunnels' in data and len(data['tunnels']) > 0:
        for tunnel in data['tunnels']:
            proto = tunnel['proto']
            url = tunnel['public_url']
            if proto == 'https':
                print(f'  ✅ HTTPS (Recommended): {url}')
            else:
                print(f'     HTTP: {url}')
        print('')
        print('Share the HTTPS URL with your team!')
    else:
        print('  No active tunnels found')
        print('  Check ngrok dashboard: http://localhost:4040')
except Exception as e:
    print(f'  Error: {e}')
    print('  Check ngrok dashboard: http://localhost:4040')
" || {
    echo "  Unable to fetch from API"
    echo "  Check ngrok dashboard: http://localhost:4040"
}

echo "=============================================="
echo ""
echo "🎛️  ngrok Dashboard: http://localhost:4040"
echo "   View traffic, requests, and connection status"
