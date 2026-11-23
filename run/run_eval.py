from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from src.core.config import load_system_config


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_K = load_system_config().retrieval.top_k


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class BenchmarkSample:
    id: str
    query: str
    t_event: str
    difficulty: str
    category: str
    gold_doc_ids: List[str] = field(default_factory=list)
    gold_provisions: List[Dict[str, Any]] = field(default_factory=list)
    gold_chunk_ids: List[str] = field(default_factory=list)
    gold_answer: str = ""
    gold_citation_doc_ids: List[str] = field(default_factory=list)
    # Accepted only for older benchmark files.
    gold_article_ids: List[str] = field(default_factory=list)
    # ``issued`` retrieves text already promulgated by t_event; ``effective``
    # retrieves provisions legally in force at t_event.
    date_basis: Optional[str] = None
    # Independently adjudicated status at t_event. Each entry identifies a
    # provision and carries its own legal source citation.
    temporal_labels: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class RetrievedChunk:
    chunk_id: str
    article_id: str
    logical_doc_id: str
    text: str
    global_page: int
    score: float
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    provision_id: Optional[str] = None
    provision_path: Optional[str] = None
    effectivity_mode: Optional[str] = None
    trigger_reference: Optional[str] = None
    issued_date: Optional[str] = None
    date_basis: Optional[str] = None
    is_in_force_at_event: Optional[bool] = None


@dataclass
class SystemOutput:
    question: str
    answer: str
    retrieved_chunks: List[RetrievedChunk]
    latency_ms: float


@dataclass
class EvaluationResult:
    sample_id: str
    model_name: str
    recall_at_k: float
    temporal_validity_precision: Optional[float]
    temporal_labeled_provisions: int
    temporal_retrieved_provisions: int
    invalid_citation_rate: float
    invalid_citation_count: int
    citation_opportunities: int
    faithfulness: float
    latency_ms: float
    faithfulness_claims: List[Dict[str, Any]] = field(default_factory=list)
    faithfulness_judge_model: Optional[str] = None


# ---------------------------------------------------------------------------
# Dataset loading
# ---------------------------------------------------------------------------

def load_dataset(path: str | Path) -> List[BenchmarkSample]:
    path = Path(path)

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    temporal_truth_by_date = data.get("temporal_truth_by_date")
    if temporal_truth_by_date is not None and not isinstance(temporal_truth_by_date, dict):
        raise ValueError("temporal_truth_by_date must be an object keyed by YYYY-MM-DD.")

    samples = []
    for raw_sample in data["samples"]:
        sample = dict(raw_sample)
        if sample.get("date_basis") is None:
            # Missing applicability is treated conservatively: assess as an
            # effective-date question so missing temporal labels cannot vanish.
            sample["date_basis"] = "effective"
        if sample["date_basis"] not in {"issued", "effective", "status"}:
            raise ValueError(
                f"Benchmark sample {sample.get('id')} has invalid date_basis "
                f"{sample['date_basis']!r}; expected 'issued', 'effective', or 'status'."
            )
        labels = sample.get("temporal_labels", [])
        if sample["date_basis"] == "effective" and temporal_truth_by_date is not None:
            # The exhaustive date-keyed table is the temporal gold source for
            # top-K evaluation. A missing date maps to no labels and therefore
            # scores retrieved provisions as not in force under the benchmark rule.
            labels = temporal_truth_by_date.get(str(sample.get("t_event")), [])
            sample["temporal_labels"] = labels
        if labels is None:
            labels = []
            sample["temporal_labels"] = labels
        if not isinstance(labels, list):
            raise ValueError(
                f"Benchmark sample {sample.get('id')} temporal_labels must be a list."
            )
        seen_labels = set()
        for label in labels:
            if not isinstance(label, dict):
                raise ValueError("Each temporal_labels entry must be an object.")
            doc_id = label.get("logical_doc_id")
            provision_id = label.get("provision_id")
            provision_path = label.get("provision_path")
            if not doc_id or not (provision_id or provision_path):
                raise ValueError(
                    f"Benchmark sample {sample.get('id')} has a temporal label "
                    "without logical_doc_id and provision_id/provision_path."
                )
            if not isinstance(label.get("is_in_force"), bool):
                raise ValueError("Temporal label is_in_force must be a boolean.")
            if not label.get("source_reference"):
                raise ValueError("Temporal labels require source_reference.")
            identity = (doc_id, provision_id or "", provision_path or "")
            if identity in seen_labels:
                raise ValueError(f"Duplicate temporal label identity: {identity}")
            seen_labels.add(identity)
        samples.append(BenchmarkSample(**sample))

    validate_benchmark_dataset(samples)
    return samples


