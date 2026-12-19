"""
Threat Detector
===============
Loads the trained ML model and classifies network connections.

YOUR TASKS:
1. Implement load_model() to load the saved joblib model
2. Implement classify() to predict on a batch of connections
3. Implement get_threat_level() to categorize the severity
"""

import joblib
import numpy as np
from pathlib import Path

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / 'phase-3-ai-ml-model' / 'models' / 'best_random_forest.joblib'
)


def load_model(model_path=None):
    """Load the trained model from disk."""
    path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
    if not path.exists():
        raise FileNotFoundError(f"Model not found at {path}. Run Phase 3 (train_models.py) first.")

    model = joblib.load(path)
    print(f"Loaded {type(model).__name__} from {path.name}")
    if hasattr(model, 'n_estimators'):
        print(f"  trees: {model.n_estimators}, max_depth: {model.max_depth}")
    return model

def classify(model, X_batch):
    """Return (predictions 0/1, attack probabilities) for a batch."""
    # Make sure the columns are in the same order the model was trained on
    if hasattr(model, 'feature_names_in_') and hasattr(X_batch, 'columns'):
        X_batch = X_batch[list(model.feature_names_in_)]

    predictions = model.predict(X_batch)
    probabilities = model.predict_proba(X_batch)[:, 1]
    return predictions, probabilities

def get_threat_level(probability):
    """Map an attack probability to a severity level."""
    if probability < 0.3:
        return "LOW"
    if probability < 0.6:
        return "MEDIUM"
    if probability < 0.85:
        return "HIGH"
    return "CRITICAL"

if __name__ == '__main__':
    print("Loading model...")
    model = load_model()
    print(f"Model type: {type(model).__name__}")
    print("Detector ready.")
