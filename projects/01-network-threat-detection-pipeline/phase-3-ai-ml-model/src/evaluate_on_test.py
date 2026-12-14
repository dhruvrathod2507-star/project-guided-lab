"""
Evaluate the saved Random Forest on KDDTest+ (includes attack types never seen in training).
Uses the encoders and scaler saved in Phase 1: transform only, never refit.
"""
import os
import sys

import joblib
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PHASE1 = os.path.abspath(os.path.join(HERE, '..', '..', 'phase-1-data-engineering'))
sys.path.insert(0, os.path.join(PHASE1, 'src'))

from ingest import load_data
from clean import clean_data
from features import (CATEGORICAL_COLUMNS, NUMERIC_COLUMNS,
                      DERIVED_COLUMNS, create_derived_features)

MODEL_PATH = os.path.join(HERE, '..', 'models', 'best_random_forest.joblib')


def prepare_test_features(df):
    """Apply the same transformations as Phase 1, using the saved encoders and scaler."""
    encoders = joblib.load(os.path.join(PHASE1, 'data', 'features', 'label_encoders.joblib'))
    scaler = joblib.load(os.path.join(PHASE1, 'data', 'features', 'scaler.joblib'))
    df = df.copy()

    for col in CATEGORICAL_COLUMNS:
        known = {name: code for code, name in enumerate(encoders[col].classes_)}
        codes = df[col].map(known)
        unseen = int(codes.isna().sum())
        if unseen:
            print(f"{col}: {unseen} rows have a value not seen in training (encoded as -1)")
        df[col] = codes.fillna(-1).astype(int)

    df = create_derived_features(df)

    columns = [c for c in NUMERIC_COLUMNS + DERIVED_COLUMNS if c in df.columns]
    df[columns] = scaler.transform(df[columns])
    return df


def main():
    print("Loading and cleaning KDDTest+ ...")
    raw = load_data(os.path.join(PHASE1, 'data', 'raw', 'KDDTest+.txt'))
    cleaned = clean_data(raw)
    test_features = prepare_test_features(cleaned)

    model = joblib.load(MODEL_PATH)
    X = test_features[list(model.feature_names_in_)]
    y_true = test_features['is_attack']
    y_pred = model.predict(X)

    print("\n=== Random Forest on KDDTest+ (unseen attack types included) ===")
    print(classification_report(y_true, y_pred, target_names=['Normal', 'Attack'], digits=4))
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    print(f"True negatives: {tn} | False positives (false alarms): {fp}")
    print(f"False negatives (MISSED attacks): {fn} | True positives: {tp}")

    results = cleaned[['label', 'attack_category', 'is_attack']].copy()
    results['detected'] = (y_pred == 1).astype(int)
    attacks = results[results['is_attack'] == 1].copy()

    train_csv = os.path.join(PHASE1, 'data', 'processed', 'train_clean.csv')
    train_labels = set(pd.read_csv(train_csv, usecols=['label'])['label'])
    attacks['seen_in_training'] = attacks['label'].isin(train_labels)

    def summarize(group_column):
        table = attacks.groupby(group_column)['detected'].agg(total='count', detected='sum')
        table['recall_%'] = (100 * table['detected'] / table['total']).round(1)
        return table

    print("\nDetection by category:")
    print(summarize('attack_category').to_string())

    print("\nAttack types seen in training (True) vs never seen (False):")
    print(summarize('seen_in_training').to_string())

    by_type = summarize('label')
    train_counts = pd.read_csv(train_csv, usecols=['label'])['label'].value_counts()
    by_type['train_rows'] = [int(train_counts.get(t, 0)) for t in by_type.index]
    print("\nWorst-detected attack types (at least 10 rows):")
    print(by_type[by_type['total'] >= 10].sort_values('recall_%').head(10).to_string())

    proba = model.predict_proba(X)[:, 1]
    y = y_true.to_numpy()
    print("\nThreshold experiment (lower threshold = flag more traffic as attack):")
    print("threshold  attack_recall  false_alarms  accuracy")
    for t in [0.5, 0.4, 0.3, 0.2, 0.1, 0.05]:
        pred = (proba >= t).astype(int)
        recall = (pred[y == 1] == 1).mean()
        false_alarms = int(((pred == 1) & (y == 0)).sum())
        accuracy = (pred == y).mean()
        print(f"{t:>9}  {recall:>13.3f}  {false_alarms:>12}  {accuracy:.3f}")


if __name__ == '__main__':
    main()