def validate_benchmark_dataset(samples: List[BenchmarkSample]) -> None:
    """Retain all samples; missing annotations receive conservative zero scores."""
    if not samples:
        raise ValueError("Benchmark dataset contains no samples.")
    for sample in samples:
        if sample.date_basis not in {"issued", "effective", "status"}:
            raise ValueError(
                f"Benchmark sample {sample.id} has invalid date_basis "
                f"{sample.date_basis!r}."
            )


# ---------------------------------------------------------------------------
# Recall@K
# ---------------------------------------------------------------------------

def retrieval_recall_at_k(
    sample: BenchmarkSample,
    output: SystemOutput,
    k: int = DEFAULT_K,
) -> float:
    """
    Retrieval Recall@K at provision level for the hierarchical benchmark.
    Only the first K retrieved chunks are evaluated.
    Gold/retrieved provisions match when either their provision IDs or their
    document-scoped provision paths match. When both are present, they are
    treated as aliases for one provision.

    Formula:
        |gold provisions ∩ retrieved top-K provisions| / |gold provisions|

    """
    if k <= 0:
        raise ValueError("k must be > 0")

    gold_provision_aliases: List[Set[Tuple[str, str, str]]] = []
    missing_gold_count = 0
    for reference in sample.gold_provisions or []:
        if not isinstance(reference, dict):
            missing_gold_count += 1
            continue
        logical_doc_id = reference.get("logical_doc_id")
        if not logical_doc_id:
            missing_gold_count += 1
            continue
        aliases = _provision_aliases(
            logical_doc_id,
            reference.get("provision_id"),
            reference.get("provision_path"),
        )
        if aliases:
            gold_provision_aliases.append(aliases)
        else:
            missing_gold_count += 1

    if gold_provision_aliases:
        # ID and path identify the same gold provision when both are present.
        unique_gold: List[Set[Tuple[str, str, str]]] = []
        for aliases in gold_provision_aliases:
            overlaps = [group for group in unique_gold if group & aliases]
            if not overlaps:
                unique_gold.append(set(aliases))
                continue
            merged = set(aliases)
            for group in overlaps:
                merged.update(group)
                unique_gold.remove(group)
            unique_gold.append(merged)

        retrieved_aliases: Set[Tuple[str, str, str]] = set()
        for chunk in output.retrieved_chunks[:k]:
            retrieved_aliases.update(_provision_aliases(
                chunk.logical_doc_id, chunk.provision_id, chunk.provision_path
            ))
        hits = sum(bool(group & retrieved_aliases) for group in unique_gold)
        return hits / (len(unique_gold) + missing_gold_count)

    return 0.0


# ---------------------------------------------------------------------------
# Date / temporal validity
# ---------------------------------------------------------------------------

