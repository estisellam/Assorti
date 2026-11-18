"""Unit tests for the style knowledge provider."""

from app.ai.style_knowledge.provider import StyleKnowledgeProvider


def test_style_knowledge_provider_loads_profiles() -> None:
    """The provider loads structured style profiles from JSON assets."""
    provider = StyleKnowledgeProvider()

    profiles = provider.get_style_profiles()

    assert len(profiles) >= 10
    assert any(profile.id == "quiet_luxury" for profile in profiles)


def test_style_knowledge_provider_returns_profile_by_id() -> None:
    """Style profiles can be retrieved by identifier."""
    provider = StyleKnowledgeProvider()

    profile = provider.get_style_profile("Minimal")

    assert profile is not None
    assert profile.id == "minimal"
    assert profile.preferred_colors


def test_style_knowledge_provider_builds_snapshot() -> None:
    """The provider returns a complete knowledge snapshot for context building."""
    provider = StyleKnowledgeProvider()

    snapshot = provider.build_snapshot()

    assert snapshot.style_profiles
    assert snapshot.color_harmonies
    assert snapshot.outfit_rules
    assert snapshot.compatibility_rules
    assert snapshot.dress_codes
    assert snapshot.seasonal_rules
