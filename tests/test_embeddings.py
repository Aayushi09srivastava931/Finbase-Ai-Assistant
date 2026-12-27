"""The real embedding model, and parity between its two backends."""

from dataclasses import replace

import numpy as np
import pytest

from app.config import Settings
from app.services.embeddings import create_embedder

pytestmark = pytest.mark.model

TEXTS = [
    "What is the foreclosure fee?",
    "How much do I pay when closing my loan early?",
    "Which documents are accepted for KYC?",
    "A much longer passage about charges, rates and eligibility. " * 60,  # truncated
]


@pytest.fixture(scope="module")
def reference():
    return create_embedder(Settings())


def test_vectors_have_the_expected_shape_and_meaning(reference):
    vectors = np.array(reference.embed_documents(TEXTS))

    assert vectors.shape == (4, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]


def test_onnx_backend_matches_sentence_transformers(reference):
    onnx = create_embedder(replace(Settings(), embedding_backend="onnx"))
    expected = np.array(reference.embed_documents(TEXTS))
    actual = np.array(onnx.embed_documents(TEXTS))

    assert np.all(np.sum(expected * actual, axis=1) > 0.999)
