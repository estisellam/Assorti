"""Tests for outfit candidate clustering and user constraints."""

from uuid import UUID

from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_clustering import select_diverse_candidates
from app.ai.recommendation.user_outfit_constraints import (
    candidate_satisfies_constraints,
    parse_user_outfit_constraints,
)
from app.ai.schemas.garment_metadata import GarmentFashionMetadata, ScoredValue
from app.ai.schemas.wardrobe_context import WardrobeItemContext


def _item(item_id: UUID, *, category: str, name: str, color: str = "black") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        fashion_metadata=GarmentFashionMetadata(
            primary_color=color,
            style_profiles=[ScoredValue(value="classic", confidence=0.9)],
            formality_score=6,
        ),
    )


class TestOutfitClustering:
    def test_select_diverse_candidates_returns_multiple_families(self) -> None:
        dress = _item(UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), category="Dress", name="Red Dress", color="red")
        top = _item(UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"), category="Top", name="Silk Top", color="ivory")
        bottom = _item(UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"), category="Trousers", name="Navy Pants", color="navy")
        shoes_a = _item(UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"), category="Heels", name="Black Heels", color="black")
        shoes_b = _item(UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"), category="Loafers", name="Brown Loafers", color="brown")
        items_by_id = {
            dress.id: dress,
            top.id: top,
            bottom.id: bottom,
            shoes_a.id: shoes_a,
            shoes_b.id: shoes_b,
        }
        candidates = [
            OutfitCandidate(item_ids=(dress.id, shoes_a.id), score=0.92, rationale_tags=("dress_look",)),
            OutfitCandidate(item_ids=(dress.id, shoes_b.id), score=0.90, rationale_tags=("dress_look",)),
            OutfitCandidate(item_ids=(top.id, bottom.id, shoes_a.id), score=0.88, rationale_tags=("classic_combination",)),
            OutfitCandidate(item_ids=(top.id, bottom.id, shoes_b.id), score=0.86, rationale_tags=("classic_combination",)),
        ]
        selected = select_diverse_candidates(
            candidates,
            items_by_id=items_by_id,
            pool_size=4,
            select_count=2,
        )
        assert len(selected) == 2
        assert selected[0].item_ids != selected[1].item_ids


class TestUserOutfitConstraints:
    def test_parse_required_red_dress(self) -> None:
        dress = _item(UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), category="Dress", name="Red Dress", color="red")
        constraints = parse_user_outfit_constraints(
            "Build me an outfit using my red dress",
            wardrobe_items=[dress],
        )
        assert dress.id in constraints.required_item_ids

    def test_candidate_must_include_required_garment(self) -> None:
        dress = _item(UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), category="Dress", name="Red Dress", color="red")
        shoes = _item(UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"), category="Heels", name="Heels", color="black")
        constraints = parse_user_outfit_constraints(
            "Use my red dress",
            wardrobe_items=[dress, shoes],
        )
        assert candidate_satisfies_constraints(
            (dress.id, shoes.id),
            constraints=constraints,
            items_by_id={dress.id: dress, shoes.id: shoes},
        )
        assert not candidate_satisfies_constraints(
            (shoes.id,),
            constraints=constraints,
            items_by_id={dress.id: dress, shoes.id: shoes},
        )

    def test_no_black_excludes_black_garments(self) -> None:
        black_top = _item(UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), category="Top", name="Black Top", color="black")
        ivory_skirt = _item(UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"), category="Skirt", name="Ivory Skirt", color="ivory")
        constraints = parse_user_outfit_constraints("No black please", wardrobe_items=[black_top, ivory_skirt])
        assert "black" in constraints.excluded_colors
        assert not candidate_satisfies_constraints(
            (black_top.id, ivory_skirt.id),
            constraints=constraints,
            items_by_id={black_top.id: black_top, ivory_skirt.id: ivory_skirt},
        )
