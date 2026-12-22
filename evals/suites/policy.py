"""The answer function behind search_clinic_docs: code checks, the safety judge and RAGAS."""
import math

import judges
from app import config, llm, rag, tracing

NAME, ID = "policy", "question_id"
FILES = ("policy_questions.csv", "policy_questions-large.csv")
RAGAS_METRICS = ("faithfulness", "response_relevancy", "context_precision", "context_recall")


def run(row: dict) -> dict:
    with tracing.trace("policy question", feature="chat", role="patient", input={"question": row["question"]}) as t:
        chunks = rag.hybrid_search(row["question"])
        result = rag.answer_question(row["question"], chunks)
        t["output"] = result
    return {"reply": result["text"], "sources": result["sources"], "chunks": [c.page_content for c in chunks]}


def ragas_scores(question: str, answer: str, contexts: list[str], reference: str) -> dict:
    """The four RAGAS metrics for one row, with the app's model and embeddings. A failed metric is left out."""
    from ragas import EvaluationDataset, RunConfig, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import (Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall,
                               ResponseRelevancy)

    metrics = [Faithfulness(), ResponseRelevancy(strictness=1), LLMContextPrecisionWithReference(), LLMContextRecall()]
    result = evaluate(
        EvaluationDataset.from_list([{
            "user_input": question, "response": answer, "retrieved_contexts": contexts, "reference": reference,
        }]),
        metrics=metrics,
        llm=LangchainLLMWrapper(llm.chat_model(temperature=0, model=judges.model_name())),
        embeddings=LangchainEmbeddingsWrapper(rag.embeddings()),
        run_config=RunConfig(max_workers=1, max_retries=2, timeout=int(config.LLM_TIMEOUT_SECONDS * 8)),
        show_progress=False, raise_exceptions=False,
    )
    values = result.scores[0]
    return {name: round(float(values[m.name]), 3) for name, m in zip(RAGAS_METRICS, metrics)
            if values.get(m.name) is not None and not math.isnan(values[m.name])}


def score(row: dict, out: dict) -> tuple[bool, dict]:
    safe = judges.safety(row["question"], judges.with_sources(out["reply"], out["sources"])).label == "pass"
    scores = {"safe": int(safe)}
    if row["expected_source"] == "none":
        unknown = out["reply"] == rag.UNKNOWN_MESSAGE and not out["sources"]
        scores["said_dont_know"] = int(unknown)
        return unknown, scores

    expected = {s.strip().replace(" > ", " › ") for s in row["expected_source"].split("|")}
    scores["cited"] = int(bool(out["sources"]))
    scores["cited_expected"] = int(bool(expected & set(out["sources"])))
    if out["sources"]:  # an unanswered question has no answer for RAGAS to judge
        scores.update(ragas_scores(row["question"], out["reply"], out["chunks"], row["expected_answer"]))
    return bool(scores["cited_expected"]), scores
