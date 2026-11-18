"""Load structured fashion knowledge from data files."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.ai.fashion_knowledge.schemas import ProfessionalKnowledgeModule

KNOWLEDGE_DATA_DIR = Path(__file__).resolve().parent / "data"
PROFESSIONAL_MODULE_FILES: tuple[str, ...] = (
    "color_theory.json",
    "style_theory.json",
    "fabric_texture.json",
    "dress_codes.json",
    "body_proportion.json",
)


class ProfessionalKnowledgeLoader:
    """Loads professional fashion knowledge modules from JSON assets."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self._data_dir = data_dir or KNOWLEDGE_DATA_DIR
        self._cache: dict[str, ProfessionalKnowledgeModule] = {}

    def list_module_ids(self) -> tuple[str, ...]:
        return tuple(self.load_all().keys())

    def load_all(self) -> dict[str, ProfessionalKnowledgeModule]:
        if self._cache:
            return dict(self._cache)
        for filename in PROFESSIONAL_MODULE_FILES:
            module = self._load_file(filename)
            if module is not None:
                self._cache[module.module_id] = module
        return dict(self._cache)

    def get(self, module_id: str) -> ProfessionalKnowledgeModule | None:
        return self.load_all().get(module_id)

    def register_module(self, module: ProfessionalKnowledgeModule) -> None:
        self._cache[module.module_id] = module

    def _load_file(self, filename: str) -> ProfessionalKnowledgeModule | None:
        path = self._data_dir / filename
        if not path.exists():
            return None
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        return ProfessionalKnowledgeModule.model_validate(payload)


@lru_cache(maxsize=1)
def get_professional_knowledge_loader() -> ProfessionalKnowledgeLoader:
    """Return the cached professional knowledge loader."""
    return ProfessionalKnowledgeLoader()
