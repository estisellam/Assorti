"""Category seed data for local development and tests."""

from uuid import UUID

CATEGORIES = [
    {
        "id": UUID("11111111-1111-4111-8111-111111111101"),
        "name": "Tops",
        "slug": "tops",
        "icon": "shirt",
        "sort_order": 1,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111102"),
        "name": "Bottoms",
        "slug": "bottoms",
        "icon": "pants",
        "sort_order": 2,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111103"),
        "name": "Dresses",
        "slug": "dresses",
        "icon": "dress",
        "sort_order": 3,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111104"),
        "name": "Outerwear",
        "slug": "outerwear",
        "icon": "jacket",
        "sort_order": 4,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111105"),
        "name": "Shoes",
        "slug": "shoes",
        "icon": "shoes",
        "sort_order": 5,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111106"),
        "name": "Accessories",
        "slug": "accessories",
        "icon": "accessories",
        "sort_order": 6,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111107"),
        "name": "Activewear",
        "slug": "activewear",
        "icon": "activewear",
        "sort_order": 7,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111108"),
        "name": "Skirts",
        "slug": "skirts",
        "icon": "skirt",
        "sort_order": 8,
        "is_system": True,
    },
    {
        "id": UUID("11111111-1111-4111-8111-111111111109"),
        "name": "Bags",
        "slug": "bags",
        "icon": "bag",
        "sort_order": 9,
        "is_system": True,
    },
]

DEFAULT_CATEGORY_ID = CATEGORIES[0]["id"]
