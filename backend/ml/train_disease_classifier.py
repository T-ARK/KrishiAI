"""Train and persist a calibrated Scikit-learn classifier over OpenCV leaf visual features."""

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

MODEL_PATH = Path(__file__).resolve().parent / "leaf_pathology_clf.joblib"

LABELS = [
    "healthy_foliage",
    "chlorosis_nutrient_or_viral_stress",
    "necrotic_leaf_spot_or_blight",
    "powdery_or_downy_fungal_coating",
    "moisture_or_pest_wilting_stress",
]


def _build_synthetic_calibration_dataset(seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Generate deterministic feature prototypes in [green_pct, yellow_pct, brown_pct, white_pct, edge_density, spot_count_norm]."""
    rng = np.random.default_rng(seed)
    samples_x = []
    samples_y = []

    prototypes = {
        0: ([0.72, 0.05, 0.03, 0.02, 0.12, 0.05], [0.10, 0.03, 0.02, 0.02, 0.05, 0.04]),
        1: ([0.34, 0.45, 0.06, 0.03, 0.14, 0.12], [0.10, 0.11, 0.04, 0.02, 0.05, 0.08]),
        2: ([0.38, 0.16, 0.30, 0.03, 0.32, 0.62], [0.10, 0.07, 0.09, 0.02, 0.08, 0.18]),
        3: ([0.42, 0.14, 0.07, 0.28, 0.22, 0.35], [0.10, 0.07, 0.04, 0.09, 0.06, 0.15]),
        4: ([0.26, 0.25, 0.22, 0.05, 0.28, 0.26], [0.09, 0.08, 0.08, 0.03, 0.07, 0.12]),
    }

    for label_idx, (means, stds) in prototypes.items():
        for _ in range(180):
            vec = rng.normal(loc=means, scale=stds)
            vec = np.clip(vec, 0.0, 1.0)
            samples_x.append(vec)
            samples_y.append(label_idx)

    return np.asarray(samples_x, dtype=np.float32), np.asarray(samples_y, dtype=np.int64)


def train_and_save(output_path: Path = MODEL_PATH) -> Path:
    X, y = _build_synthetic_calibration_dataset()
    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=120,
                    max_depth=7,
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(X, y)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "labels": LABELS}, output_path)
    return output_path


def load_or_train_model():
    if not MODEL_PATH.exists():
        train_and_save(MODEL_PATH)
    return joblib.load(MODEL_PATH)


if __name__ == "__main__":
    saved = train_and_save()
    print(f"Saved calibrated plant visual feature classifier to {saved}")
