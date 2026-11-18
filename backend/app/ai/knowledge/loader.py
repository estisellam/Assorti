"""Fashion knowledge document loading for RAG ingestion."""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

KNOWLEDGE_DOCUMENTS_DIR = Path(__file__).resolve().parent / "documents"


class FashionGuideChunk(BaseModel):
    """Single searchable chunk derived from a markdown knowledge document."""

    id: str
    source_file: str
    title: str
    topic: str
    content: str
    tags: list[str] = Field(default_factory=list)


class FashionKnowledgeLoader:
    """Load markdown fashion guides into retrieval-friendly chunks."""

    def __init__(self, documents_dir: Path | None = None) -> None:
        self._documents_dir = documents_dir or KNOWLEDGE_DOCUMENTS_DIR

    def load_chunks(self) -> list[FashionGuideChunk]:
        if not self._documents_dir.exists():
            return []
        chunks: list[FashionGuideChunk] = []
        for path in sorted(self._documents_dir.glob("*.md")):
            chunks.extend(self._parse_markdown_file(path))
        return chunks

    def _parse_markdown_file(self, path: Path) -> list[FashionGuideChunk]:
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        topic = path.stem
        sections = self._split_sections(raw)
        chunks: list[FashionGuideChunk] = []
        for index, (title, body) in enumerate(sections):
            slug = self._slugify(title or topic)
            chunk_id = f"fashion-guide:{topic}:{slug or index}"
            chunks.append(
                FashionGuideChunk(
                    id=chunk_id,
                    source_file=path.name,
                    title=title or topic.replace("_", " ").title(),
                    topic=topic,
                    content=body.strip(),
                    tags=[topic, *(self._extract_tags(body))],
                )
            )
        return chunks

    @staticmethod
    def _split_sections(raw: str) -> list[tuple[str, str]]:
        lines = raw.splitlines()
        sections: list[tuple[str, list[str]]] = []
        current_title = ""
        current_lines: list[str] = []
        for line in lines:
            if line.startswith("# "):
                if current_lines:
                    sections.append((current_title, current_lines))
                current_title = line.removeprefix("# ").strip()
                current_lines = []
                continue
            if line.startswith("## "):
                if current_lines:
                    sections.append((current_title, current_lines))
                current_title = line.removeprefix("## ").strip()
                current_lines = []
                continue
            current_lines.append(line)
        if current_lines:
            sections.append((current_title, current_lines))
        if not sections:
            return [("", raw)]
        return [(title, "\n".join(body_lines).strip()) for title, body_lines in sections if body_lines]

    @staticmethod
    def _slugify(value: str) -> str:
        cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
        return cleaned

    @staticmethod
    def _extract_tags(body: str) -> list[str]:
        tags: list[str] = []
        for match in re.finditer(r"`([a-z0-9_ -]+)`", body.lower()):
            token = match.group(1).strip().replace(" ", "_")
            if token and token not in tags:
                tags.append(token)
        return tags[:8]
