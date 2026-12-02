from pathlib import Path

ROOT = Path("mobile/src")


def test_chat_outfit_card_uses_wardrobe_image_url_helper() -> None:
    helper = (ROOT / "components/wardrobe/garmentImage.ts").read_text()
    wardrobe = (ROOT / "components/wardrobe/WardrobeItemCard.tsx").read_text()
    card = (ROOT / "components/chat/OutfitRecommendationCard.tsx").read_text()
    image = (ROOT / "components/ui/CachedRemoteImage.tsx").read_text()

    assert "image_variants?.thumbnail ?? item.image_url ?? item.image_path" in helper
    assert "resolveMediaUrl(clothingImagePath(item)" in helper
    assert "clothingImagePath(item)" in wardrobe
    assert "clothingImageUri(item)" in wardrobe
    assert "uri={imageUri}" in wardrobe
    assert "clothingImagePath(item) ?? clothingImagePath(snapshot)" in card
    assert "clothingImageUri(item) ?? clothingImageUri(snapshot)" in card
    assert "uri={imageUri}" in card
    assert "mediaRequestHeaders(resolvedUri, getApiBaseUrl(), token)" in image
