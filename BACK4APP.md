# Back4app Containers preview

Import https://github.com/Srikanth1264/youtube-ai-summarizer, branch main. Select **Free ($0)**, root Dockerfile, container HTTP port **8080**. If a card is requested, stop.

Initial runtime settings:
- PREVIEW_BIND_HOST = 0.0.0.0
- PORT = 8080
- PREVIEW_ALLOW_BOOTSTRAP = 1

On first boot the health path /health returns ready=false; all demo endpoints remain locked. Use the actual HTTPS URL assigned by Back4app, not a guessed hostname.

After the URL is assigned, configure these runtime secrets and settings:
- PREVIEW_BACKEND_ORIGIN = the assigned HTTPS b4a.run origin, without a path
- PREVIEW_SITE_ORIGIN = https://youtube-ai-summarizer-srikanth.aquaticrain32.chatgpt.site
- PREVIEW_ACCESS_CODE = a random secret of at least 20 characters, shared only with testers
- GOOGLE_API_KEY = the Gemini API key, entered securely in the host dashboard
- Remove PREVIEW_ALLOW_BOOTSTRAP (or set it to 0) and redeploy.

The source repository does not contain or need credentials. Check health, unauthorized request rejection, transcript ingestion, text answers, and live voice on the actual host before sharing the Sites URL.

