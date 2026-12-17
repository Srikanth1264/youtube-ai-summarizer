# AGENTS.md

## Project
YouTube AI Summarizer answers questions about public YouTube videos in English. The Python backend uses LangChain, Gemini embeddings, and FAISS. Gemini Live uses the same transcript evidence for voice answers.

## Code map
- `react_ui/`: React/Vite frontend; editable source is in `src/`.
- `rag.py`, `caption_tracks.py`: caption selection, ingestion, chunking, embeddings, and retrieval.
- `summary_context.py`, `chat_context.py`: full-video summary context, follow-up memory, and citations.
- `react_api.py`, `hosted_preview.py`: local API and hosted HTTP/WebSocket gateway.
- `live_room.py`, `live_room.html`, `voice_live.py`: live conversation and audio.
- `gemini_health.py`: API error handling and retries.

## Checks
- Build the React frontend from `react_ui/` with `npm ci` and `npm run build`.
- Install Python dependencies with `python -m pip install -r requirements.txt` in a virtual environment.
- Run offline regression tests with `python -m unittest discover -v` from the repository root.
- See the README for Docker startup and live smoke checks. Run live checks only with public data and explicitly configured credentials.

## Guardrails
- Keep answers grounded in retrieved caption text. Never invent a citation or timestamp.
- Reuse the video index for follow-up questions; summaries should cover the whole video.
- Do not commit credentials, access codes, confidential code, or private transcripts.
- Keep tests offline with fakes; do not send requests to YouTube or Gemini in the unit suite.
- Keep public demo limits and mic consent intact unless explicitly changing them.