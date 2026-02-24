FROM python:3.11-slim

# System deps: ffmpeg + build tools for librosa/opencv
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (layer cache)
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir -e .

# Data directories
RUN mkdir -p data/uploads data/runs data/logs

EXPOSE 8000

CMD ["uvicorn", "livecut.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
