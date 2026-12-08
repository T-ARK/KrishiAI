"""Indian state/district catalog and verified district-centroid coordinates."""

import json
from pathlib import Path

DISTRICTS_FILE = Path(__file__).with_name("india_states_districts.json")

_DISTRICT_COORDINATES: dict[tuple[str, str], tuple[float, float]] = {
    ("Andhra Pradesh", "Guntur"): (16.3067, 80.4365),
    ("Andhra Pradesh", "Krishna"): (16.6100, 80.7214),
    ("Andhra Pradesh", "East Godavari"): (17.0005, 81.8040),
    ("Andhra Pradesh", "Anantapur"): (14.6819, 77.6006),
    ("Assam", "Kamrup"): (26.1445, 91.7362),
    ("Assam", "Jorhat"): (26.7509, 94.2037),
    ("Assam", "Dibrugarh"): (27.4728, 94.9120),
    ("Bihar", "Patna"): (25.5941, 85.1376),
    ("Bihar", "Muzaffarpur"): (26.1209, 85.3647),
    ("Bihar", "Gaya"): (24.7914, 85.0002),
    ("Gujarat", "Anand"): (22.5645, 72.9289),
    ("Gujarat", "Rajkot"): (22.3039, 70.8022),
    ("Gujarat", "Surat"): (21.1702, 72.8311),
    ("Gujarat", "Junagadh"): (21.5222, 70.4579),
    ("Haryana", "Karnal"): (29.6857, 76.9905),
    ("Haryana", "Hisar"): (29.1492, 75.7217),
    ("Haryana", "Kurukshetra"): (29.9695, 76.8783),
    ("Karnataka", "Bengaluru Rural"): (13.2846, 77.6078),
    ("Karnataka", "Mysuru"): (12.2958, 76.6394),
    ("Karnataka", "Belagavi"): (15.8497, 74.4977),
    ("Karnataka", "Mandya"): (12.5218, 76.8951),
    ("Kerala", "Wayanad"): (11.6854, 76.1320),
    ("Kerala", "Idukki"): (9.9189, 77.1025),
    ("Kerala", "Palakkad"): (10.7867, 76.6548),
    ("Kerala", "Thrissur"): (10.5276, 76.2144),
    ("Kerala", "Alappuzha"): (9.4981, 76.3388),
    ("Madhya Pradesh", "Indore"): (22.7196, 75.8577),
    ("Madhya Pradesh", "Bhopal"): (23.2599, 77.4126),
    ("Madhya Pradesh", "Jabalpur"): (23.1815, 79.9864),
    ("Madhya Pradesh", "Ujjain"): (23.1765, 75.7885),
    ("Maharashtra", "Nashik"): (19.9975, 73.7898),
    ("Maharashtra", "Pune"): (18.5204, 73.8567),
    ("Maharashtra", "Nagpur"): (21.1458, 79.0882),
    ("Maharashtra", "Kolhapur"): (16.7050, 74.2433),
    ("Odisha", "Cuttack"): (20.4625, 85.8830),
    ("Odisha", "Sambalpur"): (21.4669, 83.9812),
    ("Odisha", "Puri"): (19.8135, 85.8312),
    ("Punjab", "Ludhiana"): (30.9010, 75.8573),
    ("Punjab", "Amritsar"): (31.6340, 74.8723),
    ("Punjab", "Patiala"): (30.3398, 76.3869),
    ("Punjab", "Bathinda"): (30.2110, 74.9455),
    ("Rajasthan", "Jaipur"): (26.9124, 75.7873),
    ("Rajasthan", "Sri Ganganagar"): (29.9038, 73.8772),
    ("Rajasthan", "Kota"): (25.2138, 75.8648),
    ("Tamil Nadu", "Coimbatore"): (11.0168, 76.9558),
    ("Tamil Nadu", "Thanjavur"): (10.7870, 79.1378),
    ("Tamil Nadu", "Madurai"): (9.9252, 78.1198),
    ("Tamil Nadu", "Erode"): (11.3410, 77.7172),
    ("Telangana", "Warangal"): (17.9689, 79.5941),
    ("Telangana", "Nizamabad"): (18.6725, 78.0941),
    ("Telangana", "Khammam"): (17.2473, 80.1514),
    ("Uttar Pradesh", "Lucknow"): (26.8467, 80.9462),
    ("Uttar Pradesh", "Meerut"): (28.9845, 77.7064),
    ("Uttar Pradesh", "Varanasi"): (25.3176, 82.9739),
    ("Uttar Pradesh", "Agra"): (27.1767, 78.0081),
    ("West Bengal", "Bardhaman"): (23.2324, 87.8615),
    ("West Bengal", "Nadia"): (23.4710, 88.5565),
    ("West Bengal", "Hooghly"): (22.9012, 88.3899),
}

with DISTRICTS_FILE.open(encoding="utf-8") as file:
    _district_catalog = json.load(file)

INDIAN_STATES_DISTRICTS: dict[str, list[dict[str, float | str]]] = {
    entry["state"]: [
        {
            "name": district,
            **(
                {"lat": _DISTRICT_COORDINATES[(entry["state"], district)][0],
                 "lon": _DISTRICT_COORDINATES[(entry["state"], district)][1]}
                if (entry["state"], district) in _DISTRICT_COORDINATES
                else {}
            ),
        }
        for district in entry["districts"]
    ]
    for entry in _district_catalog
}


def lookup_district_coords(state: str, district: str) -> tuple[float, float] | None:
    """Return coordinates only for an exact, locally verified state/district pair."""
    state_key = state.strip().casefold()
    district_key = district.strip().casefold()
    for state_name, districts in INDIAN_STATES_DISTRICTS.items():
        if state_name.casefold() != state_key:
            continue
        for item in districts:
            if str(item["name"]).casefold() == district_key and "lat" in item and "lon" in item:
                return float(item["lat"]), float(item["lon"])
    return None
