# FinBase AI customer support assistant

## Problem statement

FinBase customers ask about rates, fees, limits and rules spread across six policy documents. A general chatbot answers such questions from its training data, which can produce a confident and wrong figure. This assistant answers only from the FinBase documents, shows where each answer came from, and says so when the documents don't cover a question.

## Project overview

A retrieval-augmented generation (RAG) application: a FastAPI backend that indexes the PDFs into ChromaDB and answers with Google Gemini, and a React interface for customers.

## Features

- Grounded answers with citations showing the PDF, page, section and policy reference
- Clickable sources that open the PDF at the cited page
- Abstention when nothing relevant is found or the passages don't answer the question
- A check that every figure in an answer appears in the retrieved passages
- Follow-up questions, resolved from the conversation and retrieved afresh
- Hybrid search (vectors and keywords), part-by-part search for two-part questions and relevance scores
- Handling for noisy PDFs: missing rupee signs, tables split across pages and repeated text
- Incremental indexing, request logging, tests and an evaluation script

## Technology stack

| Component | Technology |
|---|---|
| Backend | Python 3.11, FastAPI |
| PDF extraction | PyMuPDF |
| Chunking | LangChain `RecursiveCharacterTextSplitter` |
| Embeddings | Sentence Transformers, `all-MiniLM-L6-v2` |
| Vector database | ChromaDB |
| Keyword search | BM25 (`rank-bm25`) |
| LLM | Google Gemini through the `google-genai` SDK |
| Frontend | React 19, Vite 6 |
| Testing | Pytest |
| Deployment | Render (backend), Vercel (frontend), Docker |

## System architecture

![Architecture](architecture.png)

## RAG pipeline explanation

**Ingestion** runs when the index is built or a PDF changes, never per question: extract, clean, chunk, embed and store.

**Query** runs for every question:

1. Rewrite a follow-up into a standalone question, using the session history.
2. Embed the question and search by vector and keyword.
3. Stop with a "not found" reply if the best match is below the relevance threshold.
4. Send the question and passages to Gemini with the grounding prompt.
5. Verify the reply, then attach citations from the stored metadata.

## Dataset description

| File | Subject | Category |
|---|---|---|
| `sample_1.pdf` | Fixed deposits and wealth products | `fixed_deposits_wealth` |
| `sample_2.pdf` | Payments, UPI and refund settlement | `payments_upi` |
| `sample_3.pdf` | Credit cards | `credit_cards` |
| `sample_4.pdf` | Savings accounts and banking operations | `savings_banking` |
| `sample_5.pdf` | Personal loans | `personal_loans` |
| `sample_6.pdf` | KYC, compliance and security | `kyc_security` |

Each file has about 25 pages: a few policy sections, fee tables, many near-identical operational sections and a directory of 100 FAQ entries that repeat about ten questions. The files go in `backend/data/`.

## Document preprocessing

- PyMuPDF extracts text with font size, weight and position, page by page.
- These PDFs draw the rupee sign as a black square from a symbol font, which extracts as the letter "I". It is restored to "₹" using the font name.
- Tables are extracted separately, and each row becomes `Header: value; Header: value`, so a figure never loses its column name. A table that continues on the next page takes its headers from the shaded header row.
- Markdown symbols, contents-page links and any repeated page headers or footers are removed.
- Lines broken by page layout are rejoined, including long FAQ questions.
- Text repeated with only new serial numbers is kept once. Amounts, rates and time limits are compared as written, so a different value is never dropped.
- Figures are never altered. Two amounts are malformed in the source PDFs ("₹5,00,0" and "₹1,00,0") and are left as they are.

## Chunking strategy

Chunks never cross a section boundary. Within a section, text is split at paragraphs, then lines, then sentences, at 700 characters with 100 characters of overlap. Each FAQ entry gets its own chunk, kept whole up to 1,050 characters. Each chunk starts with its product and section heading, and carries source, page, section, category and policy reference. The six PDFs produce 158 chunks.

## Embedding model

