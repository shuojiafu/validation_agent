# Public Access Guide (ngrok)

## Overview

This guide explains how to make your validation system publicly accessible over the internet using ngrok, allowing team members to access it from anywhere.

---

## Quick Start

### 1. Start Public Server

```bash
chmod +x start_public.sh
./start_public.sh
```

This will:
- Start the Streamlit UI on port 8501
- Create an ngrok tunnel
- Display public HTTPS and HTTP URLs
- Keep services running in the background

### 2. Get Public URL

```bash
chmod +x get_public_url.sh
./get_public_url.sh
```

### 3. Stop Public Server

```bash
chmod +x stop_public.sh
./stop_public.sh
```

---

## What is ngrok?

ngrok creates a secure tunnel from a public URL to your local machine. It allows you to:
- Share your local app over the internet
- Access from any device/location
- No firewall or router configuration needed
- HTTPS encryption included

**Free tier includes:**
- Random public URL (changes each restart)
- HTTPS and HTTP access
- Basic traffic inspection

**Paid tiers add:**
- Custom subdomain (e.g., `mycompany.ngrok.io`)
- Reserved domains
- More concurrent tunnels

---

## Setup (First Time Only)

### Install ngrok (if not already installed)

ngrok is already installed on your system at `/opt/homebrew/bin/ngrok`

If you need to install on another system:

**macOS:**
```bash
brew install ngrok
```

**Linux:**
```bash
curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
sudo apt update && sudo apt install ngrok
```

**Windows:**
Download from https://ngrok.com/download

### Get Auth Token (Required)

1. Sign up at https://ngrok.com (free account)
2. Get your auth token from https://dashboard.ngrok.com/get-started/your-authtoken
3. Configure it:

```bash
ngrok config add-authtoken YOUR_AUTH_TOKEN
```

**Note:** Only needs to be done once per machine.

---

## Usage

### Start the Public Server

```bash
./start_public.sh
```

**Output:**
```
🚀 Starting Validation System with Public Access
==============================================

📊 Starting Streamlit UI...
⏳ Waiting for Streamlit to initialize...
✅ Streamlit running on http://localhost:8501

🌐 Starting ngrok tunnel...

🎉 Public URLs:
==============================================
  https: https://abc123.ngrok.io
  http: http://abc123.ngrok.io
==============================================

📝 Process IDs:
  Streamlit PID: 12345
  Ngrok PID: 12346

🎛️  Management:
  View logs: tail -f streamlit.log ngrok.log
  ngrok dashboard: http://localhost:4040
  Stop: ./stop_public.sh or kill 12345 12346

✨ Your validation system is now publicly accessible!
   Share the HTTPS URL above with your team
```

### Get Current URL

If you need to retrieve the URL later:

```bash
./get_public_url.sh
```

### Share with Team

Send the HTTPS URL to team members:
- Example: `https://abc123.ngrok.io`
- They can access from any browser
- No VPN or special setup needed
- Works on mobile devices too

### Stop the Server

```bash
./stop_public.sh
```

This stops both Streamlit and ngrok.

---

## Monitoring & Troubleshooting

### ngrok Dashboard

View real-time traffic: http://localhost:4040

**Features:**
- All HTTP requests/responses
- Request inspection
- Replay requests
- Connection status
- Traffic statistics

### View Logs

**Streamlit logs:**
```bash
tail -f streamlit.log
```

**ngrok logs:**
```bash
tail -f ngrok.log
```

**Both logs:**
```bash
tail -f streamlit.log ngrok.log
```

### Common Issues

#### "ngrok not found"

Install ngrok:
```bash
brew install ngrok  # macOS
```

#### "Authentication failed"

Add your auth token:
```bash
ngrok config add-authtoken YOUR_TOKEN
```

Get token from: https://dashboard.ngrok.com/get-started/your-authtoken

#### "Port already in use"

Stop existing services:
```bash
./stop_public.sh
# Wait a few seconds, then try again
./start_public.sh
```

#### "Cannot connect to ngrok tunnel"

1. Check if ngrok is running:
   ```bash
   pgrep -f ngrok
   ```

2. Check ngrok dashboard: http://localhost:4040

3. Restart everything:
   ```bash
   ./stop_public.sh
   ./start_public.sh
   ```

#### URL changes every restart

Free ngrok accounts get random URLs. To get a fixed URL:
1. Upgrade to ngrok paid plan
2. Reserve a domain
3. Use: `ngrok http 8501 --domain=your-domain.ngrok.io`

---

## Security Considerations

### What ngrok Exposes

When you run `./start_public.sh`, your validation UI becomes accessible to **anyone with the URL**.

### Best Practices

1. **Share URL carefully**
   - Only share with authorized users
   - URL is public - anyone with it can access

