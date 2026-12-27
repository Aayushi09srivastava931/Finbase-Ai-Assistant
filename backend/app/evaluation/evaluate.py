"""Evaluates retrieval and answers against test_questions.json.

    python -m app.evaluation.evaluate             retrieval metrics (no API key needed)
    python -m app.evaluation.evaluate --answers   also generate and score answers
    python -m app.evaluation.evaluate --compare   compare retrieval configurations

Answer generation is paced for the Gemini free tier and cached, so an
interrupted run resumes where it stopped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import time
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

from app.config import Settings, get_settings
from app.ingest import sync_index
from app.services.embeddings import Embedder, create_embedder
from app.services.grounding import unsupported_figures
from app.services.llm_service import SYSTEM_PROMPT, GeminiClient, LLMError
from app.services.memory import ConversationMemory
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
CACHE = HERE / ".cache" / "answers.json"


def normalise(text: str) -> str:
    return " ".join(text.lower().replace(",", "").split())


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text())


def expected_sources(item: dict) -> list[str]:
    source = item.get("expected_source", [])
    return [source] if isinstance(source, str) else source


def is_answerable(item: dict) -> bool:
    return item.get("answerable", True)


def is_relevant(item: dict, source: str, text: str) -> bool:
    """A chunk is relevant if it is from an expected document and holds the evidence."""
    body = normalise(text)
    return source in expected_sources(item) and any(
        normalise(evidence) in body for evidence in item["evidence"]
    )


# ----------------------------------------------------------------- retrieval


def evaluate_retrieval(
    retriever: Retriever, store: VectorStore, questions: list[dict]
) -> tuple[dict, list[dict]]:
    corpus = store.all_chunks()
    rows: list[dict] = []
    for item in questions:
        if item.get("previous"):  # follow-ups need the LLM rewrite
            continue
        result = retriever.retrieve(item["question"])
        row = {
            "id": item["id"],
            "type": item["type"],
            "answerable": is_answerable(item),
            "best_similarity": round(result.best_similarity, 3),
            "retrieved": len(result.chunks),
        }
        if is_answerable(item):
            total = sum(is_relevant(item, c.metadata["source"], c.text) for c in corpus)
            if total == 0:
                raise SystemExit(f"{item['id']}: no indexed chunk contains its evidence")
            hits = [is_relevant(item, c.metadata["source"], c.text) for c in result.chunks]
            row.update(
                precision=sum(hits) / len(hits) if hits else 0.0,
                recall=sum(hits) / total,
                reciprocal_rank=next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0),
                hit=float(any(hits)),
            )
        rows.append(row)

    answerable = [row for row in rows if row["answerable"]]

    def mean(key: str) -> float:
        return sum(row[key] for row in answerable) / max(1, len(answerable))

    summary = {
        "questions": len(answerable),
        "hit_rate": mean("hit"),
        "precision_at_k": mean("precision"),
        "recall_at_k": mean("recall"),
        "mrr": mean("reciprocal_rank"),
    }
    return summary, rows


# ------------------------------------------------------------------- answers


def _includes(answer: str, requirement: str | list[str]) -> bool:
    options = [requirement] if isinstance(requirement, str) else requirement
    return any(normalise(option) in answer for option in options)


def score_answer(item: dict, result: dict) -> dict:
    answer = normalise(result["answer"])
    cited = {source["document"] for source in result["sources"]}
    score = {"id": item["id"], "type": item["type"], "grounded": result["grounded"]}
    if not is_answerable(item):
        score["abstained"] = not result["grounded"]
        score["passed"] = score["abstained"]
        score["hallucinated"] = result["grounded"]
        return score

    required = item["must_include"]
    present = [_includes(answer, requirement) for requirement in required]
    expected = set(expected_sources(item))
    unsupported = unsupported_figures(result["answer"], result["context"] + [item["question"]])
    score.update(
        abstained=not result["grounded"],
        completeness=sum(present) / len(required),
        correct=result["grounded"] and all(present),
        citation_correct=expected <= cited,
        citation_precision=len(cited & expected) / len(cited) if cited else 0.0,
        hallucinated=result["grounded"] and bool(unsupported),
    )
    score["passed"] = score["correct"] and score["citation_correct"]
    return score


def _cache_key(item: dict, settings: Settings, store: VectorStore) -> str:
    material = json.dumps(
        [
            item["question"],
            item.get("previous"),
            settings.llm_model,
            SYSTEM_PROMPT,
            store.read_manifest(),
            settings.top_k,
            settings.search_mode,
            settings.min_similarity,
            settings.use_category_filter,
            settings.split_questions,
        ],
        sort_keys=True,
    )
    return hashlib.sha256(material.encode()).hexdigest()


def generate_answers(
    pipeline: RagPipeline,
    store: VectorStore,
    settings: Settings,
    questions: list[dict],
    delay: float,
) -> dict[str, dict]:
    CACHE.parent.mkdir(exist_ok=True)
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    results: dict[str, dict] = {}
    for number, item in enumerate(questions, start=1):
        key = _cache_key(item, settings, store)
        if key not in cache:
            conversation = f"eval-{item['id']}-{key[:8]}"
            pipeline.memory.reset(conversation)
            for attempt in range(3):
                try:
                    if item.get("previous"):
                        pipeline.ask(item["previous"], conversation)
                        time.sleep(delay)
                    reply = pipeline.ask(item["question"], conversation)
                    break
                except LLMError as error:
                    if attempt == 2:
                        raise SystemExit(
                            f"Stopped at {item['id']}: {error.message}\n"
                            "Finished answers are cached; run again to resume."
                        )
                    time.sleep(30)
            cache[key] = {
                "answer": reply.answer,
                "grounded": reply.grounded,
                "standalone_question": reply.standalone_question,
                "sources": [asdict(source) for source in reply.sources],
                "context": [c.text for c in reply.retrieval.chunks] if reply.retrieval else [],
            }
            CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False))
            print(f"  [{number}/{len(questions)}] {item['id']}")
            time.sleep(delay)
        results[item["id"]] = cache[key]
    return results


def summarise_answers(scores: list[dict]) -> dict:
    answerable = [s for s in scores if "correct" in s]
    unanswerable = [s for s in scores if "correct" not in s]

    def rate(rows: list[dict], key: str) -> float:
        return sum(float(row[key]) for row in rows) / max(1, len(rows))

    return {
        "questions": len(scores),
        "answer_correctness": rate(answerable, "correct"),
        "completeness": rate(answerable, "completeness"),
        "citation_accuracy": rate(answerable, "citation_correct"),
        "citation_precision": rate(answerable, "citation_precision"),
        "false_abstention_rate": rate(answerable, "abstained"),
        "unanswerable_abstained": rate(unanswerable, "abstained"),
        "hallucination_rate": rate(scores, "hallucinated"),
        "passed": sum(s["passed"] for s in scores),
    }


# ------------------------------------------------------------------- reports


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def write_report(settings: Settings, retrieval: tuple, answers: tuple | None) -> None:
    summary, rows = retrieval
    lines = [
        "# Evaluation results",
        "",
        f"Run on {date.today().isoformat()}. Embedding model `{settings.embedding_model}`, "
        f"chunks {settings.chunk_size}/{settings.chunk_overlap}, top-k {settings.top_k}, "
        f"{settings.search_mode} search, similarity threshold {settings.min_similarity}.",
        "",
        "## Retrieval",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Answerable questions | {summary['questions']} |",
        f"| Hit rate@{settings.top_k} | {_percent(summary['hit_rate'])} |",
        f"| Precision@{settings.top_k} | {_percent(summary['precision_at_k'])} |",
        f"| Recall@{settings.top_k} | {_percent(summary['recall_at_k'])} |",
        f"| Mean reciprocal rank | {summary['mrr']:.3f} |",
    ]
    if answers:
        answer_summary, scores, results, questions = answers
        by_id = {item["id"]: item for item in questions}
        lines += [
            "",
            "## Answers",
            "",
            f"Model `{settings.llm_model}`.",
            "",
            "| Metric | Result |",
            "|---|---|",
            f"| Questions | {answer_summary['questions']} |",
            f"| Passed | {answer_summary['passed']} |",
        ]
        for key in (
            "answer_correctness",
            "completeness",
            "citation_accuracy",
            "citation_precision",
            "false_abstention_rate",
            "unanswerable_abstained",
            "hallucination_rate",
        ):
            lines.append(f"| {key.replace('_', ' ').capitalize()} | {_percent(answer_summary[key])} |")
        lines += ["", "## Answers for manual review", ""]
        for score in scores:
            item, result = by_id[score["id"]], results[score["id"]]
            lines += [
                f"### {item['id']}: {'pass' if score['passed'] else 'fail'}",
                "",
                f"**Question:** {item['question']}"
                + (f" (follow-up to: {item['previous']})" if item.get("previous") else ""),
                "",
                f"**Expected:** {item['expected_answer']}",
                "",
                f"**Actual:** {result['answer']}",
                "",
                "**Cited:** "
                + (", ".join(f"{s['document']} p{s['page']}" for s in result["sources"]) or "none"),
                "",
            ]
    (HERE / "results.md").write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------- comparison


def _variants(base: Settings) -> list[tuple[str, Settings]]:
    size, overlap = base.chunk_size, base.chunk_overlap
    return [
        (f"Current settings ({size}/{overlap}, k={base.top_k}, {base.search_mode})", base),
        ("Chunk size 500", replace(base, chunk_size=500)),
        ("Chunk size 1000", replace(base, chunk_size=1000)),
        ("Overlap 0", replace(base, chunk_overlap=0)),
        ("Overlap 150", replace(base, chunk_overlap=150)),
        ("Top-k 3", replace(base, top_k=3)),
        ("Top-k 4", replace(base, top_k=4)),
        ("Vector search only", replace(base, search_mode="vector")),
        ("With category filter", replace(base, use_category_filter=True)),
        ("Without two-part search", replace(base, split_questions=False)),
        # This model's similarity scores are on a different scale, so no threshold.
        (
            "Embeddings: bge-small-en-v1.5 (no threshold)",
            replace(base, embedding_model="BAAI/bge-small-en-v1.5", min_similarity=-1.0),
        ),
    ]


def compare(base: Settings, questions: list[dict]) -> None:
    embedders: dict[str, Embedder] = {}
    lines = [
        "# Configuration comparison",
        "",
        f"Run on {date.today().isoformat()}, retrieval only. One setting changes per row; "
        f"the similarity threshold is {base.min_similarity} unless the row says otherwise.",
        "",
        "| Configuration | Chunks | Hit rate | Precision@K | Recall@K | MRR |",
        "|---|---|---|---|---|---|",
    ]
    with tempfile.TemporaryDirectory() as workdir:
        for number, (name, settings) in enumerate(_variants(base)):
            try:
                if settings.embedding_model not in embedders:
                    embedders[settings.embedding_model] = create_embedder(settings)
                embedder = embedders[settings.embedding_model]
                store = VectorStore(Path(workdir) / str(number))
                sync_index(settings, store, embedder)
                summary, _ = evaluate_retrieval(
                    Retriever(store, embedder, settings), store, questions
                )
            except OSError as error:  # a model that cannot be downloaded
                print(f"Skipped {name}: {error}")
                continue
            row = (
                f"| {name} | {store.count()} | {_percent(summary['hit_rate'])} | "
                f"{_percent(summary['precision_at_k'])} | {_percent(summary['recall_at_k'])} | "
                f"{summary['mrr']:.3f} |"
            )
            lines.append(row)
            print(row)
    (HERE / "comparison.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--answers", action="store_true", help="generate and score answers")
    parser.add_argument("--compare", action="store_true", help="compare configurations")
    parser.add_argument("--delay", type=float, default=5.0, help="seconds between LLM calls")
    args = parser.parse_args()

    settings = get_settings()
    questions = load_questions()
    if args.compare:
        compare(settings, questions)
        return

    embedder = create_embedder(settings)
    store = VectorStore(settings.vector_db_path)
    sync_index(settings, store, embedder)
    retriever = Retriever(store, embedder, settings)

    retrieval = evaluate_retrieval(retriever, store, questions)
    summary, rows = retrieval
    print("Retrieval:", {k: round(v, 3) for k, v in summary.items()})
    for row in rows:
        if row["answerable"] and not row["hit"]:
            print(f"  missed: {row['id']} (best similarity {row['best_similarity']})")
    answerable = [r["best_similarity"] for r in rows if r["answerable"]]
    unanswerable = [r["best_similarity"] for r in rows if not r["answerable"]]
    if answerable and unanswerable:
        print(
            f"Best similarity: answerable min {min(answerable)}, "
            f"unanswerable max {max(unanswerable)}"
        )

    answers = None
    if args.answers:
        llm = GeminiClient(settings.llm_api_key, settings.llm_model, settings.llm_timeout_seconds)
        if not llm.configured:
            raise SystemExit("Set LLM_API_KEY in backend/.env first.")
        pipeline = RagPipeline(retriever, llm, ConversationMemory())
        results = generate_answers(pipeline, store, settings, questions, args.delay)
        scores = [score_answer(item, results[item["id"]]) for item in questions]
        answer_summary = summarise_answers(scores)
        print("Answers:", {k: round(v, 3) for k, v in answer_summary.items()})
        for score in scores:
            if not score["passed"]:
                print(f"  failed: {score['id']}")
        answers = (answer_summary, scores, results, questions)

    write_report(settings, retrieval, answers)
    print(f"Report written to {HERE / 'results.md'}")


if __name__ == "__main__":
    main()
