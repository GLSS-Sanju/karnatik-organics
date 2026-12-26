"""Delivery address vs. GPS/map similarity verification with Shivamogga multi-PIN support."""

from difflib import SequenceMatcher
import math
import os
import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote_plus

import httpx

SHIVAMOGGA_CENTER: Tuple[float, float] = (13.9299, 75.5681)

# Approximate centers & well-known areas for multiple Shivamogga (Shimoga) PIN codes
SHIVAMOGGA_PIN_ZONES: Dict[str, Dict[str, object]] = {
    "577201": {
        "lat": 13.9299,
        "lon": 75.5681,
        "areas": [
            "durgigudi",
            "bh road",
            "gandhi bazaar",
            "tilak nagar",
            "old town",
            "savalanga road",
            "rajendra nagar",
            "jayanagar",
        ],
        "label": "Shivamogga Central (577201)",
    },
    "577202": {
        "lat": 13.9182,
        "lon": 75.5734,
        "areas": [
            "vidyanagar",
            "kuvempu nagar",
            "ravindra nagar",
            "gopi circle",
            "hosamane",
            "tunga nagar",
        ],
        "label": "Shivamogga Vidyanagar / Kuvempu Nagar (577202)",
    },
    "577203": {
        "lat": 13.9125,
        "lon": 75.5568,
        "areas": [
            "gopal gowda extension",
            "gopalagowda",
            "basavanagudi",
            "kallahalli",
            "bombay nagar",
        ],
        "label": "Shivamogga Gopal Gowda Ext (577203)",
    },
    "577204": {
        "lat": 13.9498,
        "lon": 75.5564,
        "areas": [
            "vinoba nagar",
            "navule",
            "alkola",
            "abbalagere",
            "basavana ganguru",
            "manohar layout",
            "shankar mutt road",
            "jail road",
        ],
        "label": "Shivamogga Vinoba Nagar / Abbalagere (577204)",
    },
    "577205": {
        "lat": 13.9395,
        "lon": 75.5450,
        "areas": [
            "kashipura",
            "gandhi nagar",
            "bharathi colony",
            "ashoka nagar",
        ],
        "label": "Shivamogga Kashipura / Gandhi Nagar (577205)",
    },
    "577216": {
        "lat": 13.9482,
        "lon": 75.5912,
        "areas": ["sogane", "airport road", "mattur"],
        "label": "Shivamogga Sogane / Airport Road (577216)",
    },
    "577222": {
        "lat": 13.9631,
        "lon": 75.5815,
        "areas": ["nidige", "industrial area"],
        "label": "Shivamogga Nidige (577222)",
    },
}

_ALIASES = {
    "shimoga": "shivamogga",
    "shimogga": "shivamogga",
    "bangalore": "bengaluru",
    "mysore": "mysuru",
    "mangalore": "mangaluru",
    "rd": "road",
    "ext": "extension",
    "extn": "extension",
    "ngr": "nagar",
    "lyt": "layout",
    "st": "street",
}

_STOP_WORDS = {
    "near",
    "opp",
    "opposite",
    "behind",
    "next",
    "to",
    "the",
    "of",
    "and",
    "in",
    "no",
    "cross",
    "main",
    "stage",
    "phase",
    "block",
    "india",
    "karnataka",
    "district",
}


def _normalize_text(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (raw or "").lower())
    tokens = [_ALIASES.get(tok, tok) for tok in cleaned.split() if tok]
    return " ".join(tokens)


def _content_tokens(raw: str) -> set[str]:
    norm = _normalize_text(raw)
    return {tok for tok in norm.split() if len(tok) >= 3 and tok not in _STOP_WORDS and not tok.isdigit()}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def _reverse_geocode_nominatim(lat: float, lon: float) -> Optional[Dict[str, str]]:
    """Best-effort free OpenStreetMap Nominatim reverse geocode (no API key required)."""
    if os.getenv("PYTEST_CURRENT_TEST"):
        return None
    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "jsonv2",
                "lat": f"{lat:.6f}",
                "lon": f"{lon:.6f}",
                "addressdetails": 1,
            },
            headers={"User-Agent": "KarnatikOrganicsAddressVerifier/1.0"},
            timeout=5.0,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        addr = data.get("address") or {}
        road = str(addr.get("road") or addr.get("pedestrian") or addr.get("neighbourhood") or "").strip()
        suburb = str(addr.get("suburb") or addr.get("residential") or addr.get("village") or addr.get("hamlet") or "").strip()
        city = str(addr.get("city") or addr.get("town") or addr.get("county") or addr.get("state_district") or "").strip()
        postcode = re.sub(r"\D", "", str(addr.get("postcode") or ""))[:6]
        display = str(data.get("display_name") or "").strip()
        if not display and not postcode and not road:
            return None
        return {
            "display_name": display,
            "road": road,
            "suburb": suburb,
            "city": city,
            "postcode": postcode,
        }
    except Exception:
        return None