`all-MiniLM-L6-v2` gives 384-dimension vectors, runs locally at no cost and suits a corpus this small. The same model embeds documents and questions. `EMBEDDING_BACKEND=onnx` runs it through ONNX Runtime without PyTorch for low-memory hosting; a test checks that both backends give matching vectors.

## Vector database

ChromaDB, persisted in `backend/vector_store/`, using cosine distance. A manifest records each PDF's SHA-256 hash and the indexing settings. Unchanged files are skipped, changed files are replaced, removed files are deleted, and a change of model or chunk settings rebuilds the index.

## Retrieval strategy

- Vector search and BM25 results are combined with reciprocal rank fusion, so exact terms such as policy codes are not missed.
- A two-part question is also searched one part at a time, and the results take turns, so each part gets its best passage.
- The top five chunks are used.
- If the best cosine similarity is below 0.30, the model is not called. Questions about products FinBase doesn't offer can score well above this, so the grounding prompt is what declines them.
- Near-identical chunks that differ only in policy code are shown to the model once.
- A category filter is available (`USE_CATEGORY_FILTER=true`) but off by default, because it lowered ranking quality in the comparison below.

## LLM and prompt strategy

The default model is `gemini-3.5-flash-lite`, chosen for its free-tier quota. The system prompt limits the model to the supplied passages, requires exact figures, every applicable condition and every listed charge, asks it to report conflicting values, forbids mixing products, and treats documents and questions as data rather than instructions. It also tells the model not to quote section numbers, because some FAQ entries in the documents cite the wrong one. The model returns structured JSON: whether the passages support an answer, the answer, and which passages it used.

The backend then:

- rejects an answer containing a figure that isn't in the passages or the question, retries once, and otherwise abstains
- rejects an answer that cites no real passage
- builds citations from stored metadata, so the model cannot invent a reference, and lists policy sections ahead of FAQ entries

## API documentation

Interactive documentation is at `http://localhost:8000/docs`.

| Method and path | Purpose |
|---|---|
| `POST /api/chat` | Ask a question |
| `DELETE /api/chat/{conversation_id}` | Forget a conversation |
| `GET /api/health` | Index size and configuration status |
| `GET /api/documents/{name}` | Open an indexed PDF |

Request:

```json
{ "question": "What is the UPI daily limit?", "conversation_id": "optional-session-id" }
```

Response:

```json
{
  "answer": "…",
  "sources": [
    { "document": "sample_2.pdf", "category": "payments_upi", "section": "…",
      "page": 1, "clause": "…", "relevance": 0.71, "snippet": "…" }
  ],
  "grounded": true,
  "conversation_id": "…",
  "standalone_question": "What is the UPI daily limit?"
}
```

Errors return `{ "detail": "message" }` with status 422 (invalid input), 429 (quota used up), 503 (service or knowledge base unavailable) or 504 (timeout).

## Installation instructions

You need Python 3.11, Node.js 20 or later and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
cd backend
python3.11 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then set LLM_API_KEY

cd ../frontend
npm install
```

## Environment variables

Backend (`backend/.env`):

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | none | Gemini API key |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Gemini model |
| `VECTOR_DB_PATH` | `./vector_store` | Where the index is stored |
| `FRONTEND_URL` | `http://localhost:5173` | Allowed browser origins, comma-separated |
| `EMBEDDING_BACKEND` | `sentence-transformers` | Or `onnx` |

Optional tuning: `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K`, `SEARCH_MODE`, `MIN_SIMILARITY`, `USE_CATEGORY_FILTER`.

Frontend (`frontend/.env`): `VITE_API_URL`, default `http://localhost:8000`.

## Running the backend

```bash
cd backend
source venv/bin/activate
python -m app.ingest --inspect    # build the index and print sample chunks
uvicorn app.main:app --reload
```

The server also indexes new or changed PDFs when it starts. The first run downloads the embedding model.

## Running the frontend

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Evaluation methodology

