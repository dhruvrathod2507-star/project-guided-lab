"""
Network Traffic Simulator
=========================
Streams network connections in small batches to simulate real-time traffic
arriving at the detector.

Design decision: the starter code streamed Phase 1's training Parquet file, but
the model has already learned from most of that data, so the detection rate
would look unrealistically high. Instead we stream KDDTest+ (never seen in
training) and transform it with the encoders and scaler saved in Phase 1.
We only call transform, never fit, so the test data is encoded exactly like
the training data.

BACKGROUND - Python generators:
    A generator uses 'yield' instead of 'return'. It hands you one value,
    pauses, and resumes where it left off when you ask for the next one.
    This lets you process huge datasets piece by piece without loading
    everything into memory at once.

        def count_up(n):
            for i in range(n):
                yield i

        gen = count_up(3)
        print(next(gen))  # 0
        print(next(gen))  # 1
"""

import contextlib
import io
import sys
import time
from pathlib import Path

import joblib
import pandas as pd

PHASE1_DIR = Path(__file__).resolve().parent.parent.parent / 'phase-1-data-engineering'
LABEL_COLUMNS = ['label', 'attack_category', 'is_attack']

# Reuse the Phase 1 code so the test data is cleaned and engineered identically
sys.path.insert(0, str(PHASE1_DIR / 'src'))
from ingest import load_data
from clean import clean_data
from features import (CATEGORICAL_COLUMNS, NUMERIC_COLUMNS,
                      DERIVED_COLUMNS, create_derived_features)


def load_test_data():
    """
    Load KDDTest+ and transform it with the encoders/scaler saved in Phase 1.

    Returns:
        tuple: (X features DataFrame, y true labels Series, full DataFrame)
    """
    raw_path = PHASE1_DIR / 'data' / 'raw' / 'KDDTest+.txt'
    features_dir = PHASE1_DIR / 'data' / 'features'
    encoders = joblib.load(features_dir / 'label_encoders.joblib')
    scaler = joblib.load(features_dir / 'scaler.joblib')

    # Phase 1 functions print a lot; keep the monitor's console clean
    with contextlib.redirect_stdout(io.StringIO()):
        df = clean_data(load_data(str(raw_path)))

        for col in CATEGORICAL_COLUMNS:
            known = {name: code for code, name in enumerate(encoders[col].classes_)}
            df[col] = df[col].map(known).fillna(-1).astype(int)

        df = create_derived_features(df)

        columns = [c for c in NUMERIC_COLUMNS + DERIVED_COLUMNS if c in df.columns]
        df[columns] = scaler.transform(df[columns])

    # Shuffle (fixed seed) so any slice of the stream is a realistic mix
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    X = df.drop(columns=LABEL_COLUMNS)
    y = df['is_attack']

    print(f"Loaded {X.shape[0]} connections, {X.shape[1]} features")
    print(f"Attack share: {y.mean():.1%}")
    return X, y, df


def stream_connections(X, y, batch_size=10, delay=1.0, verbose=False):
    """
    Generator that yields batches of connections, simulating real-time traffic.

    Yields:
        tuple: (X_batch DataFrame, y_batch Series, batch_number int)
    """
    total_batches = (len(X) + batch_size - 1) // batch_size

    for batch_number in range(1, total_batches + 1):
        start = (batch_number - 1) * batch_size
        yield X.iloc[start:start + batch_size], y.iloc[start:start + batch_size], batch_number

        if verbose and batch_number % 10 == 0:
            print(f"  ... {batch_number}/{total_batches} batches streamed")
        if delay > 0 and batch_number < total_batches:
            time.sleep(delay)


if __name__ == '__main__':
    print("Loading test data from Phase 1...")
    X, y, df = load_test_data()
    print("\nStreaming first 5 batches:")
    for X_batch, y_batch, batch_num in stream_connections(X, y, batch_size=10, delay=0.5):
        threats = y_batch.sum()
        print(f"  Batch {batch_num}: {len(X_batch)} connections, {threats} threats")
        if batch_num >= 5:
            break