# Configuration comparison

Run on 2026-12-28, retrieval only. One setting changes per row; the similarity threshold is 0.3 unless the row says otherwise.

| Configuration | Chunks | Hit rate | Precision@K | Recall@K | MRR |
|---|---|---|---|---|---|
| Current settings (700/100, k=5, hybrid) | 158 | 100.0% | 42.5% | 88.3% | 0.844 |
| Chunk size 500 | 189 | 100.0% | 45.0% | 88.9% | 0.802 |
| Chunk size 1000 | 133 | 100.0% | 43.3% | 89.1% | 0.851 |
| Overlap 0 | 158 | 100.0% | 42.5% | 88.9% | 0.844 |
| Overlap 150 | 158 | 100.0% | 44.2% | 88.3% | 0.844 |
| Top-k 3 | 158 | 95.8% | 55.6% | 72.4% | 0.833 |
| Top-k 4 | 158 | 100.0% | 49.0% | 83.6% | 0.844 |
| Vector search only | 158 | 95.8% | 41.7% | 84.4% | 0.785 |
| With category filter | 158 | 100.0% | 42.5% | 88.3% | 0.816 |
| Without two-part search | 158 | 100.0% | 41.7% | 87.2% | 0.847 |
| Embeddings: bge-small-en-v1.5 (no threshold) | 158 | 95.8% | 40.8% | 84.3% | 0.882 |
