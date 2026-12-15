# Card-free preview candidate: alwaysdata

Use the site's **User program** type, not a separate 24/7 service. Choose a Free personal account with its assigned alwaysdata.net address. The plan has 256 MB RAM and 1 GB disk; validate on the hosted account before sharing.

In an SSH session, put this repository in a private working directory under your home folder, create a Python 3.13 virtual environment, and install requirements without the local-only Streamlit package. Use pip's --no-cache-dir to conserve storage. Install uvicorn and websockets in the same environment.

Set the User program working directory to the checkout and its command to .venv/bin/python -B alwaysdata_preview.py. The provider supplies IP and PORT. Put PREVIEW_SITE_ORIGIN (the ChatGPT Site origin), PREVIEW_BACKEND_ORIGIN (your alwaysdata HTTPS origin), PREVIEW_ACCESS_CODE (a strong separate tester code), and GOOGLE_API_KEY in your host's environment, never in Git.

Test /health, allowed-origin access, YouTube captions for the demo, text replies and live voice before sharing anything. The host's outbound IP and memory behavior still need verification.

