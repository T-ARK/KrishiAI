"""Complete reference for all 28 Indian States + 8 Union Territories (779 districts) & geo-coordinates."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings

STATE_DEFAULT_COORDS: dict[str, tuple[float, float]] = {
    "Andaman and Nicobar Islands": (11.6234, 92.7265),
    "Andhra Pradesh": (16.3067, 80.4365),
    "Arunachal Pradesh": (27.0844, 93.6053),
    "Assam": (26.1445, 91.7362),
    "Bihar": (25.5941, 85.1376),
    "Chandigarh": (30.7333, 76.7794),
    "Chhattisgarh": (21.2514, 81.6296),
    "Dadra and Nagar Haveli and Daman and Diu": (20.3974, 72.8328),
    "Delhi": (28.6139, 77.2090),
    "Goa": (15.4909, 73.8278),
    "Gujarat": (22.5645, 72.9289),
    "Haryana": (29.6857, 76.9905),
    "Himachal Pradesh": (31.1048, 77.1734),
    "Jammu and Kashmir": (34.0837, 74.7973),
    "Jharkhand": (23.3441, 85.3096),
    "Karnataka": (13.2846, 77.6078),
    "Kerala": (11.6854, 76.1320),
    "Ladakh": (34.1526, 77.5771),
    "Lakshadweep": (10.5667, 72.6417),
    "Madhya Pradesh": (22.7196, 75.8577),
    "Maharashtra": (19.9975, 73.7898),
    "Manipur": (24.8170, 93.9368),
    "Meghalaya": (25.5788, 91.8933),
    "Mizoram": (23.7271, 92.7176),
    "Nagaland": (25.6751, 94.1086),
    "Odisha": (20.4625, 85.8830),
    "Puducherry": (11.9416, 79.8083),
    "Punjab": (30.9010, 75.8573),
    "Rajasthan": (26.9124, 75.7873),
    "Sikkim": (27.3389, 88.6065),
    "Tamil Nadu": (11.0168, 76.9558),
    "Telangana": (17.9689, 79.5941),
    "Tripura": (23.8315, 91.2868),
    "Uttar Pradesh": (26.8467, 80.9462),
    "Uttarakhand": (30.3165, 78.0322),
    "West Bengal": (23.2324, 87.8615),
}

MAJOR_DISTRICT_COORDS: dict[tuple[str, str], tuple[float, float]] = {
    ("andhra pradesh", "guntur"): (16.3067, 80.4365),
    ("andhra pradesh", "krishna"): (16.6100, 80.7214),
    ("andhra pradesh", "east godavari"): (17.0005, 81.8040),
    ("andhra pradesh", "anantapur"): (14.6819, 77.6006),
    ("assam", "kamrup"): (26.1445, 91.7362),
    ("assam", "jorhat"): (26.7509, 94.2037),
    ("assam", "dibrugarh"): (27.4728, 94.9120),
    ("bihar", "patna"): (25.5941, 85.1376),
    ("bihar", "muzaffarpur"): (26.1209, 85.3647),
    ("bihar", "gaya"): (24.7914, 85.0002),
    ("gujarat", "anand"): (22.5645, 72.9289),
    ("gujarat", "rajkot"): (22.3039, 70.8022),
    ("gujarat", "surat"): (21.1702, 72.8311),
    ("gujarat", "junagadh"): (21.5222, 70.4579),
    ("haryana", "karnal"): (29.6857, 76.9905),
    ("haryana", "hisar"): (29.1492, 75.7217),
    ("haryana", "kurukshetra"): (29.9695, 76.8783),
    ("karnataka", "mysuru"): (12.2958, 76.6394),
    ("karnataka", "mandya"): (12.5218, 76.8951),
    ("kerala", "wayanad"): (11.6854, 76.1320),
    ("kerala", "idukki"): (9.9189, 77.1025),
    ("kerala", "palakkad"): (10.7867, 76.6548),
    ("kerala", "thrissur"): (10.5276, 76.2144),
    ("kerala", "alappuzha"): (9.4981, 76.3388),
    ("madhya pradesh", "indore"): (22.7196, 75.8577),
    ("madhya pradesh", "bhopal"): (23.2599, 77.4126),
    ("madhya pradesh", "jabalpur"): (23.1815, 79.9864),
    ("madhya pradesh", "ujjain"): (23.1765, 75.7885),
    ("maharashtra", "nashik"): (19.9975, 73.7898),
    ("maharashtra", "pune"): (18.5204, 73.8567),
    ("maharashtra", "nagpur"): (21.1458, 79.0882),
    ("maharashtra", "kolhapur"): (16.7050, 74.2433),
    ("odisha", "cuttack"): (20.4625, 85.8830),
    ("odisha", "sambalpur"): (21.4669, 83.9812),
    ("odisha", "puri"): (19.8135, 85.8312),
    ("punjab", "ludhiana"): (30.9010, 75.8573),
    ("punjab", "amritsar"): (31.6340, 74.8723),
    ("punjab", "patiala"): (30.3398, 76.3869),
    ("punjab", "bathinda"): (30.2110, 74.9455),
    ("rajasthan", "jaipur"): (26.9124, 75.7873),
    ("rajasthan", "sri ganganagar"): (29.9038, 73.8772),
    ("rajasthan", "kota"): (25.2138, 75.8648),
    ("tamil nadu", "coimbatore"): (11.0168, 76.9558),
    ("tamil nadu", "thanjavur"): (10.7870, 79.1378),
    ("tamil nadu", "madurai"): (9.9252, 78.1198),
    ("tamil nadu", "erode"): (11.3410, 77.7172),
    ("telangana", "warangal"): (17.9689, 79.5941),
    ("telangana", "nizamabad"): (18.6725, 78.0941),
    ("telangana", "khammam"): (17.2473, 80.1514),
    ("uttar pradesh", "lucknow"): (26.8467, 80.9462),
    ("uttar pradesh", "meerut"): (28.9845, 77.7064),
    ("uttar pradesh", "varanasi"): (25.3176, 82.9739),
    ("uttar pradesh", "agra"): (27.1767, 78.0081),
    ("west bengal", "nadia"): (23.4710, 88.5565),
    ("west bengal", "hooghly"): (22.9012, 88.3899),
}


@lru_cache(maxsize=1)
def _load_states_districts_map() -> dict[str, list[str]]:
    settings = get_settings()
    candidates = [
        settings.locales_dir / "indian_states_districts.json",
        Path(__file__).resolve().parent.parent.parent.parent / "locales" / "indian_states_districts.json",
    ]
    for path in candidates:
        if path.exists():
            raw: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw:
                return raw
    return {st: [d] for st in sorted(STATE_DEFAULT_COORDS)}


def get_all_states_districts() -> dict[str, list[dict[str, Any]]]:
    mapping = _load_states_districts_map()
    result: dict[str, list[dict[str, Any]]] = {}
    for st, districts in mapping.items():
        st_coord = STATE_DEFAULT_COORDS.get(st, (22.5937, 78.9629))
        st_lower = st.lower()
        entries = []
        for dist in districts:
            lat, lon = MAJOR_DISTRICT_COORDS.get((st_lower, dist.lower()), st_coord)
            entries.append({"name": dist, "lat": lat, "lon": lon})
        result[st] = entries
    return result


INDIAN_STATES_DISTRICTS: dict[str, list[dict[str, Any]]] = get_all_states_districts()


def lookup_district_coords(state: str, district: str) -> tuple[float, float] | None:
    """Return known coordinates strictly when the district belongs to the specified state."""
    state_key = state.strip().lower()
    dist_key = district.strip().lower()
    coords = MAJOR_DISTRICT_COORDS.get((state_key, dist_key))
    if coords:
        return coords
    mapping = _load_states_districts_map()
    for st, districts in mapping.items():
        if st.lower() == state_key:
            for d in districts:
                if d.lower() == dist_key:
                    return MAJOR_DISTRICT_COORDS.get((state_key, dist_key))
    return None
