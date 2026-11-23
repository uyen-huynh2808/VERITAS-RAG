from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from src.core.config import SystemConfig
from src.core.interfaces import BaseRetriever
from src.rag.temporal_retriever import RetrievedChunk, TemporalRetriever


class VeritasModel(BaseRetriever):
    """Seminar-stage VERITAS model: date-aware retrieval only.

    This facade keeps the benchmark-facing model entry point separate from
    the temporal retrieval implementation. HART, slice retrieval, and answer
    generation can be composed here in later project stages.
    """

    def __init__(
        self,
        config: Optional[SystemConfig] = None,
        gold_path: Optional[str | Path] = None,
        supersession_rules: Optional[
            str | Path | Iterable[Dict[str, Any]]
        ] = None,
        retriever: Optional[TemporalRetriever] = None,
    ):
        super().__init__(config=config)
        self.temporal_retriever = retriever or TemporalRetriever(
            config=self.config,
            gold_path=gold_path,
            supersession_rules=supersession_rules,
        )

    def retrieve(
        self,
        query: str,
        t_event: Optional[str] = None,
        top_k: Optional[int] = None,
        date_basis: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        keyword_query = self._build_keyword_query(query)
        resolved_basis = date_basis or self.temporal_retriever.infer_date_basis(query)
        chunks = self.temporal_retriever.retrieve(
            query=query,
            t_event=t_event,
            top_k=top_k,
            date_basis=resolved_basis,
            query_variants=[keyword_query] if keyword_query and keyword_query.casefold() != query.casefold() else None,
        )
        if resolved_basis == "issued":
            # These questions ask what had been promulgated, not what was
            # legally applicable. Hide the applicability note from the shared
            # generator while retaining the dates and effectivity fields on
            # the retrieved objects for downstream inspection.
            for chunk in chunks:
                chunk.date_basis = None
        return chunks

    @staticmethod
    def _build_keyword_query(query: str) -> str:
        """Compact the question while retaining dates, legal IDs and terms."""
        text = re.sub(r"(?i)\bchothuê\b", "cho thuê", query)
        if (
            "điều chỉnh" in text.casefold()
            and re.search(r"(?i)(?:nhóm|nội dung|vấn đề|phạm vi)", text)
        ):
            # Legal documents commonly title this concept "Phạm vi điều chỉnh"
            # even when the question asks which issues the law regulates.
            text += " phạm vi điều chỉnh"
        stopwords = {
            "các", "những", "nào", "là", "của", "theo", "trong", "về",
            "tại", "một", "hay", "nếu", "thì", "và", "với", "cho",
            "này", "đó", "như", "nên", "the", "which",
            "what", "when", "does", "do", "is", "are", "was", "were",
        }
        tokens = re.findall(
            r"\d+/\d{4}/[A-ZĐ0-9]+(?:-[A-ZĐ0-9]+)*|[\w]+",
            text,
            flags=re.IGNORECASE | re.UNICODE,
        )
        keywords = []
        seen = set()
        for token in tokens:
            normalized = token.casefold()
            if normalized in stopwords or normalized in seen:
                continue
            seen.add(normalized)
            keywords.append(token)
        return " ".join(keywords)
