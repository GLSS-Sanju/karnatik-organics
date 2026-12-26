"""Tests for delivery address vs GPS/map matching with Shivamogga multi-PIN codes."""

from app.services import location_service


def test_exact_pin_and_shimoga_alias_match(monkeypatch):
    monkeypatch.setattr(
        location_service,
        "_reverse_geocode_nominatim",
        lambda _lat, _lon: {
            "display_name": "Manohar Layout, Abbalagere, Shivamogga, Karnataka 577204, India",
            "road": "Abbalagere Road",
            "suburb": "Manohar Layout",
            "city": "Shivamogga",
            "postcode": "577204",
        },
    )
    res = location_service.evaluate_address_location_match(
        postal_code="577204",
        state="Karnataka",
        address_line1="118/119, Manohar Layout, Abbalagere",
        city="Shimoga",
        gps_latitude=13.9498,
        gps_longitude=75.5564,
    )
    assert res["serviceable"] is True
    assert res["gps_verified"] is True
    assert res["pin_match"] is True
    assert res["city_match"] is True
    assert res["road_area_match"] is True
    assert res["match_status"] == "matched"
    assert res["can_confirm"] is True
    assert res["similarity_score"] >= 80
    assert "google.com/maps" in str(res["google_maps_url"])


def test_shivamogga_different_pin_is_blocked_as_mismatch(monkeypatch):
    monkeypatch.setattr(
        location_service,
        "_reverse_geocode_nominatim",
        lambda _lat, _lon: {
            "display_name": "Durgigudi, BH Road, Shivamogga, Karnataka 577201, India",
            "road": "BH Road",
            "suburb": "Durgigudi",
            "city": "Shivamogga",
            "postcode": "577201",
        },
    )
    res = location_service.evaluate_address_location_match(
        postal_code="577204",
        state="Karnataka",
        address_line1="Vinoba Nagar",
        city="Shimoga",
        gps_latitude=13.9299,
        gps_longitude=75.5681,
    )
    assert res["pin_match"] is False
    assert res["match_status"] == "mismatch"
    assert res["can_confirm"] is False
    assert "577204" in str(res["message"]) and "577201" in str(res["message"])


def test_offline_zone_fallback_matches_and_detects_far_gps(monkeypatch):
    monkeypatch.setattr(location_service, "_reverse_geocode_nominatim", lambda _lat, _lon: None)

    near = location_service.evaluate_address_location_match(
        postal_code="577204",
        state="Karnataka",
        address_line1="118 Manohar Layout, Abbalagere",
        city="Shimoga",
        gps_latitude=13.9498,
        gps_longitude=75.5564,
    )
    assert near["map_source"] == "zone_fallback"
    assert near["match_status"] == "matched"
    assert near["can_confirm"] is True

    far = location_service.evaluate_address_location_match(
        postal_code="577201",
        state="Karnataka",
        address_line1="Durgigudi",
        city="Shivamogga",
        gps_latitude=12.9716,  # Bengaluru
        gps_longitude=77.5946,
    )
    assert far["match_status"] == "mismatch"
    assert far["can_confirm"] is False


def test_pin_only_mode_provides_google_maps_preview():
    res = location_service.evaluate_address_location_match(
        postal_code="577201",
        state="Karnataka",
        address_line1="Durgigudi",
        city="Shivamogga",
    )
    assert res["match_status"] == "pin_only"
    assert res["gps_verified"] is False
    assert res["can_confirm"] is True
    assert "google.com/maps" in str(res["google_maps_embed_url"])