`backend/app/evaluation/test_questions.json` holds 30 questions: direct, numerical, conditional, comparison, multi-condition, multi-part, cross-document, paraphrased, conflicting information, exclusion, follow-up and unanswerable. Each answerable one records the expected answer, source document, section, the phrases the answer must include and the text that proves it.

- **Retrieval:** hit rate, precision@K, recall@K and mean reciprocal rank. A chunk is relevant if it comes from an expected document and contains the evidence.
- **Answers:** correctness, completeness, citation accuracy and precision, false abstention, abstention on unanswerable questions and hallucination rate.
- **Comparison:** chunk size, overlap, top-k, search method, category filter, two-part search and embedding model, changing one at a time.

```bash
cd backend
python -m app.evaluation.evaluate --answers    # writes app/evaluation/results.md
python -m app.evaluation.evaluate --compare    # writes app/evaluation/comparison.md
(cd .. && pytest)                              # unit and integration tests
```

Automated scores check for required phrases, so the generated report also lists every answer for manual review.

## Evaluation results

Measured on December 28, 2026 against the six PDFs, with `gemini-3.5-flash-lite`. Full answers are in [results.md](backend/app/evaluation/results.md).

| Retrieval (24 answerable questions without history) | Result |
|---|---|
| Hit rate@5 | 100% |
| Precision@5 | 42.5% |
| Recall@5 | 88.3% |
| Mean reciprocal rank | 0.844 |

Most questions have only a few relevant chunks, so five results can't all be relevant.

| Answers (30 questions) | Result |
|---|---|
| Passed | 29 of 30 |
| Answer correctness | 100% |
| Completeness | 100% |
| Citation accuracy | 96.2% |
| Citation precision | 100% |
| Unanswerable questions declined | 4 of 4 |
| False abstentions | 0% |
| Hallucination rate (a figure not found in the retrieved passages) | 0% |

**Manual review** of every answer found two problems:

- **Q12, failed:** "Do I need a PAN card for a personal loan, and what is the minimum salary?" The salary is right, but the PAN rule, one line in a list of ID documents in the KYC file, was not retrieved. The answer says it isn't covered.
- **Q22, passed the automated check but incomplete:** the answer gives the schedule's rule (compensation beyond T+5 for merchant debits) without saying that the policy section says beyond T+2.

**Read these numbers with care.** The questions were written after reading the documents, and the retrieval settings and prompt were adjusted using them, so expect lower scores on new questions. The first answer run passed 28 of 30: one answer left out a card's annual fee, which led to the rule about listing every charge.

### Configuration comparison

Retrieval only. One setting changes per row.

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

- Hybrid search beat vector-only search: it found every question, and MRR rose from 0.785 to 0.844.
- The category filter lowered MRR and improved nothing, so it is off.
- Top-k 5 gives the best recall. Top-k 3 misses one question completely.
- Two-part search made little difference on this set.
- Chunk size and overlap differ by about one question's worth, so 700 and 100 were kept.
- `bge-small-en-v1.5` ranks the first relevant chunk higher but misses one question, so `all-MiniLM-L6-v2` was kept.

## Deployment URL

Not deployed yet. See [docs/deployment.md](docs/deployment.md).

## Limitations

- The source documents disagree in places. The card fee waiver uses the membership year in one place and the calendar year in another, and merchant debit compensation starts after T+2 in one place and T+5 in another. A conflict is not always pointed out.
- A fact mentioned in passing, such as one item in a list, can be missed when a question spans two documents.
- The figure check catches invented numbers, but not a real number attached to the wrong condition.
- Carrying table headers across pages relies on the header row being shaded. Scanned pages would need OCR.
- Conversation history is held in memory and is lost on restart.
- The public API has no rate limit of its own, so heavy use can exhaust the free Gemini quota.
- Free hosting sleeps when idle, so the first request after a pause is slow.

## Future improvements

- A cross-encoder reranker, aimed at the missed PAN rule above
- A held-out question set written by someone else
- Streaming responses
- Persistent conversations and per-user rate limits
- Caching of repeated questions
- An evaluation dashboard
