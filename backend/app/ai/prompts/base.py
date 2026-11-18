"""Prompt template primitives shared across Adèle intent modules."""

from dataclasses import dataclass

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.prompt_output import CANONICAL_LLM_JSON_CONTRACT, OPTIONAL_LLM_RESPONSE_FIELDS


@dataclass(frozen=True)
class PromptTemplate:
    """Intent-specific prompt definition with a single responsibility."""

    intent: AdelleIntent
    task_description: str
    required_context: tuple[str, ...]
    json_output_contract: str
    intent_rules: tuple[str, ...]
    task_instructions: str

    def build_task_prompt(self) -> str:
        """Render the intent-specific instructions for prompt assembly."""
        context_lines = "\n".join(f"- {item}" for item in self.required_context)
        rule_lines = "\n".join(f"- {rule}" for rule in self.intent_rules)
        return (
            f"Task:\n{self.task_description}\n\n"
            f"Required context sections:\n{context_lines}\n\n"
            f"Intent-specific rules:\n{rule_lines}\n\n"
            f"Task instructions:\n{self.task_instructions}\n\n"
            f"Expected JSON response format:\n{self.json_output_contract}"
        )


def build_json_contract(
    *,
    required_fields: tuple[str, ...],
    optional_fields: tuple[str, ...] = (),
    notes: tuple[str, ...] = (),
) -> str:
    """Document the JSON fields expected for a specific intent."""
    required_lines = "\n".join(f"- {field} (required)" for field in required_fields)
    optional_lines = "\n".join(f"- {field} (optional)" for field in optional_fields)
    note_lines = "\n".join(f"- {note}" for note in notes)
    sections = [
        "Return valid JSON only using this contract:",
        CANONICAL_LLM_JSON_CONTRACT,
        "Field requirements:",
        required_lines,
    ]
    if optional_lines:
        sections.extend(["Optional fields:", optional_lines])
    backend_derived = "\n".join(f"- {field}" for field in OPTIONAL_LLM_RESPONSE_FIELDS)
    sections.extend(
        [
            "Backend-derived fields (omit unless you have structured data to add):",
            backend_derived,
        ]
    )
    if note_lines:
        sections.extend(["Additional notes:", note_lines])
    return "\n".join(sections)