def temporal_validity_precision(
    sample: BenchmarkSample,
    output: SystemOutput,
    k: int = DEFAULT_K,
) -> Tuple[Optional[float], int, int]:
    """In-force rate among retrieved provisions with independent labels.

    Retrieved provisions without labels count as not in force. Retriever date
    metadata is not used as a substitute.
    """
    if k <= 0:
        raise ValueError("k must be > 0")

    if sample.date_basis != "effective":
        return None, 0, 0
    labels = _temporal_label_map(sample)
    top_k_chunks = output.retrieved_chunks[:k]
    provision_groups = _unique_provision_alias_groups(top_k_chunks)
    unidentified_chunks = sum(
        not _provision_aliases(chunk.logical_doc_id, chunk.provision_id, chunk.provision_path)
        for chunk in top_k_chunks
    )
    valid_count = 0
    labeled_count = 0
    for aliases in provision_groups:
        matching_labels = {labels[key] for key in aliases if key in labels}
        if len(matching_labels) > 1:
            raise ValueError(f"Conflicting temporal labels for provision aliases: {aliases}")
        if matching_labels:
            labeled_count += 1
            valid_count += int(matching_labels.pop())
        # A missing temporal label is counted as not in force (false).
    retrieved_count = len(provision_groups) + unidentified_chunks
    # No retrieved evidence, or no labeled in-force evidence, scores zero.
    precision = valid_count / retrieved_count if retrieved_count else 0.0
    return precision, labeled_count, retrieved_count


def _provision_aliases(
    logical_doc_id: str,
    provision_id: Optional[str],
    provision_path: Optional[str],
) -> Set[Tuple[str, str, str]]:
    aliases: Set[Tuple[str, str, str]] = set()
    if provision_id:
        aliases.add((str(logical_doc_id), "id", str(provision_id)))
    if provision_path:
        aliases.add((str(logical_doc_id), "path", str(provision_path)))
    return aliases


def _unique_provision_alias_groups(
    chunks: List[RetrievedChunk],
) -> List[Set[Tuple[str, str, str]]]:
    groups: List[Set[Tuple[str, str, str]]] = []
    for chunk in chunks:
        aliases = _provision_aliases(
            chunk.logical_doc_id, chunk.provision_id, chunk.provision_path
        )
        if not aliases:
            continue
        overlaps = [group for group in groups if group & aliases]
        if not overlaps:
            groups.append(aliases)
            continue
        merged = set(aliases)
        for group in overlaps:
            merged.update(group)
            groups.remove(group)
        groups.append(merged)
    return groups


def _temporal_label_map(sample: BenchmarkSample) -> Dict[Tuple[str, str, str], bool]:
    result = {}
    for label in sample.temporal_labels:
        doc_id = str(label["logical_doc_id"])
        if label.get("provision_id"):
            result[(doc_id, "id", str(label["provision_id"]))] = label["is_in_force"]
        if label.get("provision_path"):
            result[(doc_id, "path", str(label["provision_path"]))] = label["is_in_force"]
    return result


# ---------------------------------------------------------------------------
# Citation extraction
# ---------------------------------------------------------------------------

# Match Vietnamese legal-document identifier structure across document types.
DOC_PATTERN = re.compile(
    r"\b\d+/\d{4}/[A-ZĐ0-9]+(?:-[A-ZĐ0-9]+)*\b",
    flags=re.IGNORECASE,
)


def _normalize_unicode(text: str) -> str:
    """Normalize Vietnamese text to NFC."""
    return unicodedata.normalize("NFC", text or "")


def extract_cited_documents(text: str) -> Set[str]:
    """
    Extract document IDs from explicit source-citation lines only.

    Matching is case-insensitive; extracted IDs are normalized to uppercase
    so comparison with gold annotations is stable.
    """
    text = _normalize_unicode(text)
    citation_blocks = re.findall(
        r"(?i)(?:nguồn|nguon|source|sources|citation)\s*:\s*([^\r\n]+)",
        text,
    )
    matches = [
        document_id
        for block in citation_blocks
        for document_id in DOC_PATTERN.findall(block)
    ]

    return {match.upper() for match in matches}


# ---------------------------------------------------------------------------
# Invalid citation rate
# ---------------------------------------------------------------------------

