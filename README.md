# YouTube AI Summarizer

Paste a public YouTube link and ask questions about what was said, without watching the whole video. The app answers in English using the transcript, and links to the supporting moments when timestamps are available.

**[Try the live demo](https://youtube-ai-summarizer-srikanth.aquaticrain32.chatgpt.site)** — no account or access code required. Load a video, then ask a text question or start a live voice session. Public voice sessions are limited to ten minutes, and the demo has shared usage limits.

## What it does

- Loads usable English, Telugu, or Hindi captions when YouTube makes them available to the server. If the fetch fails, paste the transcript from YouTube instead.
- Builds a FAISS index from timestamped transcript chunks. The app reuses that index for follow-up questions; chat history helps interpret the question, not supply evidence.
- Streams cited answers. Whole-video summaries sample across the transcript; focused questions retrieve relevant chunks.
- Uses the same transcript index in live voice mode. Pasted transcripts without timestamps are supported, but the app does not invent timestamps.

## Architecture and repository layout

The React frontend is hosted on ChatGPT Sites. The Python API and WebSocket voice gateway run on Railway. **This repository currently contains the backend; the deployed React source is not included here yet.**

| File | Responsibility |
| --- | --- |
| `rag.py` | Transcript ingestion, chunking, Gemini embeddings, FAISS retrieval, and answer generation. |
| `caption_tracks.py` | Selects usable caption tracks and skips tracks with little spoken content. |
| `react_api.py` | Video loading, chat streaming, timestamp citations, and voice-room setup. |
| `chat_context.py`, `summary_context.py` | Follow-up context, citation rendering, and full-video summary selection. |
| `hosted_preview.py` | Hosted HTTP/WebSocket gateway, allowed frontend origin, and shared request limits. |
| `live_room.py`, `live_room.html`, `voice_live.py` | Live conversation and audio handling. |
| `gemini_health.py` | Error classification and retry behavior. |
| `Dockerfile`, `requirements.txt` | Reproducible backend build and Python dependencies. |

The app uses Gemini 3.5 Flash-Lite for text, Gemini Embedding 2 for embeddings, and Gemini 3.8 Live for live audio. The hosting notes for Render, Alwaysdata, and Back4app describe earlier deployment experiments; they are not the current production setup.

## Run a local backend smoke check

With Docker running, build and start the backend from this repository:

```sh
docker build -t youtube-ai-summarizer .
docker run --rm -p 127.0.0.1:8080:8080 youtube-ai-summarizer
```

Open `http://127.0.0.1:8080/health`. A `200` response with `{"ready": false}` is expected without hosted configuration: it means the server started but chat and voice are locked. It does not prove YouTube or Gemini connectivity.

For a full deployment, supply `GOOGLE_API_KEY` only through the backend host's environment settings. Set `PREVIEW_SITE_ORIGIN` and `PREVIEW_BACKEND_ORIGIN` to the exact frontend and backend origins, with no trailing path. Keep the default access-code mode and set `PREVIEW_ACCESS_CODE`, or explicitly opt into the rate-limited public-demo mode with `PREVIEW_PUBLIC_DEMO=1`. Set `PREVIEW_ALLOW_BOOTSTRAP=0` once configured. Never commit keys or ship them in the frontend.

## Try it

1. Load [this public test video](https://www.youtube.com/watch?v=UF8uR6Z6KLc).
2. Ask: “What are the three stories in this talk?” Open one timestamp to jump to the source.
3. Ask a follow-up or try **Start live conversation**. Voice requires browser microphone permission.

Only use public videos and transcripts you are allowed to share. Questions, relevant transcript text, and live microphone audio are sent to Google Gemini for processing. Do not paste confidential material.

Project owner: [Srikanth Anegalla](https://github.com/Srikanth1264). AI-assisted changes are noted in commit history.
