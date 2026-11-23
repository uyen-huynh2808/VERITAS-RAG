from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd

from src.core.config import SystemConfig, load_system_config
from src.core.interfaces import BaseRetriever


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


class TemporalRetriever(BaseRetriever):
    """Retrieve legal text with baseline BM25 scoring and temporal eligibility.

    ``date_basis="issued"`` answers what text had been promulgated/issued by
    the requested date, even if it had not yet taken effect. ``date_basis=
    "effective"`` restricts candidates to provisions legally in force on that
    date. Temporal eligibility is applied before BM25 ranking. The tokenizer,
    corpus statistics, and score formula match the project's BM25 baseline.

    ``date_basis="status"`` retrieves issued text, including a law whose
    effective date is still in the future, so the model can answer whether it
    was in force at the requested date.

    ``effective_to`` is an exclusive upper bound; a null value means
    open-ended validity unless an explicit supersession rule supplies an end
    date.

    ``supersession_rules`` can be a JSON file or a list of dictionaries. Each
    rule must identify a target document and either a provision path, provision
    ID, or chunk ID, plus the date on which that target stopped applying. This
    deliberately requires an explicit scope: a later document by itself does
    not prove that every provision in an earlier document was repealed.
    """

    def __init__(
        self,
        config: Optional[SystemConfig] = None,
        gold_path: Optional[str | Path] = None,
        supersession_rules: Optional[str | Path | Iterable[Dict[str, Any]]] = None,
        effectivity_overrides: Optional[str | Path | Iterable[Dict[str, Any]]] = None,
    ):
        resolved_config = config or load_system_config()
        super().__init__(config=resolved_config)
        self.gold_path = Path(gold_path or self.config.benchmark.gold_path)
        if not self.gold_path.exists():
            raise FileNotFoundError(f"Gold chunks not found: {self.gold_path}")

        self.df = pd.read_parquet(self.gold_path).reset_index(drop=True)
        required = {
            "chunk_id", "logical_doc_id", "text_content",
            "issued_date", "effective_from",
        }
        missing = required.difference(self.df.columns)
        if missing:
            raise ValueError(
                "Gold chunks are missing required columns: "
                + ", ".join(sorted(missing))
            )
        self.df["text_content"] = self.df["text_content"].fillna("").astype(str)
        self._tokenized_documents = [
            self._tokens(text) for text in self.df["text_content"]
        ]
        self._term_frequencies = [
            Counter(tokens) for tokens in self._tokenized_documents
        ]
        self._document_frequency = Counter()
        for term_frequencies in self._term_frequencies:
            self._document_frequency.update(term_frequencies.keys())
        self._average_length = (
            sum(map(len, self._tokenized_documents))
            / max(len(self._tokenized_documents), 1)
        )
        self._corpus_size = len(self._tokenized_documents)

        if supersession_rules is None:
            configured_rules_path = self.config.retrieval.supersession_rules_path
            if configured_rules_path:
                rules_path = Path(configured_rules_path)
                if not rules_path.exists():
                    raise FileNotFoundError(
                        f"Configured supersession rules not found: {rules_path}"
                    )
                supersession_rules = rules_path
        self.supersession_rules = self._load_supersession_rules(supersession_rules)

        if effectivity_overrides is None:
            configured_overrides_path = self.config.retrieval.effectivity_overrides_path
            if configured_overrides_path:
                overrides_path = Path(configured_overrides_path)
                if not overrides_path.exists():
                    raise FileNotFoundError(
                        f"Configured effectivity overrides not found: {overrides_path}"
                    )
                effectivity_overrides = overrides_path
        self.effectivity_overrides = self._load_effectivity_overrides(
            effectivity_overrides
        )

    @staticmethod
    def _load_supersession_rules(
        rules: Optional[str | Path | Iterable[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        if rules is None:
            return []
        if isinstance(rules, (str, Path)):
            with Path(rules).open("r", encoding="utf-8") as source:
                rules = json.load(source)
        if isinstance(rules, dict):
            rules = rules.get("supersession_rules", [])
        normalized = []
        for rule in rules:
            if not isinstance(rule, dict):
                raise TypeError("Each supersession rule must be a JSON object.")
            if not rule.get("target_logical_doc_id"):
                raise ValueError("A supersession rule needs target_logical_doc_id.")
            if not any(rule.get(key) for key in (
                "target_chunk_id", "target_provision_id", "target_provision_path"
            )):
                raise ValueError(
                    "A supersession rule needs a chunk ID, provision ID, or provision path."
                )
            if not rule.get("effective_to"):
                raise ValueError("A supersession rule needs effective_to.")
            # Validate dates when rules are loaded, not during retrieval.
            date.fromisoformat(str(rule["effective_to"])[:10])
            normalized.append(rule)
        return normalized

    @staticmethod
    def _load_effectivity_overrides(
        rules: Optional[str | Path | Iterable[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """Load source-cited, provision-scoped effective_from exceptions."""
        if rules is None:
            return []
        if isinstance(rules, (str, Path)):
            with Path(rules).open("r", encoding="utf-8") as source:
                rules = json.load(source)
        if isinstance(rules, dict):
            rules = rules.get("effectivity_overrides", [])

        normalized = []
        seen_scopes = set()
        for rule in rules:
            if not isinstance(rule, dict):
                raise TypeError("Each effectivity override must be a JSON object.")
            doc_id = rule.get("logical_doc_id")
            target_path = rule.get("target_provision_path")
            effective_from = rule.get("effective_from")
            source_reference = rule.get("source_reference")
            if not doc_id or not target_path or not effective_from:
                raise ValueError(
                    "An effectivity override needs logical_doc_id, "
                    "target_provision_path, and effective_from."
                )
            if not source_reference:
                raise ValueError("Effectivity overrides require source_reference.")
            normalized_path = str(target_path).strip().strip(".")
            if not normalized_path:
                raise ValueError("Effectivity override target path cannot be empty.")
            date.fromisoformat(str(effective_from)[:10])
            scope = (str(doc_id), normalized_path)
            if scope in seen_scopes:
                raise ValueError(f"Duplicate effectivity override scope: {scope}")
            seen_scopes.add(scope)
            normalized.append({
                "logical_doc_id": str(doc_id),
                "target_provision_path": normalized_path,
                "effective_from": str(effective_from)[:10],
                "source_reference": str(source_reference),
            })
        return normalized

    @staticmethod
    def extract_event_date(query: str) -> Optional[str]:
        """Extract common ISO, day/month/year, or Vietnamese written dates."""
        patterns = (
            r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)",
            r"(?<!\d)(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?!\d)",
            r"(?i)ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})",
        )
        match = re.search(patterns[0], query)
        if match:
            return date.fromisoformat(match.group(1)).isoformat()
        for pattern in patterns[1:]:
            match = re.search(pattern, query)
            if match:
                day, month, year = (int(value) for value in match.groups())
                return date(year, month, day).isoformat()
        return None

    @staticmethod
    def infer_date_basis(query: str) -> str:
        """Prefer effectivity for application questions, issuance for text lookup."""
        normalized = query.casefold()
        status_patterns = (
            r"đã.{0,30}có hiệu lực",
            r"có hiệu lực.{0,30}(?:chưa|không)",
            r"còn hiệu lực.{0,30}(?:chưa|không)",
            r"nằm trong mốc hiệu lực",
            r"mốc hiệu lực.{0,30}(?:đến|chưa)",
            r"được coi là.{0,30}hiệu lực",
        )
        if any(re.search(pattern, normalized) for pattern in status_patterns):
            return "status"

        effective_cues = (
            "có hiệu lực", "đang có hiệu lực", "còn hiệu lực", "hết hiệu lực",
            "áp dụng", "được áp dụng", "phải áp dụng", "quy định nào có hiệu lực",
        )
        if any(cue in normalized for cue in effective_cues):
            return "effective"

        content_patterns = (
            r"điều chỉnh.{0,60}(?:gì|nhóm|vấn đề|nội dung|phạm vi)",
            r"quy định.{0,60}(?:gì|nhóm|vấn đề|nội dung|phạm vi)",
            r"phạm vi điều chỉnh", r"nội dung chính", r"nội dung của",
            r"liệt kê", r"định nghĩa",
        )
        if any(re.search(pattern, normalized) for pattern in content_patterns):
            return "issued"

        # Legal applicability is the conservative default when intent is unclear.
        return "effective"

    @staticmethod
    def _as_date(value: Any) -> Optional[date]:
        if value is None or pd.isna(value):
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return date.fromisoformat(str(value)[:10])

    @staticmethod
    def _tokens(text: str) -> List[str]:
        # Match BM25Retriever.tokenize so the temporal model shares its lexical
        # representation with the project's baseline.
        return re.sub(r"[^\w\s]", " ", str(text).lower()).split()

    @staticmethod
    def _mentions_date(text: str, event_date: date) -> bool:
        """Return whether legal text explicitly states the as-of date."""
        day, month, year = event_date.day, event_date.month, event_date.year
        date_patterns = (
            rf"(?<!\d){year}-{month:02d}-{day:02d}(?!\d)",
            rf"(?<!\d)0?{day}[/.]0?{month}[/.]{year}(?!\d)",
            rf"(?<!\d)0?{day}\s+tháng\s+0?{month}\s+năm\s+{year}(?!\d)",
        )
        return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in date_patterns)

    def _rule_end_date(self, row: pd.Series) -> Optional[date]:
        row_values = {
            "target_logical_doc_id": str(row.get("logical_doc_id", "")),
            "target_chunk_id": str(row.get("chunk_id", "")),
            "target_provision_id": str(row.get("provision_id", "")),
            "target_provision_path": str(row.get("provision_path", "")),
        }
        end_dates = []
        for rule in self.supersession_rules:
            if any(
                rule.get(key) and str(rule[key]) != row_values[key]
                for key in ("target_logical_doc_id",)
            ):
                continue
            scope_keys = (
                "target_chunk_id", "target_provision_id", "target_provision_path"
            )
            if any(
                rule.get(key) and str(rule[key]) != row_values[key]
                for key in scope_keys
            ):
                continue
            end_dates.append(date.fromisoformat(str(rule["effective_to"])[:10]))
        return min(end_dates) if end_dates else None

    def _effective_interval(self, row: pd.Series) -> tuple[Optional[date], Optional[date]]:
        """Return the resolved interval, including explicitly scoped end rules."""
        start = self._as_date(row.get("effective_from"))
        end = self._as_date(row.get("effective_to"))
        logical_doc_id = str(row.get("logical_doc_id", ""))
        raw_path = row.get("provision_path")
        if pd.notna(raw_path):
            provision_path = str(raw_path).strip().strip(".")
            matching_overrides = [
                rule for rule in self.effectivity_overrides
                if rule["logical_doc_id"] == logical_doc_id
                and (
                    provision_path == rule["target_provision_path"]
                    or provision_path.startswith(rule["target_provision_path"] + ".")
                )
            ]
            if matching_overrides:
                # A provision-specific exception takes precedence over a
                # broader article-level effective date.
                narrowest_scope = max(
                    len(rule["target_provision_path"].split("."))
                    for rule in matching_overrides
                )
                scoped_overrides = [
                    rule for rule in matching_overrides
                    if len(rule["target_provision_path"].split(".")) == narrowest_scope
                ]
                start = date.fromisoformat(scoped_overrides[-1]["effective_from"])
        inferred_end = self._rule_end_date(row)
        if inferred_end is not None and (end is None or inferred_end < end):
            end = inferred_end
        return start, end

    def _in_force_at(self, row: pd.Series, event_date: date) -> Optional[bool]:
        """Return None when metadata cannot establish a provision's effectivity."""
        mode = row.get("effectivity_mode")
        if pd.notna(mode) and mode in {"external_trigger", "unknown"}:
            return None
        start, end = self._effective_interval(row)
        if start is None:
            return None
        return start <= event_date and (end is None or event_date < end)

    def _score(self, query_tokens: List[str], doc_index: int) -> float:
        document_tokens = self._tokenized_documents[doc_index]
        if not query_tokens or not document_tokens:
            return 0.0
        term_frequency = self._term_frequencies[doc_index]
        length = len(document_tokens)
        k1 = self.config.retrieval.bm25_k1
        b = self.config.retrieval.bm25_b
        score = 0.0
        for term in query_tokens:
            frequency = term_frequency.get(term, 0)
            if not frequency:
                continue
            document_frequency = self._document_frequency.get(term, 0)
            inverse_frequency = math.log(
                1.0 + (self._corpus_size - document_frequency + 0.5)
                / (document_frequency + 0.5)
            )
            denominator = frequency + k1 * (
                1.0 - b + b * length / max(self._average_length, 1.0)
            )
            score += inverse_frequency * frequency * (k1 + 1.0) / denominator
        return score

    @staticmethod
    def _asks_for_a_list(query: str) -> bool:
        normalized = query.casefold()
        return any(cue in normalized for cue in (
            "những", "các nhóm", "nhóm nào", "liệt kê", "bao gồm",
            "yêu cầu", "nội dung", "đối tượng", "điều kiện",
        ))

    @staticmethod
    def _introduces_a_list(text: str) -> bool:
        return bool(re.search(
            r"(?i)(?:sau đây|bao gồm|gồm các|các nội dung|các trường hợp|"
            r"các yêu cầu|các đối tượng|như sau|theo thứ tự)",
            text,
        ))

    @staticmethod
    def _needs_effectivity_evidence(query: str) -> bool:
        """Detect questions that need an issued clause to explain timing/status."""
        normalized = query.casefold()
        patterns = (
            r"đã.{0,30}có hiệu lực",
            r"có hiệu lực.{0,30}(?:chưa|không)",
            r"còn hiệu lực.{0,30}(?:chưa|không)",
            r"hiệu lực.{0,40}(?:riêng|chung)",
            r"(?:riêng|chung).{0,40}hiệu lực",
            r"mốc.{0,30}(?:hiệu lực|áp dụng)",
            r"(?:chờ|đợi) đến.{0,60}(?:hiệu lực|áp dụng|\d{1,2}[/.]\d{1,2}[/.]\d{4})",
            r"bắt đầu.{0,30}hiệu lực",
            r"được kích hoạt",
            r"quy định chuyển tiếp",
            r"nguyên tắc.{0,100}(?:lựa chọn|ưu tiên|quy định áp dụng)",
            r"(?:quy định khác nhau|cơ chế ưu đãi thuận lợi hơn).{0,120}(?:áp dụng|nguyên tắc|mức nào)",
            r"điều khoản chuyển tiếp",
        )
        return any(re.search(pattern, normalized) for pattern in patterns)

    def retrieve(
        self,
        query: str,
        t_event: Optional[str] = None,
        top_k: Optional[int] = None,
        date_basis: Optional[str] = None,
        query_variants: Optional[List[str]] = None,
    ) -> List[RetrievedChunk]:
        event_date = self._as_date(t_event or self.extract_event_date(query))
        if event_date is None:
            raise ValueError(
                "An as-of date is required. Pass t_event='YYYY-MM-DD' or include "
                "a date in the query."
            )

        basis = (date_basis or self.infer_date_basis(query)).strip().lower()
        if basis not in {"issued", "effective", "status"}:
            raise ValueError("date_basis must be 'issued', 'effective', or 'status'.")

        eligible: List[int] = []
        for idx, row in self.df.iterrows():
            if basis in {"issued", "status"}:
                issued = self._as_date(row.get("issued_date"))
                if issued is not None and issued <= event_date:
                    eligible.append(idx)
                continue

            # Unknown or externally triggered effectivity must not be treated
            # as active just because a parent/document date was populated.
            if self._in_force_at(row, event_date) is not True:
                continue
            eligible.append(idx)

        if not eligible:
            return []

        # Effective-date questions sometimes ask which rule applies during a
        # transition. Keep the normal candidate set strictly in force, while
        # permitting one highly relevant issued clause as explicit status
        # evidence. The output labels it not-in-force so it cannot be mistaken
        # for currently applicable law.
        eligible_set = set(eligible)
        status_evidence_indices: List[int] = []
        if basis == "effective" and self._needs_effectivity_evidence(query):
            for idx, row in self.df.iterrows():
                if idx in eligible_set:
                    continue
                issued = self._as_date(row.get("issued_date"))
                if (
                    issued is not None
                    and issued <= event_date
                    and self._in_force_at(row, event_date) is False
                ):
                    status_evidence_indices.append(idx)
        ranking_candidates = eligible + status_evidence_indices
        status_evidence_set = set(status_evidence_indices)

        queries = [query]
        for variant in query_variants or []:
            if variant and variant.casefold() not in {q.casefold() for q in queries}:
                queries.append(variant)

        rankings = []
        lexical_scores: Dict[int, float] = {}
        mentioned_doc_ids = re.findall(
            r"(?<![\w])\d+/\d{4}/[A-ZĐ0-9]+(?:-[A-ZĐ0-9]+)*(?![\w])",
            query,
            flags=re.IGNORECASE,
        )
        amendment_cues = ("sửa", "bổ sung", "bãi bỏ", "thay thế")
        if len(mentioned_doc_ids) > 1 and any(
            cue in query.casefold() for cue in amendment_cues
        ):
            # In amendment questions, the first cited instrument is normally
            # the amending source; later IDs identify the amended instrument.
            preferred_doc_ids = {mentioned_doc_ids[0].casefold()}
        else:
            preferred_doc_ids = {doc_id.casefold() for doc_id in mentioned_doc_ids}
        mentioned_articles = set(re.findall(
            r"(?i)(?:điều|article)\s+(\d+)\b", query
        ))
        for variant in queries:
            query_tokens = self._tokens(variant)
            scored = [
                (idx, self._score(query_tokens, idx))
                for idx in ranking_candidates
            ]
            scored = [(idx, score) for idx, score in scored if score > 0]
            max_lexical_score = max(
                (score for _, score in scored), default=0.0
            )
            if max_lexical_score and (preferred_doc_ids or mentioned_articles):
                anchored = []
                for idx, score in scored:
                    row = self.df.iloc[idx]
                    doc_match = (
                        (idx in eligible_set or idx in status_evidence_set)
                        and str(row["logical_doc_id"]).casefold() in preferred_doc_ids
                    )
                    raw_path = row.get("provision_path")
                    article_match = False
                    if idx in eligible_set and mentioned_articles and pd.notna(raw_path):
                        article_match = str(raw_path).strip().split(".", 1)[0] in mentioned_articles
                    # Give explicit source/Article anchors a bounded ranking
                    # prior. They never add a temporally ineligible provision
                    # to an effective-date result set.
                    score += max_lexical_score * (
                        0.5 * int(doc_match) + 0.5 * int(article_match)
                    )
                    anchored.append((idx, score))
                scored = anchored
            # Stable descending score order matches the BM25 baseline.
            scored.sort(key=lambda item: item[1], reverse=True)
            if scored:
                rankings.append(scored)
                for idx, score in scored:
                    lexical_scores[idx] = max(score, lexical_scores.get(idx, 0.0))

        # Keep the original question dominant and use a compact BM25 query as
        # a small recall-oriented signal. Only a narrow status branch can add
        # issued, not-in-force text for explicit transition questions.
        fused_scores: Dict[int, float] = {}
        rrf_k = 60
        for query_index, ranking in enumerate(rankings):
            has_explicit_date = bool(re.search(
                r"(?<!\d)\d{1,2}[/.]\d{1,2}[/.]\d{4}(?!\d)|"
                r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)",
                query,
            ))
            primary_weight = 0.65 if has_explicit_date and len(rankings) > 1 else 0.8
            weight = (
                primary_weight
                if query_index == 0
                else (1.0 - primary_weight) / max(len(rankings) - 1, 1)
            )
            for rank, (idx, _) in enumerate(ranking, start=1):
                fused_scores[idx] = fused_scores.get(idx, 0.0) + weight / (rrf_k + rank)
        scored = [
            (idx, fused + lexical_scores[idx] * 1e-9)
            for idx, fused in fused_scores.items()
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        limit = top_k if top_k is not None else self.config.retrieval.top_k
        if limit <= 0:
            return []

        results: List[RetrievedChunk] = []
        # Article-level PDFs can contain several adjacent chunks for the same
        # provision. Reserve the top-k slots for distinct provisions first so
        # one long article does not crowd out other relevant evidence.
        selected: List[tuple[int, float]] = []
        selected_provisions = set()
        selected_indices = set()
        score_by_index = dict(scored)

        def add_candidate(idx: int, score: float) -> None:
            if idx in selected_indices or len(selected) >= limit:
                return
            row = self.df.iloc[idx]
            provision_id = row.get("provision_id")
            provision_path = row.get("provision_path")
            local_key = (
                str(provision_id)
                if pd.notna(provision_id) and provision_id
                else str(provision_path)
                if pd.notna(provision_path) and provision_path
                else str(row["chunk_id"])
            )
            provision_key = (str(row["logical_doc_id"]), local_key)
            if provision_key in selected_provisions:
                return
            selected.append((idx, score))
            selected_indices.add(idx)
            selected_provisions.add(provision_key)

        # At most one inactive status clause may enter the top-k, and only if
        # its BM25 rank and score are competitive with the active evidence.
        status_fallback = next(
            (
                idx for rank, (idx, _) in enumerate(scored, start=1)
                if idx in status_evidence_set and rank <= limit
            ),
            None,
        )
        best_active_score = max(
            (score_by_index.get(idx, 0.0) for idx in eligible),
            default=0.0,
        )
        if (
            status_fallback is not None
            and score_by_index.get(status_fallback, 0.0) >= best_active_score * 0.95
        ):
            add_candidate(status_fallback, score_by_index[status_fallback])
        else:
            status_fallback = None

        for idx, score in scored:
            if len(selected) >= limit:
                break
            if idx in status_evidence_set:
                continue
            row = self.df.iloc[idx]
            add_candidate(idx, score)

            raw_path = row.get("provision_path")
            if (
                not self._asks_for_a_list(query)
                or pd.isna(raw_path)
                or not self._introduces_a_list(str(row["text_content"]))
            ):
                continue

            parent_path = str(raw_path).strip().strip(".")
            child_indices = []
            for child_idx in eligible:
                child = self.df.iloc[child_idx]
                child_path = child.get("provision_path")
                if pd.isna(child_path) or str(child["logical_doc_id"]) != str(row["logical_doc_id"]):
                    continue
                child_path = str(child_path).strip().strip(".")
                if not child_path.startswith(parent_path + "."):
                    continue
                if "." in child_path[len(parent_path) + 1:]:
                    continue
                child_indices.append(child_idx)

            for child_idx in child_indices:
                if len(selected) >= limit:
                    break
                add_candidate(child_idx, score_by_index.get(child_idx, score * 0.99))

        for idx, score in selected:
            row = self.df.iloc[idx]
            start, end = self._effective_interval(row)
            results.append(RetrievedChunk(
                chunk_id=str(row["chunk_id"]),
                article_id=str(row.get("article_id", "")),
                logical_doc_id=str(row["logical_doc_id"]),
                text=str(row["text_content"] or ""),
                global_page=int(row.get("global_page", 0) or 0),
                score=float(score),
                effective_from=start.isoformat() if start else None,
                effective_to=end.isoformat() if end else None,
                provision_id=None if pd.isna(row.get("provision_id")) else str(row.get("provision_id")),
                provision_path=None if pd.isna(row.get("provision_path")) else str(row.get("provision_path")),
                effectivity_mode=None if pd.isna(row.get("effectivity_mode")) else str(row.get("effectivity_mode")),
                trigger_reference=None if pd.isna(row.get("trigger_reference")) else str(row.get("trigger_reference")),
                issued_date=(
                    issued.isoformat()
                    if (issued := self._as_date(row.get("issued_date")))
                    else None
                ),
                date_basis=("status" if idx in status_evidence_set else basis),
                is_in_force_at_event=self._in_force_at(row, event_date),
            ))
        return results
