# YouTube AI Summarizer

Paste a public YouTube link, then ask about the video by text or voice. Get an English answer grounded in the transcript, with links to the moments that support it when timestamps are available.

**[Try the live demo](https://youtube-ai-summarizer-srikanth.aquaticrain32.chatgpt.site)** — no account or access code required. Load a video, then ask a text question or start a live voice session. Public voice sessions are limited to ten minutes, and the demo has shared usage limits.

## Problem statement

The answer you need might be 47 minutes into a two-hour podcast. Finding it shouldn't mean watching the whole episode or scrubbing through the timeline hoping to land on the right moment. The same problem comes up with long lectures, tutorials, and interviews.

## How this project solves it

Paste the YouTube link and ask a question in your own words. The app splits the video's captions into chunks, embeds them with Gemini, and indexes them in FAISS. It then embeds your question and uses similarity search to find the most relevant passages, even if you don't use the speaker's exact words. Gemini answers in English from those passages and links to the supporting timestamps when available. You can jump straight to the relevant moment, ask a follow-up, or request a summary of the whole video.

## What it does

- Loads usable English, Telugu, or Hindi captions when YouTube makes them available to the server. If the fetch fails, paste the transcript from YouTube instead.
- Builds a FAISS index from timestamped transcript chunks. The app reuses that index for follow-up questions; chat history helps interpret the question, not supply evidence.
- Streams cited answers. Whole-video summaries sample across the transcript; focused questions retrieve relevant chunks.
- Uses the same transcript index in live voice mode. Pasted transcripts without timestamps are supported, but the app does not invent timestamps.

## How LangChain powers the RAG pipeline

**At a glance:** captions → transcript chunks → Gemini embeddings → FAISS vector index. For a focused question: question → Gemini query embedding → FAISS similarity search → relevant transcript excerpts → Gemini answer with citations.

1. **Index the video.** Fetch usable YouTube captions, or accept a pasted transcript if the fetch fails. LangChain's `RecursiveCharacterTextSplitter` splits the text into overlapping chunks. Each chunk retains its source timestamp when one is available. `GoogleGenerativeAIEmbeddings` converts the chunks into vectors, and LangChain's FAISS integration stores those vectors alongside the text and metadata.
2. **Retrieve for a question.** LangChain's FAISS retriever embeds the question (or a context-expanded query for a follow-up) with the same Gemini embedding model and searches the existing index for the three closest chunks. It does not re-embed the transcript for each question.
3. **Generate a grounded answer.** LangChain builds a prompt from the question and the retrieved excerpts, then streams an English answer through Gemini Flash-Lite. The backend maps citation markers to actual caption times. If the transcript doesn't support an answer, the model is instructed to say so.

Whole-video summaries use a separate path that reads or samples chunks across the full video rather than relying on three nearest results. The live voice mode uses the same transcript index for retrieval.

## Architecture and repository layout

The React frontend is hosted on ChatGPT Sites. The Python API and WebSocket voice gateway run on Railway. The editable React frontend is under `react_ui/`; the backend is at the repository root.

| File | Responsibility |
| --- | --- |
| `react_ui/` | React/Vite frontend source. |
| `rag.py` | Transcript ingestion, chunking, Gemini embeddings, FAISS retrieval, and answer generation. |
| `caption_tracks.py` | Selects usable caption tracks and skips tracks with little spoken content. |
| `react_api.py` | Video loading, chat streaming, timestamp citations, and voice-room setup. |
| `chat_context.py`, `summary_context.py` | Follow-up context, citation rendering, and full-video summary selection. |
| `hosted_preview.py` | Hosted HTTP/WebSocket gateway, allowed frontend origin, and shared request limits. |
| `live_room.py`, `live_room.html`, `voice_live.py` | Live conversation and audio handling. |
| `gemini_health.py` | Error classification and retry behavior. |
| `Dockerfile`, `requirements.txt` | Reproducible backend build and Python dependencies. |

The app uses Gemini 3.5 Flash-Lite for text, Gemini Embedding 2 for embeddings, and Gemini 3.8 Live for live audio. The hosting notes for Render, Alwaysdata, and Back4app describe earlier deployment experiments; they are not the current production setup.

## Run the React app locally

Prerequisites: Python 3.13 and Node.js 24 (versions used for the verification).

```sh
python -m pip install -r requirements.txt
cd react_ui
npm ci
npm run build
cd ..
python react_api.py
```

Open http://127.0.0.1:8765 in your browser. Keep `VITE_PREVIEW_API` unset for local same-origin development. The UI can open without a key; video indexing, chat, and voice need a valid `GOOGLE_API_KEY` set **only** in the Python process environment. Allow the microphone only when using live voice. For a separately hosted frontend, set `VITE_PREVIEW_API` to your own backend origin at build time and configure the backend to allow your site's origin. Do not put secrets in `VITE_*` variables; the client bundle is public.

## Run the offline regression tests

In a Python virtual environment, install dependencies and run:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -v
```

The tests use synthetic transcripts and fake services. They cover caption selection, retrieval context, timestamp citations, retries, summaries, and voice grounding. No API key is required.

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
