FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN grep -v '^streamlit==' requirements.txt > /tmp/hosted.txt && pip install --no-cache-dir -r /tmp/hosted.txt 'uvicorn>=0.34,<1' 'websockets>=15,<17'
COPY caption_tracks.py chat_context.py gemini_health.py hosted_preview.py live_room.html live_room.py rag.py react_api.py summary_context.py voice_live.py ./
CMD ["python", "-B", "hosted_preview.py"]
