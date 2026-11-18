"""Statement piece detection and balance rules."""

from __future__ import annotations

from app.ai.intelligence.schemas import AnalyzedItem, CreativityLevel


class StatementPieceDetector:
    """Detect focal items and evaluate statement balance."""

    def detect(self, items: list[AnalyzedItem]) -> list[str]:
        statements = [item.name for item in items if item.is_statement_candidate]
        return statements

    def evaluate_balance(
        self,
        *,
        statement_pieces: list[str],
        creativity_level: CreativityLevel,
        max_allowed: int,
    ) -> tuple[float, list[str], list[str]]:
        """Return balance adjustment, reasons, and warnings."""
        count = len(statement_pieces)
        reasons: list[str] = []
        warnings: list[str] = []
        adjustment = 0.0

        if count == 1:
            adjustment += 0.75
            reasons.append("One statement piece creates a clear focal point.")
        elif count == 0:
            reasons.append("No dominant statement piece detected; look reads quiet and balanced.")
        elif count > max_allowed:
            adjustment -= 1.5 if creativity_level.value < CreativityLevel.BOLD.value else 0.5
            warnings.append(
                "Multiple competing statement pieces reduce coherence unless intentionally editorial."
            )
        elif count == 2 and creativity_level.value >= CreativityLevel.TRENDY.value:
            adjustment += 0.25
            reasons.append("Two focal elements can work at this creativity level when anchored.")

        return adjustment, reasons, warnings