def invalid_citation_rate(
    sample: BenchmarkSample,
    output: SystemOutput,
    k: int = DEFAULT_K,
) -> Tuple[float, int, int]:
    """
    Cited IDs outside either the gold set or retrieved top-K are invalid.
    """
    if k <= 0:
        raise ValueError("k must be > 0")
    citation_doc_ids = sample.gold_citation_doc_ids or []
    predicted = extract_cited_documents(output.answer)
    if not predicted:
        # Citation is required for each answer in this legal benchmark.
        return 1.0, 1, 1

    gold = {
        _normalize_unicode(doc_id).upper()
        for doc_id in citation_doc_ids
    }
    retrieved = {
        _normalize_unicode(chunk.logical_doc_id).upper()
        for chunk in output.retrieved_chunks[:k]
        if chunk.logical_doc_id
    }

    invalid_count = len(predicted - (gold & retrieved))
    citation_count = len(predicted)
    return invalid_count / citation_count, invalid_count, citation_count


FAITHFULNESS_PROMPT_VERSION = "claim-judge-v3"


def judge_faithfulness(question, output, client, judge_model, temperature=0.0, k=DEFAULT_K):
    if k <= 0:
        raise ValueError("k must be > 0")
    if not output.answer.strip():
        return 0.0, []
    passages = [{"chunk_id": c.chunk_id, "text": c.text} for c in output.retrieved_chunks[:k]]
    valid_chunk_ids = {passage["chunk_id"] for passage in passages}
    schema = {"type":"object","properties":{"claims":{"type":"array","items":{"type":"object","properties":{"claim":{"type":"string"},"verdict":{"type":"string","enum":["supported","contradicted","insufficient"]},"evidence_chunk_ids":{"type":"array","items":{"type":"string"}},"rationale":{"type":"string"}},"required":["claim","verdict","evidence_chunk_ids","rationale"],"additionalProperties":False}}},"required":["claims"],"additionalProperties":False}
    payload = {"question": question, "answer": output.answer, "retrieved_passages": passages}
    system_prompt = (
        "Extract every distinct factual or legal claim from the answer. Judge each "
        "against retrieved passage text only as supported, contradicted, or "
        "insufficient. For each supported claim, provide at least one exact "
        "chunk_id from the supplied passages that supports it. Use only chunk IDs "
        "listed in those passages; never invent IDs. For contradicted or "
        "insufficient claims, provide relevant passage IDs if any, otherwise []. "
        "Return JSON matching the schema."
    )
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "faithfulness_judgment", "strict": True, "schema": schema},
    }

    def request_judgment(messages):
        response = client.chat.completions.create(
            model=judge_model,
            temperature=temperature,
            response_format=response_format,
            messages=messages,
        )
        return response.choices[0].message.content

    def parse_claims(raw_response):
        try:
            parsed_claims = json.loads(raw_response)["claims"]
            if not isinstance(parsed_claims, list):
                raise ValueError("claims must be a list")
            for claim in parsed_claims:
                if not isinstance(claim["claim"], str) or not claim["claim"].strip():
                    raise ValueError("claim text must be non-empty")
                if not isinstance(claim["rationale"], str):
                    raise ValueError("claim rationale must be a string")
                if claim["verdict"] not in {"supported", "contradicted", "insufficient"}:
                    raise ValueError("invalid verdict")
                evidence_ids = claim["evidence_chunk_ids"]
                if not isinstance(evidence_ids, list) or any(not isinstance(cid, str) for cid in evidence_ids):
                    raise ValueError("evidence_chunk_ids must be a list of strings")
                if len(evidence_ids) != len(set(evidence_ids)):
                    raise ValueError("evidence_chunk_ids must not contain duplicates")
                claim["_unknown_evidence_chunk_ids"] = sorted(set(evidence_ids) - valid_chunk_ids)
                claim["evidence_chunk_ids"] = [cid for cid in evidence_ids if cid in valid_chunk_ids]
            return parsed_claims
        except (TypeError, KeyError, json.JSONDecodeError, ValueError) as exc:
            raise ValueError(
                f"Faithfulness judge returned invalid JSON/schema: {raw_response!r}"
            ) from exc

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    raw = request_judgment(messages)
    claims = parse_claims(raw)
    invalid_claims = [
        claim for claim in claims
        if claim["_unknown_evidence_chunk_ids"]
        or (claim["verdict"] == "supported" and not claim["evidence_chunk_ids"])
    ]
    if invalid_claims:
        bad_ids = sorted({
            chunk_id
            for claim in invalid_claims
            for chunk_id in claim["_unknown_evidence_chunk_ids"]
        })
        missing_support = sum(
            claim["verdict"] == "supported" and not claim["evidence_chunk_ids"]
            for claim in invalid_claims
        )
        correction = (
            "Re-evaluate the claims and return the complete corrected JSON. "
            f"The only allowed chunk IDs are {sorted(valid_chunk_ids)}. "
            f"Your response used unknown IDs {bad_ids} and had {missing_support} "
            "claim(s) marked supported without a valid evidence chunk ID. "
            "Every supported claim must cite at least one supplied chunk that "
            "directly supports it. If no supplied passage supports a claim, "
            "mark it insufficient and use an empty evidence_chunk_ids list."
        )
        retry_messages = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": correction},
        ]
        raw = request_judgment(retry_messages)
        claims = parse_claims(raw)

    for claim in claims:
        unknown_ids = claim.pop("_unknown_evidence_chunk_ids")
        if unknown_ids:
            claim["invalid_evidence_chunk_ids"] = unknown_ids
            if claim["verdict"] == "supported" and not claim["evidence_chunk_ids"]:
                claim["verdict"] = "insufficient"
            claim["rationale"] += (
                " Invalid evidence IDs were excluded because they were not in the "
                "retrieved top-K passages."
            )
        if claim["verdict"] == "supported" and not claim["evidence_chunk_ids"]:
            claim["verdict"] = "insufficient"
            claim["rationale"] += (
                " Reclassified as insufficient because no valid retrieved chunk "
                "was cited as evidence."
            )
    if not claims:
        return 0.0, []
    return sum(c["verdict"] == "supported" for c in claims) / len(claims), claims


