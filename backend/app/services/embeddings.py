"""Embedding generation with all-MiniLM-L6-v2.

Two interchangeable backends run the same model weights and return the same
normalised vectors:

* ``sentence-transformers`` (default): the reference implementation.
* ``onnx``: ONNX Runtime only, without PyTorch, for hosts with little memory.

tests/test_embeddings.py checks that the two agree.
"""

from __future__ import annotations

import logging
from typing import Protocol, Sequence

import numpy as np

from app.config import Settings

logger = logging.getLogger(__name__)

# Sentence Transformers truncates all-MiniLM-L6-v2 input at 256 word pieces.
MAX_SEQUENCE_LENGTH = 256
BATCH_SIZE = 32


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._model = SentenceTransformer(model_name, cache_folder=cache_dir)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts),
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class OnnxEmbedder:
    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        import onnxruntime
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        self.model_name = model_name
        model_path = hf_hub_download(model_name, "onnx/model.onnx", cache_dir=cache_dir)
        tokenizer_path = hf_hub_download(model_name, "tokenizer.json", cache_dir=cache_dir)

        self._tokenizer = Tokenizer.from_file(tokenizer_path)
        self._tokenizer.enable_truncation(max_length=MAX_SEQUENCE_LENGTH)
        self._tokenizer.enable_padding()

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self._session = onnxruntime.InferenceSession(
            model_path, sess_options=options, providers=["CPUExecutionProvider"]
        )
        self._input_names = {node.name for node in self._session.get_inputs()}

    def _embed_batch(self, texts: list[str]) -> np.ndarray:
        encodings = self._tokenizer.encode_batch(texts)
        inputs = {
            "input_ids": np.array([e.ids for e in encodings], dtype=np.int64),
            "attention_mask": np.array([e.attention_mask for e in encodings], dtype=np.int64),
            "token_type_ids": np.array([e.type_ids for e in encodings], dtype=np.int64),
        }
        feed = {name: value for name, value in inputs.items() if name in self._input_names}
        token_embeddings = self._session.run(None, feed)[0]

        # Mean pooling over real tokens, then L2 normalisation.
        mask = inputs["attention_mask"][..., None].astype(np.float32)
        pooled = (token_embeddings * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)
        return pooled / np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        texts = list(texts)
        vectors: list[list[float]] = []
        # Small batches keep peak memory low on 512 MB hosts.
        for start in range(0, len(texts), 8):
            vectors.extend(self._embed_batch(texts[start : start + 8]).tolist())
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def create_embedder(settings: Settings) -> Embedder:
    """Load the embedding model once; callers keep and reuse the instance."""
    cache_dir = str(settings.model_cache_dir)
    logger.info(
        "Loading embedding model %s (%s backend)",
        settings.embedding_model,
        settings.embedding_backend,
    )
    if settings.embedding_backend == "onnx":
        return OnnxEmbedder(settings.embedding_model, cache_dir)
    if settings.embedding_backend == "sentence-transformers":
        return SentenceTransformerEmbedder(settings.embedding_model, cache_dir)
    raise ValueError(f"Unknown EMBEDDING_BACKEND: {settings.embedding_backend!r}")
