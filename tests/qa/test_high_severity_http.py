"""Independent HTTP retries of ownership and erasure exploits; no model requests."""

from tests.qa.test_audit_api import api as api
from tests.qa.test_audit_api import account


def test_http_foreign_references_and_encoded_traversal_are_denied(api):
    from app.utils.clothing_item_image_storage import get_uploads_root

    client, category = api
    a = account(client, "security-a")
    b = account(client, "security-b")
    a_id = client.get("/api/v1/auth/me", headers=a).json()["id"]
    b_id = client.get("/api/v1/auth/me", headers=b).json()["id"]
    relative = f"clothing-items/{b_id}/synthetic.jpg"
    victim = get_uploads_root() / relative
    victim.parent.mkdir(parents=True)
    victim.write_bytes(b"synthetic bytes")
    foreign = "/uploads/" + relative
    assert (
        client.post(
            "/api/v1/clothing-items",
            headers=a,
            json={"name": "A", "category_id": category, "image_path": foreign},
        ).status_code
        == 422
    )
    created = client.post(
        "/api/v1/clothing-items", headers=a, json={"name": "A", "category_id": category}
    ).json()
    for payload in (
        {"image_path": foreign},
        {"fashion_metadata": {"image_variants": {"display": foreign}}},
    ):
        assert (
            client.put(
                f'/api/v1/clothing-items/{created["id"]}', headers=a, json=payload
            ).status_code
            == 422
        )
    assert client.get(foreign, headers=a).status_code == 401
    assert client.get(foreign, headers=b).content == b"synthetic bytes"
    encoded = f"/uploads/clothing-items/{a_id}/%2e%2e/{b_id}/synthetic.jpg"
    assert client.get(encoded, headers=a).status_code in (401, 404)
    assert (
        client.delete(f'/api/v1/clothing-items/{created["id"]}', headers=a).status_code
        == 204
    )
    assert victim.exists()
    # /uploads is a direct response: no credentialed redirect chain for media clients.
    response = client.get(foreign, headers=b, follow_redirects=False)
    assert response.status_code == 200 and "location" not in response.headers