# ---------------------------------------------------------------------------
# System evaluation
# ---------------------------------------------------------------------------

def evaluate_system(
    sample: BenchmarkSample,
    output: SystemOutput,
    model_name: str,
    k: int = DEFAULT_K,
    judge_client: Any = None,
    judge_model: Optional[str] = None,
    judge_temperature: float = 0.0,
    cached_judgment: Optional[Dict[str, Any]] = None,
) -> EvaluationResult:
    if not judge_client or not judge_model:
        raise ValueError("A Faithfulness Judge client and model are required.")
    if cached_judgment is not None and cached_judgment.get("faithfulness") is not None:
        claims = cached_judgment.get("claims", [])
        faithfulness = (
            sum(claim.get("verdict") == "supported" for claim in claims) / len(claims)
            if claims else float(cached_judgment["faithfulness"])
        )
    else:
        faithfulness, claims = judge_faithfulness(
            sample.query, output, judge_client, judge_model, judge_temperature, k
        )
    temporal_precision, temporal_labeled, temporal_retrieved = (
        temporal_validity_precision(sample, output, k=k)
    )
    citation_rate, invalid_ids, citation_ids = invalid_citation_rate(sample, output, k=k)
    return EvaluationResult(
        sample_id=sample.id,
        model_name=model_name,
        recall_at_k=retrieval_recall_at_k(sample, output, k=k),
        temporal_validity_precision=temporal_precision,
        temporal_labeled_provisions=temporal_labeled,
        temporal_retrieved_provisions=temporal_retrieved,
        invalid_citation_rate=citation_rate,
        invalid_citation_count=invalid_ids,
        citation_opportunities=citation_ids,
        faithfulness=faithfulness,
        faithfulness_claims=claims,
        faithfulness_judge_model=judge_model,
        latency_ms=output.latency_ms,
    )


# ---------------------------------------------------------------------------
# JSON output
# ---------------------------------------------------------------------------

def save_json(
    results: List[EvaluationResult],
    path: str | Path,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        json.dump(
            [asdict(result) for result in results],
            f,
            ensure_ascii=False,
            indent=2,
        )
