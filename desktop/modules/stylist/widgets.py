"""Reusable stylist UI widgets."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from modules.stylist.presentation import (
    _looks_technical,
    build_item_explanation_lines,
    build_outfit_summary_bullets,
    build_selected_pieces_notes,
    build_styling_tip,
    build_wardrobe_gap_recommendation,
    humanize_principle,
    is_developer_mode,
    present_assistant_message,
    sanitize_match_factors,
)
from shared.locale import format_english_time
from shared.widgets.adele_portrait_widget import AdelePortraitWidget
from shared.widgets.chat_avatar import ChatAvatar
from shared.widgets.line_icon import LineIcon

logger = logging.getLogger(__name__)

MediaLoader = Callable[[str], bytes]
MediaUrlResolver = Callable[[str | None], str | None]


def _fade_in_widget(widget: QWidget) -> None:
    """Gently reveal a newly inserted chat row."""
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(320)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


def _plain_message_text(text: str) -> str:
    """Normalize assistant copy for a non-scrolling label."""
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    cleaned = re.sub(r"`(.+?)`", r"\1", cleaned)
    return cleaned.strip()


def _propagate_geometry_update(widget: QWidget) -> None:
    """Ask ancestor layouts to recalculate after dynamic content changes."""
    current: QWidget | None = widget
    while current is not None:
        layout = current.layout()
        if layout is not None:
            layout.activate()
        current.updateGeometry()
        current.adjustSize()
        current = current.parentWidget()


class MessageBodyLabel(QFrame):
    """Word-wrapped message body that grows with content — no scroll area."""

    def __init__(self, text: str, *, max_width: int = 520) -> None:
        super().__init__()
        self.setObjectName("messageBodyFrame")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        label = QLabel(_plain_message_text(text))
        label.setObjectName("messageBody")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setMaximumWidth(max_width)
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        layout.addWidget(label)
        self._body_label = label

    def set_body_text(self, text: str) -> None:
        """Update visible caption text for streaming replies."""
        self._body_label.setText(_plain_message_text(text))
        _propagate_geometry_update(self)


def _format_timestamp(value: str) -> str:
    return format_english_time(value)


def _score_label(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{int(round(value * 100))}%"


class _ExpandableSection(QFrame):
    """Collapsible explainability section."""

    toggled = Signal(bool)

    def __init__(self, title: str = "Why?") -> None:
        super().__init__()
        self.setObjectName("explainSection")
        self._title = title
        self._expanded = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._toggle = QToolButton()
        self._toggle.setObjectName("explainToggle")
        self._toggle.setText(f"{title} ▸")
        self._toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self._toggle.clicked.connect(self._on_toggle)
        layout.addWidget(self._toggle)

        self._body = QWidget()
        self._body.setObjectName("explainBody")
        self._body.setVisible(False)
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(12, 0, 0, 0)
        self._body_layout.setSpacing(6)
        layout.addWidget(self._body)

    def set_lines(self, lines: list[str]) -> None:
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for line in lines:
            label = QLabel(line)
            label.setObjectName("explainLine")
            label.setWordWrap(True)
            self._body_layout.addWidget(label)

    def _on_toggle(self) -> None:
        self._expanded = not self._expanded
        self._body.setVisible(self._expanded)
        self._toggle.setText(f"{self._title} {'▾' if self._expanded else '▸'}")
        self.toggled.emit(self._expanded)


class _MediaFrame(QFrame):
    """Image frame for recommendation cards."""

    def __init__(self, *, height: int = 120) -> None:
        super().__init__()
        self.setObjectName("recommendationMedia")
        self.setFixedHeight(height)
        self._label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._label.setObjectName("recommendationMediaPlaceholder")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label)

    def set_pixmap(self, pixmap: QPixmap | None, *, placeholder: str = "No image") -> None:
        if pixmap is None or pixmap.isNull():
            self._label.setText(placeholder)
            self._label.setPixmap(QPixmap())
            return
        scaled = pixmap.scaled(
            self.width() or 220,
            self.height() or 120,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._label.setText("")
        self._label.setPixmap(scaled)


class ItemRecommendationCard(QFrame):
    """Premium card for a recommended clothing item."""

    def __init__(
        self,
        recommendation: dict[str, Any],
        item: dict[str, Any] | None,
        *,
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
    ) -> None:
        super().__init__()
        self.setObjectName("itemRecommendationCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        media = _MediaFrame(height=112)
        layout.addWidget(media)

        body = QVBoxLayout()
        body.setSpacing(6)
        name = QLabel(str(item.get("name") if item else recommendation.get("item_id", "Item")))
        name.setObjectName("cardTitle")
        body.addWidget(name)

        meta_parts = []
        if item:
            if item.get("category_name"):
                meta_parts.append(str(item["category_name"]))
            if item.get("color"):
                meta_parts.append(str(item["color"]))
        meta = QLabel(" · ".join(meta_parts) or "From your wardrobe")
        meta.setObjectName("cardMeta")
        body.addWidget(meta)

        if is_developer_mode():
            scores = QLabel(
                "Score "
                f"{_score_label(recommendation.get('recommendation_score'))} · "
                f"Confidence {_score_label(recommendation.get('confidence'))}"
            )
            scores.setObjectName("cardScores")
            body.addWidget(scores)

        if item and item.get("is_favorite"):
            fav = QLabel("A wardrobe favorite")
            fav.setObjectName("favoriteBadge")
            body.addWidget(fav)

        factors = recommendation.get("match_factors") or []
        if factors and is_developer_mode():
            factor_label = QLabel(", ".join(sanitize_match_factors(list(factors))))
            factor_label.setObjectName("cardFactors")
            factor_label.setWordWrap(True)
            body.addWidget(factor_label)

        for line in build_item_explanation_lines(recommendation):
            explanation = QLabel(line)
            explanation.setObjectName("cardExplanation")
            explanation.setWordWrap(True)
            body.addWidget(explanation)

        if is_developer_mode():
            explain = _ExpandableSection("Technical details")
            explain_lines = []
            if recommendation.get("style_profiles_used"):
                explain_lines.append(
                    "Style profiles: "
                    + ", ".join(str(v) for v in recommendation["style_profiles_used"])
                )
            if recommendation.get("generated_from"):
                explain_lines.append(
                    "Sources: " + ", ".join(str(v) for v in recommendation["generated_from"])
                )
            explain.set_lines(explain_lines or ["Developer metadata only."])
            body.addWidget(explain)
        body.addStretch(1)
        layout.addLayout(body, stretch=1)

        if item and item.get("image_path"):
            url = media_url_resolver(item.get("image_path"))
            if url:
                try:
                    content = media_loader(url)
                    pixmap = QPixmap()
                    if pixmap.loadFromData(content):
                        media.set_pixmap(pixmap)
                except Exception:
                    media.set_pixmap(None)


class GeneratedOutfitCard(QFrame):
    """Editorial card for backend-assembled outfit combinations."""

    save_requested = Signal(dict)

    def __init__(
        self,
        generated_outfit: dict[str, Any],
        items_by_id: dict[str, dict[str, Any]],
        *,
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
        detail_mode: bool = False,
        is_saved: bool = False,
        is_saving: bool = False,
    ) -> None:
        super().__init__()
        self._generated_outfit = generated_outfit
        self.setObjectName("generatedOutfitCard")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        outfit_items = [
            items_by_id.get(str(item_id))
            for item_id in (generated_outfit.get("item_ids") or [])
        ]
        outfit_items = [item for item in outfit_items if item]

        title = str(generated_outfit.get("name") or "").strip()
        if title:
            title_label = QLabel(title)
            title_label.setObjectName("generatedOutfitTitle")
            title_label.setWordWrap(True)
            layout.addWidget(title_label)

        hero = QHBoxLayout()
        hero.setSpacing(6)
        hero.setContentsMargins(0, 0, 0, 0)
        for item in outfit_items:
            piece = QVBoxLayout()
            piece.setSpacing(4)
            piece.setContentsMargins(0, 0, 0, 0)
            frame = _MediaFrame(height=168)
            frame.setFixedWidth(168)
            item_name = str(item.get("name") or "Piece")
            category = str(item.get("category_name") or item.get("category") or "").strip()
            color = str(item.get("color") or "").strip()
            tooltip_parts = [item_name]
            if category:
                tooltip_parts.append(category)
            if color:
                tooltip_parts.append(color)
            frame.setToolTip(" · ".join(tooltip_parts))
            if item.get("image_path"):
                url = media_url_resolver(item.get("image_path"))
                if url:
                    try:
                        content = media_loader(url)
                        pixmap = QPixmap()
                        if pixmap.loadFromData(content):
                            frame.set_pixmap(pixmap)
                    except Exception:
                        frame.set_pixmap(None, placeholder=item_name[:1])
            else:
                frame.set_pixmap(None, placeholder=item_name[:1])
            piece.addWidget(frame)
            hero.addLayout(piece)
        hero.addStretch(1)
        layout.addLayout(hero)

        summary_title = QLabel("Why it works")
        summary_title.setObjectName("structuredSectionTitle")
        layout.addWidget(summary_title)
        for bullet in build_outfit_summary_bullets(
            generated_outfit,
            items_by_id=items_by_id,
            detail_mode=detail_mode,
        ):
            bullet_label = QLabel(f"• {bullet}")
            bullet_label.setObjectName("summaryBullet")
            bullet_label.setWordWrap(True)
            layout.addWidget(bullet_label)

        styling_tip = build_styling_tip(generated_outfit, items_by_id=items_by_id)
        if styling_tip:
            tip_label = QLabel(styling_tip)
            tip_label.setObjectName("stylingTip")
            tip_label.setWordWrap(True)
            layout.addWidget(tip_label)

        self._save_button = QPushButton("✓ Saved" if is_saved else "Save to My Outfits")
        self._save_button.setObjectName("saveOutfitButton")
        self._save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_button.setEnabled(not is_saved and not is_saving)
        if is_saved:
            self._save_button.setProperty("saved", True)
        if is_saving:
            self._save_button.setText("Saving...")
        self._save_button.clicked.connect(self._emit_save)
        layout.addWidget(self._save_button, alignment=Qt.AlignmentFlag.AlignLeft)

        if detail_mode:
            pieces_title = QLabel("Selected pieces")
            pieces_title.setObjectName("structuredSectionTitle")
            layout.addWidget(pieces_title)
            for name, note in build_selected_pieces_notes(
                generated_outfit,
                items_by_id=items_by_id,
            ):
                piece_block = QVBoxLayout()
                piece_block.setSpacing(2)
                piece_block.setContentsMargins(0, 0, 0, 0)
                name_label = QLabel(f"• {name}")
                name_label.setObjectName("cardPieceName")
                note_label = QLabel(note)
                note_label.setObjectName("cardPieceDescription")
                note_label.setWordWrap(True)
                piece_block.addWidget(name_label)
                piece_block.addWidget(note_label)
                layout.addLayout(piece_block)

            theory_lines = [
                humanize_principle(str(principle), allow_theory=True)
                for principle in generated_outfit.get("applied_principles") or []
            ]
            theory_lines = [line for line in theory_lines if line]
            reasoning = str(generated_outfit.get("reasoning_summary") or "").strip()
            if reasoning and not _looks_technical(reasoning):
                theory_lines.insert(0, reasoning.rstrip(".") + ".")
            if theory_lines:
                theory_title = QLabel("Styling rationale")
                theory_title.setObjectName("structuredSectionTitle")
                layout.addWidget(theory_title)
                for line in theory_lines[:3]:
                    label = QLabel(f"• {line}")
                    label.setObjectName("cardExplanation")
                    label.setWordWrap(True)
                    layout.addWidget(label)

        if is_developer_mode():
            dev = _ExpandableSection("Technical details")
            dev_lines = []
            if generated_outfit.get("overall_score") is not None:
                dev_lines.append(
                    f"Overall score: {_score_label(generated_outfit.get('overall_score'))}"
                )
            if generated_outfit.get("confidence") is not None:
                dev_lines.append(
                    f"Confidence: {_score_label(generated_outfit.get('confidence'))}"
                )
            if generated_outfit.get("reasoning_summary"):
                dev_lines.append(str(generated_outfit["reasoning_summary"]))
            dev.set_lines(dev_lines or ["No developer metadata."])
            layout.addWidget(dev)

        _propagate_geometry_update(self)

    def _emit_save(self) -> None:
        self.save_requested.emit(dict(self._generated_outfit))


def _build_engine_diagnostics_lines(payload: dict[str, Any]) -> list[str]:
    """Format outfit engine diagnostics for developer mode."""
    diagnostics = payload.get("engine_diagnostics")
    if not isinstance(diagnostics, dict):
        return []
    lines = [
        f"Wardrobe items: DB {diagnostics.get('database_item_count', 0)} · "
        f"Engine {diagnostics.get('engine_item_count', 0)}",
        f"Candidates: {diagnostics.get('candidates_accepted', 0)} accepted · "
        f"{diagnostics.get('candidates_evaluated', 0)} evaluated",
    ]
    if diagnostics.get("color_strategy"):
        lines.append(f"Color Strategy: {diagnostics['color_strategy']}")
    if diagnostics.get("color_strategy_reason"):
        lines.append(f"Reason: {diagnostics['color_strategy_reason']}")
    rejections = diagnostics.get("candidate_rejections") or {}
    if rejections:
        rejection_text = ", ".join(f"{key}={value}" for key, value in rejections.items())
        lines.append(f"Rejections: {rejection_text}")
    selected = diagnostics.get("selected_candidate_ids") or []
    if selected:
        lines.append(f"Selected: {', '.join(str(item_id) for item_id in selected)}")
    if diagnostics.get("selected_candidate_score") is not None:
        lines.append(
            f"Final score: {_score_label(float(diagnostics['selected_candidate_score']))}"
        )
    if diagnostics.get("failure_reason"):
        lines.append(f"Failure reason: {diagnostics['failure_reason']}")
    garment_rejections = diagnostics.get("garment_rejections") or []
    for rejection in garment_rejections[:5]:
        if isinstance(rejection, dict):
            lines.append(
                f"{rejection.get('item_name', 'Item')}: {rejection.get('reason', 'rejected')}"
            )
    return lines


class OutfitRecommendationCard(QFrame):
    """Large card for outfit recommendations."""

    def __init__(
        self,
        recommendation: dict[str, Any],
        outfit: dict[str, Any] | None,
        items_by_id: dict[str, dict[str, Any]],
        *,
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
    ) -> None:
        super().__init__()
        self.setObjectName("outfitRecommendationCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        title = QLabel(str(outfit.get("name") if outfit else "Saved outfit"))
        title.setObjectName("cardTitle")
        layout.addWidget(title)

        if is_developer_mode():
            scores = QLabel(
                "Overall "
                f"{_score_label(recommendation.get('overall_score'))} · "
                f"Style {_score_label(recommendation.get('style_score'))} · "
                f"Color {_score_label(recommendation.get('color_score'))}"
            )
            scores.setObjectName("cardScores")
            scores.setWordWrap(True)
            layout.addWidget(scores)

        thumbs = QHBoxLayout()
        thumbs.setSpacing(8)
        item_ids = []
        if outfit:
            outfit_items = outfit.get("items") or outfit.get("clothing_items") or []
            item_ids = [str(entry.get("id")) for entry in outfit_items if entry.get("id")]
        for item_id in item_ids[:4]:
            item = items_by_id.get(item_id)
            frame = _MediaFrame(height=72)
            frame.setFixedWidth(72)
            if item and item.get("image_path"):
                url = media_url_resolver(item.get("image_path"))
                if url:
                    try:
                        content = media_loader(url)
                        pixmap = QPixmap()
                        if pixmap.loadFromData(content):
                            frame.set_pixmap(pixmap)
                    except Exception:
                        frame.set_pixmap(None)
            thumbs.addWidget(frame)
        thumbs.addStretch(1)
        layout.addLayout(thumbs)

        for line in build_item_explanation_lines(recommendation):
            explanation = QLabel(line)
            explanation.setObjectName("cardExplanation")
            explanation.setWordWrap(True)
            layout.addWidget(explanation)

        if is_developer_mode():
            explain = _ExpandableSection("Technical details")
            lines = []
            if recommendation.get("generated_from"):
                lines.append("Sources: " + ", ".join(str(v) for v in recommendation["generated_from"]))
            explain.set_lines(lines or ["Developer metadata only."])
            layout.addWidget(explain)


class WardrobeGapCard(QFrame):
    """Compact actionable wardrobe insight card."""

    action_requested = Signal(str)

    def __init__(self, gap: dict[str, Any]) -> None:
        super().__init__()
        self.setObjectName("wardrobeGapCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        icon = QLabel("◆")
        icon.setObjectName("gapIcon")
        icon.setFixedWidth(16)
        layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignTop)

        copy = QVBoxLayout()
        copy.setSpacing(4)
        title_text, recommendation, action_label, action_prompt = build_wardrobe_gap_recommendation(gap)
        title = QLabel(title_text)
        title.setObjectName("insightCardTitle")
        description = QLabel(recommendation)
        description.setObjectName("insightCardBody")
        description.setWordWrap(True)
        copy.addWidget(title)
        copy.addWidget(description)

        if action_label and action_prompt:
            action = QPushButton(action_label)
            action.setObjectName("insightActionButton")
            action.setCursor(Qt.CursorShape.PointingHandCursor)
            action.clicked.connect(lambda: self.action_requested.emit(action_prompt))
            copy.addWidget(action, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addLayout(copy, stretch=1)

        if is_developer_mode():
            severity = QLabel(str(gap.get("severity") or "medium").replace("_", " ").title())
            severity.setObjectName("gapSeverity")
            layout.addWidget(severity, alignment=Qt.AlignmentFlag.AlignTop)


class WardrobeInsightsPanel(QFrame):
    """Curated wardrobe insights presented at once."""

    action_requested = Signal(str)

    def __init__(self, gaps: list[dict[str, Any]]) -> None:
        super().__init__()
        self.setObjectName("wardrobeInsightsPanel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        for gap in gaps:
            card = WardrobeGapCard(gap)
            card.action_requested.connect(self.action_requested)
            layout.addWidget(card)


class ShoppingRecommendationCard(QFrame):
    """Compact shopping recommendation card."""

    action_requested = Signal(str)

    def __init__(self, recommendation: dict[str, Any]) -> None:
        super().__init__()
        self.setObjectName("shoppingRecommendationCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        icon = QLabel("◆")
        icon.setObjectName("gapIcon")
        icon.setFixedWidth(16)
        layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignTop)

        copy = QVBoxLayout()
        copy.setSpacing(4)
        title = QLabel(str(recommendation.get("suggestion") or recommendation.get("category") or "Suggestion"))
        title.setObjectName("insightCardTitle")
        copy.addWidget(title)

        reason = str(recommendation.get("reasoning") or recommendation.get("reason") or "").strip()
        if reason:
            reason_label = QLabel(reason if reason.endswith(".") else reason + ".")
            reason_label.setObjectName("insightCardBody")
            reason_label.setWordWrap(True)
            copy.addWidget(reason_label)

        action_label = str(recommendation.get("action_label") or "").strip()
        action_prompt = str(recommendation.get("action_prompt") or "").strip()
        if action_label and action_prompt:
            action = QPushButton(action_label)
            action.setObjectName("insightActionButton")
            action.setCursor(Qt.CursorShape.PointingHandCursor)
            action.clicked.connect(lambda: self.action_requested.emit(action_prompt))
            copy.addWidget(action, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addLayout(copy, stretch=1)

        if is_developer_mode():
            meta = QLabel(
                " · ".join(
                    part
                    for part in [
                        str(recommendation.get("category") or ""),
                        str(recommendation.get("priority") or "").upper(),
                    ]
                    if part
                )
            )
            meta.setObjectName("cardMeta")
            layout.addWidget(meta, alignment=Qt.AlignmentFlag.AlignTop)


class MessageBubble(QFrame):
    """User or assistant message bubble."""

    retry_requested = Signal(str)
    insight_action_requested = Signal(str)
    outfit_save_requested = Signal(dict)

    def __init__(
        self,
        message: dict[str, Any],
        *,
        items_by_id: dict[str, dict[str, Any]],
        outfits_by_id: dict[str, dict[str, Any]],
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
        saved_outfit_signatures: set[tuple[str, ...]] | None = None,
        saving_outfit_signature: tuple[str, ...] | None = None,
    ) -> None:
        super().__init__()
        role = str(message.get("role") or "assistant")
        is_user = role == "user"
        self.setObjectName("userMessageBubble" if is_user else "assistantMessageBubble")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Minimum)
        self._streaming_body: MessageBodyLabel | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        status = str(message.get("status") or "sent")
        if status == "thinking":
            thinking = ThinkingIndicator()
            layout.addWidget(thinking)
            return

        if status == "streaming":
            streaming_text = str(message.get("content") or "").strip() or "Adèle is writing…"
            body = MessageBodyLabel(streaming_text, max_width=520)
            layout.addWidget(body)
            self._streaming_body = body
            return

        if status == "error":
            error = QLabel(str(message.get("error_message") or "Something went wrong."))
            error.setObjectName("messageError")
            error.setWordWrap(True)
            layout.addWidget(error)
            retry = QPushButton("Retry")
            retry.setObjectName("retryButton")
            retry.clicked.connect(lambda: self.retry_requested.emit(str(message.get("id") or "")))
            layout.addWidget(retry, alignment=Qt.AlignmentFlag.AlignLeft)
            return

        payload = message.get("structured_payload") or {} if not is_user else {}
        presented = (
            present_assistant_message(
                str(message.get("content") or ""),
                payload,
                items_by_id=items_by_id,
            )
            if not is_user
            else str(message.get("content") or "")
        )

        generated_outfit = payload.get("generated_outfit") if not is_user else None
        detail_mode = bool(message.get("detail_mode"))
        max_body_width = 460 if is_user else (560 if generated_outfit else 520)
        self.setMaximumWidth(680 if generated_outfit else 620)

        layout.addWidget(
            MessageBodyLabel(presented, max_width=max_body_width),
        )

        if not is_user and generated_outfit:
            item_ids = [str(item_id) for item_id in (generated_outfit.get("item_ids") or [])]
            signature = tuple(sorted({item_id for item_id in item_ids if item_id}))
            saved_signatures = saved_outfit_signatures or set()
            card = GeneratedOutfitCard(
                generated_outfit,
                items_by_id,
                media_url_resolver=media_url_resolver,
                media_loader=media_loader,
                detail_mode=detail_mode,
                is_saved=bool(signature and signature in saved_signatures),
                is_saving=bool(signature and saving_outfit_signature == signature),
            )
            card.save_requested.connect(self.outfit_save_requested)
            layout.addWidget(card)
            if detail_mode:
                self._append_structured_content(
                    layout,
                    payload,
                    items_by_id=items_by_id,
                    outfits_by_id=outfits_by_id,
                    media_url_resolver=media_url_resolver,
                    media_loader=media_loader,
                    skip_generated_outfit=True,
                    detail_mode=detail_mode,
                )
        elif not is_user:
            self._append_structured_content(
                layout,
                payload,
                items_by_id=items_by_id,
                outfits_by_id=outfits_by_id,
                media_url_resolver=media_url_resolver,
                media_loader=media_loader,
                skip_generated_outfit=True,
            )

        _propagate_geometry_update(self)

    def show_streaming_content(self, text: str) -> None:
        """Replace the thinking indicator or update the streaming caption."""
        display = text.strip() or "Adèle is writing…"
        for indicator in self.findChildren(ThinkingIndicator):
            indicator.stop_animation()
            indicator.deleteLater()
        if self._streaming_body is not None:
            self._streaming_body.set_body_text(display)
            _propagate_geometry_update(self)
            return
        layout = self.layout()
        if not isinstance(layout, QVBoxLayout):
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        body = MessageBodyLabel(display, max_width=520)
        layout.addWidget(body)
        self._streaming_body = body
        _propagate_geometry_update(self)

    def _append_structured_content(
        self,
        layout: QVBoxLayout,
        payload: dict[str, Any],
        *,
        items_by_id: dict[str, dict[str, Any]],
        outfits_by_id: dict[str, dict[str, Any]],
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
        skip_generated_outfit: bool = False,
        detail_mode: bool = False,
    ) -> None:
        if not skip_generated_outfit:
            generated_outfit = payload.get("generated_outfit")
            if generated_outfit:
                layout.addWidget(
                    GeneratedOutfitCard(
                        generated_outfit,
                        items_by_id,
                        media_url_resolver=media_url_resolver,
                        media_loader=media_loader,
                        detail_mode=detail_mode,
                    )
                )

        generated_outfit = payload.get("generated_outfit")
        outfit_item_ids = {
            str(item_id) for item_id in (generated_outfit or {}).get("item_ids") or []
        }

        item_recs = payload.get("item_recommendations") or []
        for recommendation in item_recs:
            item_id = str(recommendation.get("item_id") or "")
            if item_id in outfit_item_ids:
                continue
            layout.addWidget(
                ItemRecommendationCard(
                    recommendation,
                    items_by_id.get(item_id),
                    media_url_resolver=media_url_resolver,
                    media_loader=media_loader,
                )
            )

        if not generated_outfit:
            outfit_recs = payload.get("outfit_recommendations") or []
            for recommendation in outfit_recs:
                outfit_id = str(recommendation.get("outfit_id") or "")
                layout.addWidget(
                    OutfitRecommendationCard(
                        recommendation,
                        outfits_by_id.get(outfit_id),
                        items_by_id,
                        media_url_resolver=media_url_resolver,
                        media_loader=media_loader,
                    )
                )

        wardrobe_gaps = payload.get("wardrobe_gaps") or {}
        gaps = list(wardrobe_gaps.get("gaps") or [])
        if gaps:
            panel = WardrobeInsightsPanel(gaps)
            panel.action_requested.connect(self.insight_action_requested)
            layout.addWidget(panel)

        shopping = payload.get("shopping_recommendations") or []
        if shopping:
            for recommendation in shopping:
                card = ShoppingRecommendationCard(recommendation)
                card.action_requested.connect(self.insight_action_requested)
                layout.addWidget(card)

        explainability = payload.get("explainability") or {}
        if explainability and is_developer_mode():
            panel = _ExpandableSection("Technical details")
            lines = []
            if explainability.get("summary"):
                lines.append(str(explainability["summary"]))
            if explainability.get("style_profiles_used"):
                lines.append(
                    "Style profiles: "
                    + ", ".join(str(v) for v in explainability["style_profiles_used"])
                )
            if explainability.get("colors_influenced"):
                lines.append(
                    "Colors considered: "
                    + ", ".join(str(v) for v in explainability["colors_influenced"])
                )
            if explainability.get("preferences_considered"):
                lines.append(
                    "Preferences: "
                    + ", ".join(str(v) for v in explainability["preferences_considered"])
                )
            if explainability.get("generated_from"):
                lines.append(
                    "Sources: " + ", ".join(str(v) for v in explainability["generated_from"])
                )
            lines.extend(_build_engine_diagnostics_lines(payload))
            panel.set_lines(lines)
            layout.addWidget(panel)


class ChatMessageRow(QWidget):
    """Messenger row with avatar, bubble, and optional timestamp."""

    retry_requested = Signal(str)
    insight_action_requested = Signal(str)
    outfit_save_requested = Signal(dict)

    def __init__(
        self,
        message: dict[str, Any],
        *,
        items_by_id: dict[str, dict[str, Any]],
        outfits_by_id: dict[str, dict[str, Any]],
        media_url_resolver: MediaUrlResolver,
        media_loader: MediaLoader,
        user_avatar: QPixmap | None,
        user_initial: str,
        animate: bool = True,
        saved_outfit_signatures: set[tuple[str, ...]] | None = None,
        saving_outfit_signature: tuple[str, ...] | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("chatMessageRow")
        is_user = str(message.get("role") or "") == "user"
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(10)

        avatar = ChatAvatar(size=56)
        if is_user:
            avatar.set_user(user_avatar, user_initial)
        else:
            avatar.set_assistant()

        bubble = MessageBubble(
            message,
            items_by_id=items_by_id,
            outfits_by_id=outfits_by_id,
            media_url_resolver=media_url_resolver,
            media_loader=media_loader,
            saved_outfit_signatures=saved_outfit_signatures,
            saving_outfit_signature=saving_outfit_signature,
        )
        bubble.retry_requested.connect(self.retry_requested)
        bubble.insight_action_requested.connect(self.insight_action_requested)
        bubble.outfit_save_requested.connect(self.outfit_save_requested)

        timestamp = _format_timestamp(str(message.get("created_at") or ""))
        column = QVBoxLayout()
        column.setSpacing(4)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(bubble, alignment=Qt.AlignmentFlag.AlignRight if is_user else Qt.AlignmentFlag.AlignLeft)
        if timestamp:
            time_label = QLabel(timestamp)
            time_label.setObjectName("messageTime")
            time_label.setAlignment(
                Qt.AlignmentFlag.AlignRight if is_user else Qt.AlignmentFlag.AlignLeft
            )
            column.addWidget(time_label)

        if is_user:
            row.addStretch(1)
            row.addLayout(column, stretch=0)
            row.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignTop)
        else:
            row.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignTop)
            row.addLayout(column, stretch=0)
            row.addStretch(1)

        if animate and not is_user and str(message.get("status") or "") != "thinking":
            _fade_in_widget(self)


class ThinkingIndicator(QFrame):
    """Neutral three-dot typing indicator for AI responses."""

    _PHASES: tuple[tuple[bool, bool, bool], ...] = (
        (True, False, False),
        (True, True, False),
        (False, True, True),
        (False, False, True),
        (False, True, True),
        (True, True, False),
    )

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("typingIndicator")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._dots: list[QLabel] = []
        for _ in range(3):
            dot = QLabel()
            dot.setObjectName("typingDot")
            dot.setFixedSize(6, 6)
            dot.setProperty("active", False)
            self._dots.append(dot)
            layout.addWidget(dot)
        self._step = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(380)
        self._tick()

    def stop_animation(self) -> None:
        """Stop the animation timer before the widget is destroyed."""
        self._timer.stop()

    def _tick(self) -> None:
        phase = self._PHASES[self._step % len(self._PHASES)]
        self._step += 1
        for dot, active in zip(self._dots, phase, strict=True):
            dot.setProperty("active", active)
            dot.style().unpolish(dot)
            dot.style().polish(dot)


class ClarificationChipBar(QFrame):
    """Structured answer chips shown when Adèle asks a clarification question."""

    chip_selected = Signal(str, str, object)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("clarificationChipBar")
        self._field_name: str | None = None
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self.hide()

    def set_choices(
        self,
        field_name: str | None,
        choices: list[tuple[str, str | int]],
    ) -> None:
        """Render chip buttons for the active clarification field."""
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._field_name = field_name
        if not field_name or not choices:
            self.hide()
            return
        for label, value in choices:
            button = QPushButton(label)
            button.setObjectName("clarificationChip")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, lbl=label, val=value: self._emit_chip(lbl, val)
            )
            self._layout.addWidget(button)
        self._layout.addStretch(1)
        self.show()

    def _emit_chip(self, label: str, value: str | int) -> None:
        if self._field_name:
            self.chip_selected.emit(self._field_name, label, value)


class SuggestedPromptRow(QFrame):
    """Single-line clickable suggestion — no card chrome."""

    triggered = Signal(str)

    def __init__(self, action_id: str, icon_name: str, label: str) -> None:
        super().__init__()
        self._action_id = action_id
        self.setObjectName("suggestedPrompt")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(11)
        icon = LineIcon(icon_name, size=19, color="#a7b08a")
        icon.setObjectName("suggestedPromptIcon")
        icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignVCenter)
        text = QLabel(label)
        text.setObjectName("suggestedPromptLabel")
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(text, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addStretch(1)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.triggered.emit(self._action_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class SuggestedPromptList(QWidget):
    """Vertically stacked ChatGPT-style suggested prompts."""

    prompt_selected = Signal(str)

    def __init__(self, prompts: tuple[Any, ...]) -> None:
        super().__init__()
        self.setObjectName("suggestedPromptList")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        for prompt in prompts:
            row = SuggestedPromptRow(prompt.action_id, prompt.icon_name, prompt.label)
            row.triggered.connect(self.prompt_selected)
            layout.addWidget(row, alignment=Qt.AlignmentFlag.AlignHCenter)


class WelcomeStudioWidget(QFrame):
    """Luxury welcome studio shown before the first message."""

    quick_action_requested = Signal(str)
    _FADE_MS = 180

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("stylistWelcomeStudio")
        self._fade_animation: QPropertyAnimation | None = None
        self._opacity = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity)
        self._opacity.setOpacity(1.0)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 24, 0, 16)
        outer.setSpacing(0)
        outer.addStretch(2)

        content = QWidget()
        content.setObjectName("welcomeStudioContent")
        content.setMaximumWidth(560)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        brand = QVBoxLayout()
        brand.setSpacing(6)
        brand_title = QLabel("Adèle")
        brand_title.setObjectName("welcomeBrandTitle")
        brand_subtitle = QLabel("Your Personal Stylist")
        brand_subtitle.setObjectName("welcomeBrandSubtitle")
        brand.addWidget(brand_title, alignment=Qt.AlignmentFlag.AlignHCenter)
        brand.addWidget(brand_subtitle, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addLayout(brand)
        layout.addSpacing(32)

        portrait = AdelePortraitWidget(size=104, object_name="adelePortrait")
        layout.addWidget(portrait, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(28)

        greeting = QVBoxLayout()
        greeting.setSpacing(8)
        hello = QLabel("Hello, I'm Adèle.")
        hello.setObjectName("welcomeGreeting")
        prompt = QLabel("How would you like me to style you today?")
        prompt.setObjectName("welcomePrompt")
        prompt.setWordWrap(True)
        prompt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        greeting.addWidget(hello, alignment=Qt.AlignmentFlag.AlignHCenter)
        greeting.addWidget(prompt, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addLayout(greeting)
        layout.addSpacing(28)

        from modules.stylist.quick_actions import SUGGESTED_PROMPTS

        self._prompt_list = SuggestedPromptList(SUGGESTED_PROMPTS)
        self._prompt_list.prompt_selected.connect(self._emit_prompt)
        layout.addWidget(self._prompt_list, alignment=Qt.AlignmentFlag.AlignHCenter)

        outer.addWidget(content, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(3)

    def set_opacity(self, value: float) -> None:
        """Set welcome layer opacity (0.0–1.0)."""
        self._opacity.setOpacity(max(0.0, min(1.0, value)))

    def fade_out(self, on_finished: Callable[[], None] | None = None) -> None:
        """Fade the welcome studio away when conversation begins."""
        if self._fade_animation is not None:
            self._fade_animation.stop()
        animation = QPropertyAnimation(self._opacity, b"opacity", self)
        animation.setDuration(self._FADE_MS)
        animation.setStartValue(self._opacity.opacity())
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        if on_finished is not None:
            animation.finished.connect(on_finished)
        animation.start()
        self._fade_animation = animation

    def _emit_prompt(self, action_id: str) -> None:
        logger.info("WelcomeStudioWidget prompt action_id=%r", action_id)
        self.quick_action_requested.emit(action_id)


# Backward-compatible alias for imports/tests in transition.
EmptyStateWidget = WelcomeStudioWidget
