from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from statistics import mean
from typing import List

from src.baselines.bm25_baseline import BM25Retriever
from src.baselines.naive_rag_baseline import NaiveDenseRetriever
from src.rag.generator_agent import GeneratorAgent
from src.rag.veritas_model import VeritasModel
from src.core.config import load_system_config

from .run_eval import (
    BenchmarkSample,
    EvaluationResult,
    FAITHFULNESS_PROMPT_VERSION,
    RetrievedChunk,
    SystemOutput,
    evaluate_system,
    load_dataset,
    validate_benchmark_dataset,
)

CACHE_VERSION = 11


def percentile(values: List[float], percentile_value: float) -> float:
    """Linearly interpolated percentile using the inclusive (p-1) convention."""
    if not values:
        raise ValueError("percentile requires at least one value")
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile_value
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


# ============================================================
# Benchmark Orchestrator
# ============================================================

class BenchmarkRunner:
    """
    End-to-end benchmark pipeline.

    Gold Chunks
         │
         ▼
    BM25 / Naive / VERITAS Retriever
         │
         ▼
    Shared Generator
         │
         ▼
    Evaluation Metrics
    """

    def __init__(
        self,
        gold_path: str,
        model_name: str,
        top_k: int | None = None,
        resume: bool = False,
        cache_dir: str | Path | None = None,
    ):
        self.config = load_system_config()
        self.model_name = model_name.lower()
        self.top_k = top_k if top_k is not None else self.config.retrieval.top_k
        self.resume = resume

        if self.model_name == "bm25":
            self.retriever = BM25Retriever(gold_path)
        elif self.model_name == "naive":
            self.retriever = NaiveDenseRetriever(gold_path)
        elif self.model_name == "veritas":
            self.retriever = VeritasModel(
                config=self.config,
                gold_path=gold_path,
            )
        else:
            raise ValueError("model_name must be 'bm25', 'naive', or 'veritas'")

        self.generator = GeneratorAgent()
        from groq import Groq
        from dotenv import load_dotenv
        import os
        load_dotenv()
        judge_key = os.getenv("GROQ_API_KEY")
        if not judge_key:
            raise ValueError("GROQ_API_KEY is required for faithfulness judging.")
        self.judge_client = Groq(api_key=judge_key)
        self.judge_model = self.config.benchmark.judge_model
        self.judge_temperature = self.config.benchmark.judge_temperature

        self.cache_dir = Path(cache_dir or self.config.benchmark.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------------
    # Cache utilities
    # --------------------------------------------------------

    def _cache_path(self, sample_id: str) -> Path:
        return self.cache_dir / f"{self.model_name}_{sample_id}.json"

    def _save_cache(
        self,
        sample_id: str,
        output: SystemOutput,
    ) -> None:

        cache = {
            "version": CACHE_VERSION,
            "question": output.question,
            "answer": output.answer,
            "latency_ms": output.latency_ms,
            "retrieved_chunks": [
                asdict(chunk)
                for chunk in output.retrieved_chunks
            ],
            "faithfulness_judgment": getattr(output, "faithfulness_judgment", None),
        }

        with open(
            self._cache_path(sample_id),
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

    def _load_cache(
        self,
        sample_id: str,
    ) -> SystemOutput | None:

        cache_file = self._cache_path(sample_id)

        if not cache_file.exists():
            return None

        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        if data.get("version") != CACHE_VERSION:
            return None

        chunks = [
            RetrievedChunk(**chunk)
            for chunk in data["retrieved_chunks"]
        ]

        output = SystemOutput(
            question=data["question"],
            answer=data["answer"],
            retrieved_chunks=chunks,
            latency_ms=data["latency_ms"],
        )
        judgment = data.get("faithfulness_judgment")
        if judgment and judgment.get("judge_model") == self.judge_model and judgment.get("prompt_version") == FAITHFULNESS_PROMPT_VERSION:
            output.faithfulness_judgment = {"faithfulness": judgment["faithfulness"], "claims": judgment["claims"]}
        return output

    # --------------------------------------------------------
    # Single benchmark sample
    # --------------------------------------------------------

    def run_sample(
        self,
        sample: BenchmarkSample,
    ) -> EvaluationResult:

        if self.resume:

            cached = self._load_cache(sample.id)

            if cached is not None:
                print(f"[CACHE] {sample.id}")
                cached_judgment = getattr(cached, "faithfulness_judgment", None)
                result = evaluate_system(
                    sample=sample,
                    output=cached,
                    model_name=self.model_name,
                    k=self.top_k,
                    judge_client=self.judge_client,
                    judge_model=self.judge_model,
                    judge_temperature=self.judge_temperature,
                    cached_judgment=cached_judgment,
                )
                if cached_judgment is None or cached_judgment.get("faithfulness") is None:
                    cached.faithfulness_judgment = {
                        "faithfulness": result.faithfulness,
                        "claims": result.faithfulness_claims,
                        "judge_model": self.judge_model,
                        "prompt_version": FAITHFULNESS_PROMPT_VERSION,
                    }
                    self._save_cache(sample.id, cached)
                return result

        retrieve_args = {
            "query": sample.query,
            "t_event": sample.t_event,
            "top_k": self.top_k,
        }
        if self.model_name == "veritas":
            retrieve_args["date_basis"] = sample.date_basis
        retrieved_chunks = self.retriever.retrieve(**retrieve_args)

        output = self.generator.generate(
            question=sample.query,
            chunks=retrieved_chunks,
        )

        result = evaluate_system(
            sample=sample,
            output=output,
            model_name=self.model_name,
            k=self.top_k,
            judge_client=self.judge_client,
            judge_model=self.judge_model,
            judge_temperature=self.judge_temperature,
        )
        output.faithfulness_judgment = {"faithfulness": result.faithfulness, "claims": result.faithfulness_claims, "judge_model": self.judge_model, "prompt_version": FAITHFULNESS_PROMPT_VERSION}
        self._save_cache(sample.id, output)
        return result

    # --------------------------------------------------------
    # Full benchmark dataset
    # --------------------------------------------------------

    def run_dataset(
        self,
        dataset: List[BenchmarkSample],
    ) -> List[EvaluationResult]:

        validate_benchmark_dataset(dataset)
        results: List[EvaluationResult] = []

        for sample in dataset:

            print(f"[{self.model_name}] {sample.id}")

            result = self.run_sample(sample)

            results.append(result)

        return results


# ============================================================
# Benchmark Summary
# ============================================================

def print_summary(results: List[EvaluationResult]):
    print("\n========== BENCHMARK SUMMARY ==========")

    recall = mean([r.recall_at_k for r in results])
    temporal_values = [r.temporal_validity_precision for r in results if r.temporal_validity_precision is not None]
    temporal_labeled = sum(r.temporal_labeled_provisions for r in results)
    temporal_retrieved = sum(r.temporal_retrieved_provisions for r in results)
    temporal_summary = (
        f"{mean(temporal_values):.3f} (n={len(temporal_values)} effective samples; "
        f"labeled {temporal_labeled}/{temporal_retrieved} retrieved provisions)"
        if temporal_values else "N/A (no effective samples)"
    )
    citation_opportunities = sum(r.citation_opportunities for r in results)
    invalid_citation_count = sum(r.invalid_citation_count for r in results)
    citation_rate = invalid_citation_count / citation_opportunities
    faithfulness = mean([r.faithfulness for r in results])
    judge_models = sorted({r.faithfulness_judge_model for r in results if r.faithfulness_judge_model})
    rows = [
        ("Samples", str(len(results))),
        ("Recall@K (provision macro)", f"{recall:.3f} (n={len(results)})"),
        ("Temporal Validity (in-force rate)", temporal_summary),
        ("Invalid Citation Rate", f"{citation_rate:.3f} ({invalid_citation_count}/{citation_opportunities} citation opportunities)"),
        ("Faithfulness Judge (claim support macro)", f"{faithfulness:.3f} (n={len(results)} answers)"),
        ("Faithfulness Judge Model", ", ".join(judge_models) if judge_models else "unknown"),
    ]
    label_width = max(len(label) for label, _ in rows)
    for label, value in rows:
        print(f"{label:<{label_width}} : {value}")


# ============================================================
# Entry Point
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Run the BM25, Naive RAG, or VERITAS benchmark."
    )

    parser.add_argument(
        "--model",
        type=str,
        required=True,
        choices=["bm25", "naive", "veritas"],
        help="Retrieval model to evaluate.",
    )

    parser.add_argument(
        "--gold",
        type=str,
        default=None,
        help="Path to Gold chunk parquet.",
    )

    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Benchmark dataset JSON.",
    )

    parser.add_argument(
        "--top_k",
        type=int,
        default=None,
        help="Number of retrieved chunks.",
    )

    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output evaluation JSON.",
    )

    parser.add_argument(
        "--resume",
        action="store_true",
        help="Reuse cached generated responses.",
    )

    args = parser.parse_args()
    config = load_system_config()

    from src.core.reproducibility import set_global_seed
    set_global_seed(config.seed)

    gold_path = args.gold or config.benchmark.gold_path
    dataset_path = args.dataset or config.benchmark.output_path

    dataset = load_dataset(dataset_path)

    runner = BenchmarkRunner(
        gold_path=gold_path,
        model_name=args.model,
        top_k=args.top_k,
        resume=args.resume,
    )

    results = runner.run_dataset(dataset)

    temporal_labeled = sum(
        result.temporal_labeled_provisions for result in results
    )
    temporal_retrieved = sum(
        result.temporal_retrieved_provisions for result in results
    )

    summary = {
        "model": args.model,
        "faithfulness_judge_model": config.benchmark.judge_model,
        "samples": len(results),
        "recall_at_k": round(mean(r.recall_at_k for r in results), 3),
        "recall_samples": len(results),
        "temporal_validity": (
            round(mean(r.temporal_validity_precision for r in results
                       if r.temporal_validity_precision is not None), 3)
            if any(r.temporal_validity_precision is not None for r in results)
            else None
        ),
        "temporal_samples": sum(r.temporal_validity_precision is not None for r in results),
        "temporal_labeled_provisions": temporal_labeled,
        "temporal_retrieved_provisions": temporal_retrieved,
        "invalid_citation_rate": round(
            sum(r.invalid_citation_count for r in results)
            / sum(r.citation_opportunities for r in results), 3
        ),
        "invalid_citation_count": sum(r.invalid_citation_count for r in results),
        "citation_opportunities": sum(r.citation_opportunities for r in results),
        "faithfulness_judge": round(mean(r.faithfulness for r in results), 3),
        "faithfulness_samples": len(results),
    }

    print_summary(results)

    if args.output is None:
        output_path = Path(config.benchmark.results_dir) / (
            f"{args.model}_benchmark.json"
        )
    else:
        output_path = Path(args.output)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "summary": summary,
                "results": [
                    {
                        key: value for key, value in asdict(result).items()
                    }
                    for result in results
                ],
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"\nSaved to: {output_path}")


if __name__ == "__main__":
    main()
