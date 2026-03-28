# Frontend (GitHub Pages)

## What It Does

- Collect user name
- Call backend `/session`
- Join Agora RTC with returned credentials
- Publish local microphone
- Call backend `/start-agent`
- Subscribe and play remote audio
- End button leaves channel and cleans resources

## Configure API URL

Edit `docs/app.js`:

```js
const API_BASE_URL = "https://your-render-service.onrender.com";
```

For local integration:

```js
const API_BASE_URL = "http://127.0.0.1:8000";
```

## Local Static Serving

```powershell
cd docs
python -m http.server 8085
```

Then open `http://localhost:8085`.
