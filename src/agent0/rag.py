import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List


@dataclass(frozen=True)
class EvidenceChunk:
    source: str
    text: str
    score: int


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())
    return {w for w in words if len(w) > 2}


def _chunk_text(text: str) -> List[str]:
    # Split on blank lines, keep small chunks.
    blocks = [b.strip() for b in text.split("\n\n") if b.strip()]
    chunks: List[str] = []
    for block in blocks:
        if len(block) <= 400:
            chunks.append(block)
            continue
        # Fallback: split long blocks by sentences
        parts = re.split(r"(?<=[.!?])\\s+", block)
        for part in parts:
            part = part.strip()
            if part:
                chunks.append(part)
    return chunks


def load_evidence_chunks(evidence_dir: Path) -> List[EvidenceChunk]:
    chunks: List[EvidenceChunk] = []
    for path in sorted(evidence_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for chunk in _chunk_text(text):
            chunks.append(EvidenceChunk(source=path.name, text=chunk, score=0))
    return chunks


def retrieve_evidence(job_text: str, chunks: Iterable[EvidenceChunk], top_k: int = 6) -> List[EvidenceChunk]:
    job_tokens = _tokenize(job_text)
    scored: List[EvidenceChunk] = []
    for ch in chunks:
        overlap = job_tokens & _tokenize(ch.text)
        scored.append(EvidenceChunk(source=ch.source, text=ch.text, score=len(overlap)))
    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[: max(top_k, 1)]
