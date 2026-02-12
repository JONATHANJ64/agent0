from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

from src.agent0.rag import EvidenceChunk, load_evidence_chunks, retrieve_evidence


@dataclass(frozen=True)
class PromptBundle:
    prompt_text: str
    evidence: List[EvidenceChunk]


def _format_evidence(chunks: List[EvidenceChunk]) -> str:
    lines: list[str] = []
    for ch in chunks:
        lines.append(f"[{ch.source}] {ch.text}")
    return "\n".join(lines)


def build_prompt(
    job_text: str,
    prompt_path: Path,
    evidence_dir: Path,
    top_k: int = 6,
) -> PromptBundle:
    template = prompt_path.read_text(encoding="utf-8")
    all_chunks = load_evidence_chunks(evidence_dir)
    selected = retrieve_evidence(job_text, all_chunks, top_k=top_k)
    evidence_text = _format_evidence(selected)

    prompt = template.replace("{JOB_POSTING}", job_text).replace("{EVIDENCE}", evidence_text)
    return PromptBundle(prompt_text=prompt, evidence=selected)


def write_draft(path: Path, header: str, prompt: PromptBundle) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n\n")
        f.write("---- PROMPT ----\n")
        f.write(prompt.prompt_text)
        f.write("\n")
