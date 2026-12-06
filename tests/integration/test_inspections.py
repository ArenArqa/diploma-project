import pytest

from tests.unit.test_inspection_validation import pin

pytestmark = pytest.mark.integration


async def test_inspection_permissions_roundtrip_clear_and_catalog(client, inventory, headers):
    car_id = inventory.cars[2]
    path = f"/api/v1/cars/{car_id}"
    assert (await client.patch(path, json={"damage_reports": [pin()]})).status_code == 401
    forbidden = await client.patch(path, headers=headers["dealer"], json={"damage_reports": [pin()]})
    assert forbidden.status_code == 404
    response = await client.patch(
        path, headers=headers["user"], json={"damage_reports": [pin(label="wrong")]}
    )
    assert response.status_code == 200, response.text
    assert response.json()["damage_reports"][0]["label"] == "Hood"
    listings = (await client.get("/api/v1/listings?listing_type=sale")).json()["items"]
    car = next(item["car"] for item in listings if item["car"]["id"] == str(car_id))
    assert car["damage_reports"] == response.json()["damage_reports"]
    invalid = await client.patch(path, headers=headers["user"], json={"damage_reports": [pin(x=101)]})
    assert invalid.status_code == 422
    cleared = await client.patch(path, headers=headers["user"], json={"damage_reports": []})
    assert cleared.status_code == 200 and cleared.json()["damage_reports"] == []