2. **Monitor access**
   - Check ngrok dashboard (http://localhost:4040) for traffic
   - Review who's accessing and when

3. **Stop when done**
   - Run `./stop_public.sh` when not in use
   - URL becomes invalid when stopped

4. **Use HTTPS**
   - Always share the HTTPS URL (not HTTP)
   - ngrok provides free SSL/TLS encryption

5. **Protect sensitive data**
   - Don't put sensitive info in validation facts
   - Azure credentials are server-side (not exposed)
   - Consider adding authentication (see below)

### Adding Password Protection

For basic password protection, modify `validation_ui.py`:

```python
import streamlit as st

# Add at the top of main()
def check_password():
    """Returns True if password is correct"""
    def password_entered():
        if st.session_state["password"] == "YOUR_PASSWORD_HERE":
            st.session_state["password_correct"] = True
            del st.session_state["password"]
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.text_input(
            "Password", type="password",
            on_change=password_entered, key="password"
        )
        return False

    elif not st.session_state["password_correct"]:
        st.text_input(
            "Password", type="password",
            on_change=password_entered, key="password"
        )
        st.error("😕 Password incorrect")
        return False

    else:
        return True

# In main(), add before render_sidebar():
if not check_password():
    st.stop()
```

### Enterprise Deployment

For production use, consider:
- **Authentication**: OAuth, SSO, or API keys
- **VPN**: Keep on private network
- **Cloud hosting**: Deploy to AWS/Azure/GCP
- **Reverse proxy**: nginx with authentication
- **Firewall rules**: IP allowlisting

---

## Advanced Usage

### Custom Subdomain (Paid)

Reserve a subdomain in ngrok dashboard, then:

```bash
ngrok http 8501 --domain=mycompany.ngrok.io
```

### Custom Port

Change Streamlit port in `start_public.sh`:
```bash
# Line ~28: Change 8501 to your port
streamlit run validation_ui.py --server.port=8502
ngrok http 8502
```

### Multiple Tunnels

Run multiple services:
```bash
# Terminal 1: Validation UI
ngrok http 8501

# Terminal 2: Another service
ngrok http 8502
```

### Configuration File

Create `ngrok.yml`:
```yaml
version: "2"
authtoken: YOUR_AUTH_TOKEN
tunnels:
  validation:
    proto: http
    addr: 8501
    domain: mycompany.ngrok.io  # Paid feature
```

Start with: `ngrok start validation`

---

## Cost

### Free Tier
- ✅ Random public URLs
- ✅ HTTPS encryption
- ✅ 1 simultaneous tunnel
- ✅ Basic inspection
- ❌ No custom domains
- ❌ URL changes on restart

### Paid Plans (Personal $10/month)
- ✅ Custom subdomain
- ✅ Reserved domain
- ✅ Multiple tunnels
- ✅ Advanced features

For most internal use, **free tier is sufficient**.

---

## Workflow Examples

### Daily Use

**Morning:**
```bash
./start_public.sh
# Copy HTTPS URL
# Share with team via Slack/email
```

**During day:**
- Team accesses validation UI
- Monitor via ngrok dashboard
- Check logs if issues

**Evening:**
```bash
./stop_public.sh
```

### Demo/Presentation

```bash
# Before presentation
./start_public.sh
./get_public_url.sh  # Get URL for slides

# During presentation
# Open HTTPS URL in browser
# Live demo of validation

# After presentation
./stop_public.sh
```

### Collaboration

```bash
# Team lead starts server
./start_public.sh

# Share URL in team chat
# "Validation UI available at: https://abc123.ngrok.io"

# Team members access from anywhere
# All see same data, can run validations

# End of session
./stop_public.sh
```

---

## Alternatives to ngrok

If ngrok doesn't meet your needs:

### Other Tunneling Services
- **Cloudflare Tunnel** (Free, custom domain)
- **Tailscale** (Private network, free for personal)
- **localtunnel** (Free, open source)
- **Expose** (Alternative to ngrok)

### Self-Hosted Options
- **SSH tunneling** (Requires server)
- **VPN** (WireGuard, OpenVPN)
- **Port forwarding** (Router configuration)

### Cloud Deployment
- **Heroku** (Easy deploy)
- **AWS EC2** (Full control)
- **Azure App Service** (Microsoft cloud)
- **Google Cloud Run** (Serverless)

---

## Files Created

- `start_public.sh` - Start UI with ngrok
- `stop_public.sh` - Stop all services
- `get_public_url.sh` - Get current URL
- `NGROK_GUIDE.md` - This guide
- `.streamlit.pid` - Streamlit process ID (auto-created)
- `.ngrok.pid` - ngrok process ID (auto-created)
- `streamlit.log` - Streamlit logs (auto-created)
- `ngrok.log` - ngrok logs (auto-created)

**Note:** `.pid` and `.log` files are temporary and auto-managed.

---

## Support

- **ngrok Docs**: https://ngrok.com/docs
- **ngrok Dashboard**: https://dashboard.ngrok.com
- **Streamlit Docs**: https://docs.streamlit.io

For validation system issues, see:
- `UI_GUIDE.md` - UI documentation
- `README.md` - Setup and usage
- `CODE_SUMMARY.md` - Technical details
