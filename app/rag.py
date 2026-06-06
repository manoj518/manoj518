from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DocumentChunk:
    id: str
    source: str
    heading: str
    text: str


@dataclass(frozen=True)
class SearchResult:
    chunk: DocumentChunk
    score: float


class NetAppRAG:
    def __init__(self, data_dir: Path | str = "data") -> None:
        self.data_dir = Path(data_dir)
        self.chunks = self._load_chunks()
        if not self.chunks:
            raise ValueError(f"No Markdown knowledge files found in {self.data_dir}")
        self._chunk_term_counts = [Counter(self._tokenize(chunk.text)) for chunk in self.chunks]
        self._idf = self._build_idf()
        self._chunk_vectors = [self._tfidf_vector(counts) for counts in self._chunk_term_counts]
        self._chunk_norms = [self._norm(vector) for vector in self._chunk_vectors]

    def search(self, query: str, top_k: int = 5) -> list[SearchResult]:
        clean_query = query.strip()
        if not clean_query:
            return []
        query_vector = self._tfidf_vector(Counter(self._tokenize(clean_query)))
        query_norm = self._norm(query_vector)
        if query_norm == 0:
            return []

        scored: list[SearchResult] = []
        for index, chunk_vector in enumerate(self._chunk_vectors):
            chunk_norm = self._chunk_norms[index]
            if chunk_norm == 0:
                continue
            score = self._cosine(query_vector, query_norm, chunk_vector, chunk_norm)
            if score > 0:
                scored.append(SearchResult(chunk=self.chunks[index], score=score))
        scored.sort(key=lambda result: result.score, reverse=True)
        return scored[:top_k]

    def answer(self, query: str, top_k: int = 5) -> dict[str, object]:
        results = self.search(query, top_k=top_k)
        if not results:
            return {
                "answer": "I could not find a matching NetApp troubleshooting runbook entry. Rephrase the question with the protocol, SVM, volume, host, or error text.",
                "sources": [],
                "mode": "no_match",
            }

        return {
            "answer": self._generate_extractive_answer(results),
            "sources": [self.source_payload(result) for result in results],
            "mode": "extractive",
        }

    def source_payload(self, result: SearchResult) -> dict[str, object]:
        return {
            "id": result.chunk.id,
            "source": result.chunk.source,
            "heading": result.chunk.heading,
            "score": round(result.score, 4),
            "preview": self._trim(result.chunk.text, 240),
        }

    def _load_chunks(self) -> list[DocumentChunk]:
        chunks: list[DocumentChunk] = []
        for file_path in sorted(self.data_dir.glob("*.md")):
            chunks.extend(self._chunk_markdown(file_path))
        return chunks

    def _chunk_markdown(self, file_path: Path) -> list[DocumentChunk]:
        text = file_path.read_text(encoding="utf-8")
        sections = re.split(r"(?m)^##\s+", text)
        chunks: list[DocumentChunk] = []

        intro = sections[0].strip()
        if intro:
            chunks.append(
                DocumentChunk(
                    id=f"{file_path.stem}:intro",
                    source=str(file_path),
                    heading="Overview",
                    text=self._normalize(intro),
                )
            )

        for index, section in enumerate(sections[1:], start=1):
            lines = section.strip().splitlines()
            if not lines:
                continue
            heading = lines[0].strip()
            body = "\n".join(lines[1:]).strip()
            paragraphs = self._split_long_section(body)
            for paragraph_index, paragraph in enumerate(paragraphs, start=1):
                chunks.append(
                    DocumentChunk(
                        id=f"{file_path.stem}:{index}:{paragraph_index}",
                        source=str(file_path),
                        heading=heading,
                        text=self._normalize(f"{heading}\n{paragraph}"),
                    )
                )
        return chunks

    def _split_long_section(self, section: str, max_chars: int = 1400) -> list[str]:
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", section) if part.strip()]
        chunks: list[str] = []
        current = ""
        for paragraph in paragraphs:
            candidate = f"{current}\n\n{paragraph}".strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = paragraph
        if current:
            chunks.append(current)
        return chunks

    def _build_idf(self) -> dict[str, float]:
        document_frequency: defaultdict[str, int] = defaultdict(int)
        for counts in self._chunk_term_counts:
            for token in counts:
                document_frequency[token] += 1
        chunk_count = len(self._chunk_term_counts)
        return {
            token: math.log((1 + chunk_count) / (1 + frequency)) + 1
            for token, frequency in document_frequency.items()
        }

    def _tfidf_vector(self, counts: Counter[str]) -> dict[str, float]:
        total = sum(counts.values()) or 1
        return {
            token: (count / total) * self._idf[token]
            for token, count in counts.items()
            if token in self._idf
        }

    def _cosine(
        self,
        left: dict[str, float],
        left_norm: float,
        right: dict[str, float],
        right_norm: float,
    ) -> float:
        if len(left) > len(right):
            left, right = right, left
        dot_product = sum(value * right.get(token, 0.0) for token, value in left.items())
        return dot_product / (left_norm * right_norm)

    def _norm(self, vector: dict[str, float]) -> float:
        return math.sqrt(sum(value * value for value in vector.values()))

    def _tokenize(self, text: str) -> list[str]:
        tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_-]+", text.lower())
        return [token for token in tokens if token not in STOP_WORDS]

    def _generate_extractive_answer(self, results: list[SearchResult]) -> str:
        primary = results[0].chunk
        supporting = results[1:3]
        lines = [
            f"Based on the NetApp troubleshooting runbook, the closest match is **{primary.heading}**.",
            "",
            self._trim(primary.text),
        ]
        if supporting:
            lines.extend(["", "Related areas to verify:"])
            for result in supporting:
                lines.append(f"- {result.chunk.heading}: {self._trim(result.chunk.text, 260)}")
        lines.extend(
            [
                "",
                "Safety reminder: validate commands against your ONTAP version and obtain change approval before disruptive actions.",
            ]
        )
        return "\n".join(lines)

    def _normalize(self, text: str) -> str:
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    def _trim(self, text: str, max_chars: int = 900) -> str:
        compact = re.sub(r"\s+", " ", text).strip()
        if len(compact) <= max_chars:
            return compact
        return compact[: max_chars - 1].rstrip() + "…"


STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "before",
    "by",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "to",
    "what",
    "when",
    "with",
}