def evaluate_address_location_match(
    *,
    postal_code: str,
    state: str,
    address_line1: str = "",
    address_line2: str = "",
    landmark: str = "",
    city: str = "",
    gps_latitude: Optional[float] = None,
    gps_longitude: Optional[float] = None,
) -> Dict[str, object]:
    """Compare typed delivery address against live GPS/map lookup and return match details."""
    pin = postal_code.strip()
    typed_street = " ".join(part for part in (address_line1, address_line2, landmark) if part and part.strip())
    typed_city = city.strip()
    typed_full = ", ".join(part for part in (typed_street, typed_city, state.strip(), pin) if part)
    is_karnataka_pin = pin.startswith(("56", "57", "58", "59"))
    region_label = "Karnataka (Priority Local Dispatch)" if is_karnataka_pin else f"India ({state or 'IN'})"
    if pin in SHIVAMOGGA_PIN_ZONES:
        region_label = str(SHIVAMOGGA_PIN_ZONES[pin]["label"])

    gps_ok = gps_latitude is not None and gps_longitude is not None
    if not gps_ok:
        map_query = quote_plus(typed_full or f"{pin}, India")
        return {
            "serviceable": True,
            "gps_verified": False,
            "region_label": region_label,
            "message": f"PIN {pin} checked ({region_label}). Allow GPS location access to verify your exact road and PIN on the map.",
            "match_status": "pin_only",
            "can_confirm": True,
            "pin_match": None,
            "city_match": None,
            "road_area_match": None,
            "similarity_score": 0,
            "map_source": "pin_only",
            "map_address": typed_full or f"PIN {pin}, {state}",
            "map_road": None,
            "map_city": typed_city or None,
            "map_postal_code": pin,
            "match_reasons": [
                f"PIN {pin} is valid and serviceable ({region_label}).",
                "GPS not shared yet — click 'Allow Location & Verify on Map' to compare road name and postcode.",
            ],
            "google_maps_url": f"https://www.google.com/maps/search/?api=1&query={map_query}",
            "google_maps_embed_url": f"https://www.google.com/maps?q={map_query}&z=15&output=embed",
        }

    lat = float(gps_latitude)  # type: ignore[arg-type]
    lon = float(gps_longitude)  # type: ignore[arg-type]
    gmaps_url = f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}"
    gmaps_embed = f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}&z=16&output=embed"
    in_karnataka_gps = 11.5 <= lat <= 18.6 and 74.0 <= lon <= 78.6
    if in_karnataka_gps and pin not in SHIVAMOGGA_PIN_ZONES:
        region_label = "Karnataka GPS Verified"

    geo = _reverse_geocode_nominatim(lat, lon)
    reasons: List[str] = []

    if geo:
        map_pin = geo.get("postcode") or ""
        map_road_raw = " ".join(p for p in (geo.get("road"), geo.get("suburb")) if p).strip()
        map_city = geo.get("city") or ""
        map_display = geo.get("display_name") or f"{lat:.6f}, {lon:.6f}"

        pin_match: Optional[bool] = (pin == map_pin) if map_pin else None
        if pin_match is True:
            reasons.append(f"PIN code matches exactly ({pin}).")
        elif pin_match is False:
            reasons.append(f"PIN code mismatch: typed {pin} vs map GPS {map_pin}.")
        else:
            reasons.append(f"Map lookup did not return a postcode; please check PIN {pin} on the map pin.")

        city_match: Optional[bool] = None
        if typed_city and map_city:
            tc_norm = _normalize_text(typed_city)
            mc_norm = _normalize_text(map_city)
            tc_tokens = _content_tokens(typed_city)
            mc_tokens = _content_tokens(map_city)
            city_match = bool(
                tc_norm == mc_norm
                or tc_norm in mc_norm
                or mc_norm in tc_norm
                or (tc_tokens and mc_tokens and (tc_tokens & mc_tokens))
            )
            if city_match:
                reasons.append(f"City matches ({typed_city} ↔ {map_city}).")
            else:
                reasons.append(f"City mismatch: typed {typed_city} vs map GPS {map_city}.")

        road_area_match: Optional[bool] = None
        road_score = 0
        if typed_street.strip() and (map_road_raw or map_display):
            typed_toks = _content_tokens(typed_street)
            map_toks = _content_tokens(f"{map_road_raw} {map_display}")
            overlap = typed_toks & map_toks
            seq_ratio = SequenceMatcher(
                None,
                _normalize_text(typed_street),
                _normalize_text(map_road_raw or map_display),
            ).ratio()
            tok_ratio = (len(overlap) / max(1, len(typed_toks))) if typed_toks else 0.0
            road_score = int(round(max(tok_ratio, seq_ratio) * 100))
            road_area_match = bool(overlap) or seq_ratio >= 0.48
            if overlap:
                sample = ", ".join(sorted(overlap)[:4])
                reasons.append(f"Road/area words match ({sample}).")
            elif road_area_match:
                reasons.append("Road/area name is similar to the GPS map address.")
            else:
                reasons.append("Road/area name does not appear to match the GPS map location.")

        # Weighted similarity score (0-100)
        score = 0
        if pin_match is True:
            score += 55
        if city_match is True:
            score += 20
        score += int(round(min(100, road_score) * 0.25))

        if pin_match is False:
            match_status = "mismatch"
            can_confirm = False
            message = (
                f"Address mismatch: your typed PIN ({pin}) does not match the GPS/map PIN ({map_pin}). "
                "Update your address or re-verify GPS at the delivery location to place the order."
            )
        elif city_match is False and not road_area_match:
            match_status = "mismatch"
            can_confirm = False
            message = (
                f"Location mismatch: typed city ({typed_city}) differs from GPS/map city ({map_city}). "
                "Please verify the right delivery address and PIN."
            )
        elif (pin_match is True and (road_area_match is True or city_match is True)) or (
            pin_match is None and city_match is True and road_area_match is True
        ):
            match_status = "matched"
            can_confirm = True
            message = f"Address and GPS/map location match (PIN {pin}, {region_label}). Confirm both below to order."
        else:
            match_status = "partial"
            can_confirm = True
            message = f"Location is close (PIN {pin}), but road details need visual confirmation on the map."

        return {
            "serviceable": True,
            "gps_verified": True,
            "region_label": region_label,
            "message": message,
            "match_status": match_status,
            "can_confirm": can_confirm,
            "pin_match": pin_match,
            "city_match": city_match,
            "road_area_match": road_area_match,
            "similarity_score": min(100, score),
            "map_source": "openstreetmap",
            "map_address": map_display,
            "map_road": map_road_raw or None,
            "map_city": map_city or None,
            "map_postal_code": map_pin or None,
            "match_reasons": reasons,
            "google_maps_url": gmaps_url,
            "google_maps_embed_url": gmaps_embed,
        }

    # Offline / fallback zone comparison (especially for Shivamogga / Shimoga multi-PIN codes)
    dist_shivamogga = _haversine_km(lat, lon, SHIVAMOGGA_CENTER[0], SHIVAMOGGA_CENTER[1])
    typed_city_norm = _normalize_text(typed_city)
    is_smg_city = "shivamogga" in typed_city_norm
    is_smg_pin = pin.startswith("5772")

    zone_info = SHIVAMOGGA_PIN_ZONES.get(pin)
    if zone_info:
        z_lat = float(zone_info["lat"])  # type: ignore[arg-type]
        z_lon = float(zone_info["lon"])  # type: ignore[arg-type]
        dist_zone = _haversine_km(lat, lon, z_lat, z_lon)
        zone_areas: List[str] = list(zone_info["areas"])  # type: ignore[arg-type]
        typed_norm_full = _normalize_text(typed_street)
        area_hit = next((a for a in zone_areas if a in typed_norm_full), None)

        # Find closest known Shivamogga zone to detect 577201 vs 577204 mistakes even offline
        closest_pin, closest_dist = min(
            (
                (p, _haversine_km(lat, lon, float(info["lat"]), float(info["lon"])))  # type: ignore[arg-type]
                for p, info in SHIVAMOGGA_PIN_ZONES.items()
            ),
            key=lambda item: item[1],
        )

        if dist_zone > 45.0:
            reasons.append(
                f"GPS pin is about {dist_zone:.0f} km away from Shivamogga PIN {pin}."
            )
            return {
                "serviceable": True,
                "gps_verified": True,
                "region_label": region_label,
                "message": (
                    f"Location mismatch: GPS pin is ~{dist_zone:.0f} km away from PIN {pin}. "
                    "Please check your typed delivery address or move to the delivery point."
                ),
                "match_status": "mismatch",
                "can_confirm": False,
                "pin_match": False,
                "city_match": False,
                "road_area_match": False,
                "similarity_score": 10,
                "map_source": "zone_fallback",
                "map_address": f"GPS ({lat:.5f}, {lon:.5f}) — outside Shivamogga area",
                "map_road": None,
                "map_city": None,
                "map_postal_code": None,
                "match_reasons": reasons,
                "google_maps_url": gmaps_url,
                "google_maps_embed_url": gmaps_embed,
            }

        if dist_zone <= 3.5:
            reasons.append(f"GPS pin is inside the {pin} Shivamogga zone (~{dist_zone:.1f} km from center).")
            pin_match = True
            status_val = "matched" if (area_hit or is_smg_city) else "partial"
            score = 88 if area_hit else 75
        elif closest_pin != pin and closest_dist < 2.2 and dist_zone > closest_dist + 2.0:
            reasons.append(
                f"GPS pin is closer to Shivamogga PIN {closest_pin} ({SHIVAMOGGA_PIN_ZONES[closest_pin]['label']}) "
                f"than typed PIN {pin}."
            )
            pin_match = False
            status_val = "mismatch"
            score = 35
        else:
            reasons.append(f"GPS pin is near Shivamogga (~{dist_zone:.1f} km from PIN {pin}).")
            pin_match = None
            status_val = "partial"
            score = 65

        if area_hit:
            reasons.append(f"Recognized area/road '{area_hit.title()}' for PIN {pin}.")

        return {
            "serviceable": True,
            "gps_verified": True,
            "region_label": region_label,
            "message": (
                f"Address matches Shivamogga zone {pin}. Confirm both on the map to order."
                if status_val == "matched"
                else (
                    f"Possible PIN mismatch: your GPS looks closer to {closest_pin} than typed PIN {pin}. "
                    "Please check your PIN code or update your address."
                    if status_val == "mismatch"
                    else f"GPS is in Shivamogga (~{dist_zone:.1f} km from PIN {pin}). Check the map pin and confirm both."
                )
            ),
            "match_status": status_val,
            "can_confirm": status_val != "mismatch",
            "pin_match": pin_match,
            "city_match": True if is_smg_city else None,
            "road_area_match": True if area_hit else None,
            "similarity_score": score,
            "map_source": "zone_fallback",
            "map_address": f"{SHIVAMOGGA_PIN_ZONES[closest_pin]['label']} (GPS {lat:.5f}, {lon:.5f})",
            "map_road": area_hit.title() if area_hit else None,
            "map_city": "Shivamogga",
            "map_postal_code": closest_pin if closest_dist <= 3.5 else None,
            "match_reasons": reasons,
            "google_maps_url": gmaps_url,
            "google_maps_embed_url": gmaps_embed,
        }

    if is_smg_pin and dist_shivamogga > 60.0:
        reasons.append(f"GPS pin is ~{dist_shivamogga:.0f} km from Shivamogga (PIN {pin}).")
        return {
            "serviceable": True,
            "gps_verified": True,
            "region_label": region_label,
            "message": f"Location mismatch: GPS pin is ~{dist_shivamogga:.0f} km away from Shivamogga PIN {pin}.",
            "match_status": "mismatch",
            "can_confirm": False,
            "pin_match": False,
            "city_match": False,
            "road_area_match": False,
            "similarity_score": 10,
            "map_source": "zone_fallback",
            "map_address": f"GPS ({lat:.5f}, {lon:.5f})",
            "map_road": None,
            "map_city": None,
            "map_postal_code": None,
            "match_reasons": reasons,
            "google_maps_url": gmaps_url,
            "google_maps_embed_url": gmaps_embed,
        }

    reasons.append(f"GPS coordinates verified ({lat:.5f}, {lon:.5f}) for {region_label}.")
    reasons.append("Live street lookup was unavailable; inspect the map pin and confirm both addresses match.")
    return {
        "serviceable": True,
        "gps_verified": True,
        "region_label": region_label,
        "message": f"GPS captured ({region_label}, PIN {pin}). Inspect the Google Map pin and confirm both addresses match.",
        "match_status": "partial",
        "can_confirm": True,
        "pin_match": None,
        "city_match": None,
        "road_area_match": None,
        "similarity_score": 60,
        "map_source": "zone_fallback",
        "map_address": f"GPS ({lat:.5f}, {lon:.5f}) — {region_label}",
        "map_road": None,
        "map_city": typed_city or None,
        "map_postal_code": None,
        "match_reasons": reasons,
        "google_maps_url": gmaps_url,
        "google_maps_embed_url": gmaps_embed,
    }
