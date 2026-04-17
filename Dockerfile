FROM python:3.11-slim

# Runtime + build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 gcc g++ python3-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir Cython==3.0.11 && \
    pip install --no-cache-dir -r requirements.txt

# Pre-download ArcFace model during build so startup is fast
RUN python -c "from insightface.app import FaceAnalysis; FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider'])"

COPY . .
RUN mkdir -p static/faces

EXPOSE 5000
CMD ["python", "app.py"]
