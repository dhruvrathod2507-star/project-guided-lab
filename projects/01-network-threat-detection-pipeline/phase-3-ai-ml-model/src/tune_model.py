"""
Step 6: faster hyperparameter search for the Random Forest.
Compares baseline vs tuned model on the random-split test set AND on KDDTest+.
"""
import os
import time

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import recall_score
from sklearn.model_selection import RandomizedSearchCV

from train_models import prepare_data, MODELS_DIR
from evaluate_on_test import PHASE1, load_data, clean_data, prepare_test_features

HERE = os.path.dirname(os.path.abspath(__file__))


def score(model, X, y):
    pred = model.predict(X)
    return {
        'accuracy': round(float((pred == y).mean()), 4),
        'attack_recall': round(float(recall_score(y, pred)), 4),
        'false_alarms': int(((pred == 1) & (y == 0)).sum()),
    }


def main():
    # Random-split data (same split as train_models.py)
    df = pd.read_parquet(os.path.join(PHASE1, 'data', 'features', 'train_features.parquet'))
    X_train, X_test, y_train, y_test = prepare_data(df)

    # KDDTest+ (transformed with the saved Phase 1 encoders and scaler)
    cleaned = clean_data(load_data(os.path.join(PHASE1, 'data', 'raw', 'KDDTest+.txt')))
    kdd = prepare_test_features(cleaned)

    baseline = joblib.load(os.path.join(MODELS_DIR, 'best_random_forest.joblib'))
    X_kdd = kdd[list(baseline.feature_names_in_)]
    y_kdd = kdd['is_attack'].to_numpy()

    param_distributions = {
        'n_estimators': [100, 200, 300],
        'max_depth': [15, 25, None],
        'min_samples_split': [2, 5, 10],
        'class_weight': [None, 'balanced'],
    }

    search = RandomizedSearchCV(
        RandomForestClassifier(random_state=42, n_jobs=-1),
        param_distributions,
        n_iter=10, cv=3, scoring='f1', random_state=42, verbose=1,
    )

    print("\nSearching (10 settings x 3 folds = 30 fits)...")
    start = time.time()
    search.fit(X_train, y_train)
    print(f"Search finished in {time.time() - start:.0f}s")
    print(f"Best parameters: {search.best_params_}")
    print(f"Best cross-validation F1: {search.best_score_:.4f}")

    tuned = search.best_estimator_
    joblib.dump(tuned, os.path.join(MODELS_DIR, 'tuned_random_forest.joblib'))

    table = pd.DataFrame({
        'baseline | random split': score(baseline, X_test, y_test.to_numpy()),
        'tuned    | random split': score(tuned, X_test, y_test.to_numpy()),
        'baseline | KDDTest+': score(baseline, X_kdd, y_kdd),
        'tuned    | KDDTest+': score(tuned, X_kdd, y_kdd),
    }).T
    print("\n" + table.to_string())


if __name__ == '__main__':
    main()