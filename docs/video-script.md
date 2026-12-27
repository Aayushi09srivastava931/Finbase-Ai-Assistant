# Five-minute video script

Read the plain text aloud. Lines in italics say what to show. The timings leave a little room under the five-minute limit.

## The problem (0:00–0:25)

*Show the app's welcome screen.*

FinBase customers ask about rates, fees, limits and rules spread across six policy documents. A general chatbot can answer these confidently and wrongly. My assistant answers only from the documents, shows its sources and says when it doesn't know.

## Architecture (0:25–0:55)

*Show `architecture.png`.*

There are two pipelines. Ingestion runs once: extract, clean, chunk, embed and store in ChromaDB. Each question then goes through retrieval, Gemini and a set of checks before it reaches a FastAPI response and the React interface.

## Preprocessing and chunking (0:55–1:50)

*Show page 1 of `sample_1.pdf`, pointing at the black squares.*

The documents were noisier than they look. The rupee sign is drawn as a black square that extracts as the letter I, so I restore it using the font. Tables split across pages lost their column names, so I carry the header over. About ten FAQs repeat a hundred times and whole sections repeat with new serial numbers, so I keep one copy, while any different amount or rate stays.

Chunks never cross a section, are about 700 characters with 100 overlap, and each FAQ is its own chunk. Table rows become "header: value" text. That gives 158 chunks.

## Embeddings and retrieval (1:50–2:30)

*Show `retriever.py`.*

I use MiniLM embeddings, which run locally and free. Retrieval combines vector search with BM25 keyword search, searches each half of a two-part question separately and keeps the top five. Keyword search matters: with vectors alone, one question was missed completely.

## Prompt, model and safeguards (2:30–3:00)

*Show the system prompt in `llm_service.py`.*

The model is Gemini 3.5 Flash-Lite, chosen for its free quota. It must use only the passages, copy figures exactly and report conflicts. It returns structured JSON. The backend rejects any figure that isn't in the passages and builds citations from stored metadata, so a source can't be invented.

## Demo (3:00–4:00)

*Ask each question and wait for the answer.*

1. "What is the foreclosure charge if I close my personal loan before 24 months?" Point out the answer and open a source.
2. "And after that?" Point out the rewritten question.
3. "Over which year is spending counted for the FinBase Luxe annual fee waiver?" The documents disagree, and the answer says so.
4. "Does FinBase offer a 30-year home loan?" It declines instead of guessing.

## Evaluation and trade-offs (4:00–4:35)

*Show the results section of the README.*

I wrote 30 questions with expected answers. Every one was found in the top five, with a mean reciprocal rank of 0.84. 29 of 30 passed, and all four unanswerable questions were declined. I also read every answer: one missed a PAN rule, and one didn't point out a conflict. I wrote and tuned against these questions, so new ones would likely score lower. I tested a category filter too, and switched it off because it made ranking worse.

## What I'd improve (4:35–4:55)

I'd add a reranker for facts buried in lists, a question set written by someone else, streaming, rate limiting and caching.
