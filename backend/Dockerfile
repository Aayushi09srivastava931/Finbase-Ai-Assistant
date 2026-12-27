# Low-memory image: ONNX embeddings, no PyTorch.
FROM python:3.11-slim

WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 EMBEDDING_BACKEND=onnx

# Override with --build-arg PIP_INDEX_URL=... behind a package mirror.
ARG PIP_INDEX_URL=https://pypi.org/simple
COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt

COPY app ./app
COPY data ./data
# Downloads the model and builds the index into the image.
RUN python -m app.ingest

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
