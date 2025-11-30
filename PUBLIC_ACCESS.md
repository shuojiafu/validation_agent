# Public Access Quick Reference

## Make Your Validation UI Public

Share your validation system with team members anywhere in the world using ngrok.

---

## Quick Commands

```bash
# Start public server (get HTTPS URL to share)
./start_public.sh

# Get the current public URL
./get_public_url.sh

# Stop the public server
./stop_public.sh
```

---

## First Time Setup

### 1. Ensure ngrok is installed
Already installed at: `/opt/homebrew/bin/ngrok` ✅

### 2. Get free ngrok account
1. Sign up at https://ngrok.com (free)
2. Get auth token from https://dashboard.ngrok.com/get-started/your-authtoken
3. Run once:
   ```bash
   ngrok config add-authtoken YOUR_AUTH_TOKEN
   ```

### 3. Start sharing!
```bash
./start_public.sh
```

---

## What You Get

**Public HTTPS URL** (example: `https://abc123.ngrok.io`)
- Share with anyone
- Works on any device
- No VPN needed
- Free SSL encryption included

**Access from anywhere:**
- Team member's laptop
- Mobile phone
- Client's office
- Remote locations

**Monitor traffic:**
- View dashboard: http://localhost:4040
- See all requests
- Inspect traffic
- Debug issues

---

## Typical Workflow

### Morning Setup
```bash
./start_public.sh
# Copy the HTTPS URL shown
# Share URL with team via email/Slack
```

### During Work
- Team accesses validation UI via HTTPS URL
- Everyone sees same data
- Can run validations from anywhere
- Monitor via ngrok dashboard (http://localhost:4040)

### End of Day
```bash
./stop_public.sh
# Shuts down public access
```

---

## Security Notes

⚠️ **Important:**
- Anyone with the URL can access (no password by default)
- Only share with authorized users
- URL changes each time you restart (free tier)
- Always use HTTPS (not HTTP)
- Stop server when not needed

For password protection and enterprise features, see `NGROK_GUIDE.md`

---

## Troubleshooting

**"ngrok: not found"**
```bash
brew install ngrok
```

**"Authentication failed"**
- Get token: https://dashboard.ngrok.com/get-started/your-authtoken
- Run: `ngrok config add-authtoken YOUR_TOKEN`

**"Port already in use"**
```bash
./stop_public.sh
# Wait 5 seconds
./start_public.sh
```

**Can't find URL**
```bash
./get_public_url.sh
# Or visit: http://localhost:4040
```

---

## Full Documentation

See `NGROK_GUIDE.md` for:
- Detailed setup instructions
- Security best practices
- Advanced configuration
- Custom domains
- Alternatives to ngrok
- Enterprise deployment options

---

## Scripts Included

| Script | Purpose |
|--------|---------|
| `start_public.sh` | Start Streamlit + ngrok, get public URL |
| `stop_public.sh` | Stop all services |
| `get_public_url.sh` | Display current public URL |

---

## Example

```bash
$ ./start_public.sh

🚀 Starting Validation System with Public Access
==============================================

📊 Starting Streamlit UI...
✅ Streamlit running on http://localhost:8501

🌐 Starting ngrok tunnel...

🎉 Public URLs:
==============================================
  https: https://a1b2c3.ngrok.io
  http: http://a1b2c3.ngrok.io
==============================================

✨ Your validation system is now publicly accessible!
   Share the HTTPS URL above with your team
```

**Share:** `https://a1b2c3.ngrok.io` with your team!

---

## Need Help?

- **ngrok Guide**: `NGROK_GUIDE.md` (detailed documentation)
- **UI Guide**: `UI_GUIDE.md` (how to use the validation system)
- **README**: `README.md` (project overview)
- **ngrok Dashboard**: http://localhost:4040 (when running)
- **ngrok Support**: https://ngrok.com/docs
