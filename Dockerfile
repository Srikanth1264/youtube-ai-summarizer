FROM python:3.13-slim
WORKDIR /app
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY requirements.txt .
RUN grep -v '^streamlit==' requirements.txt > /tmp/hosted.txt && pip install --no-cache-dir -r /tmp/hosted.txt 'uvicorn>=0.34,<1' 'websockets>=15,<17'
COPY caption_tracks.py chat_context.py gemini_health.py hosted_preview.py live_room.html live_room.py rag.py react_api.py summary_context.py voice_live.py ./
# The first boot must stay healthy before the hosting dashboard assigns an origin.
# Gateway API and voice routes still fail closed until the preview is configured.
ENV PREVIEW_ALLOW_BOOTSTRAP=1 PREVIEW_BIND_HOST=0.0.0.0 PORT=8080
EXPOSE 8080
CMD ["python", "-B", "hosted_preview.py"]
