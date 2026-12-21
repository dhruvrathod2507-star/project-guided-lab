"""
Data Loader for the Dashboard
=============================
Loads data, model and logs from the earlier phases. All paths are built from
this file's location, so `streamlit run app.py` works from any directory.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _THIS_DIR.parent.parent

PHASE1_PROCESSED = _PROJECT_ROOT / 'phase-1-data-engineering' / 'data' / 'processed'
PHASE1_FEATURES = _PROJECT_ROOT / 'phase-1-data-engineering' / 'data' / 'features'
PHASE3_MODELS = _PROJECT_ROOT / 'phase-3-ai-ml-model' / 'models'
PHASE3_RESULTS = _PROJECT_ROOT / 'phase-3-ai-ml-model' / 'results'
PHASE4_LOGS = _PROJECT_ROOT / 'phase-4-realtime-detection' / 'logs'
PHASE4_SRC = _PROJECT_ROOT / 'phase-4-realtime-detection' / 'src'

# Reuse the Phase 4 code: the simulator loads KDDTest+ with the encoders and
# scaler saved in Phase 1, and the detector scores batches and rates threats.
if str(PHASE4_SRC) not in sys.path:
    sys.path.insert(0, str(PHASE4_SRC))
import simulator
import detector

classify = detector.classify
get_threat_level = detector.get_threat_level

_BATCH_RE = re.compile(r'\[Batch (\d+)\] Processed (\d+) connections \| Threats: (\d+) \| Normal: (\d+)')


# ---------------------------------------------------------------- Phase 1 data

@st.cache_data
def load_processed_data():
    """Cleaned training data (human-readable categories)."""
    csv_path = PHASE1_PROCESSED / 'train_clean.csv'
    parquet_path = PHASE1_FEATURES / 'train_features.parquet'
    if csv_path.exists():
        return pd.read_csv(csv_path)
    if parquet_path.exists():
        return pd.read_parquet(parquet_path)
    raise FileNotFoundError("No Phase 1 data found. Run python src\\pipeline.py in phase-1 first.")


def get_database_connection():
    """Connection to the SQLite database from Phase 1."""
    path = PHASE1_PROCESSED / 'network_traffic.db'
    if not path.exists():
        raise FileNotFoundError(f"Database not found at {path}. Run the Phase 1 pipeline first.")
    return sqlite3.connect(path)


@st.cache_data
def run_query(sql):
    """Run a SELECT query against the Phase 1 database."""
    conn = get_database_connection()
    try:
        return pd.read_sql(sql, conn)
    finally:
        conn.close()


# ------------------------------------------------------------- Phase 4 logs

@st.cache_data(ttl=10)
def load_detection_logs():
    """Alerts from logs/alerts.log (JSON Lines). Adds a 'run' number: alert_id restarts at 1 each run."""
    path = PHASE4_LOGS / 'alerts.log'
    if not path.exists():
        return pd.DataFrame()

    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    alerts = pd.DataFrame(rows)
    if alerts.empty:
        return alerts
    alerts['timestamp'] = pd.to_datetime(alerts['timestamp'])
    alerts['run'] = (alerts['alert_id'] == 1).cumsum()
    return alerts


@st.cache_data(ttl=10)
def load_batch_summaries():
    """Per-batch totals from logs/detections.log. Adds a 'run' number (a new run starts at batch 1)."""
    path = PHASE4_LOGS / 'detections.log'
    if not path.exists():
        return pd.DataFrame()

    rows = []
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        match = _BATCH_RE.search(line)
        if match:
            batch, processed, threats, normal = (int(v) for v in match.groups())
            rows.append({'batch': batch, 'processed': processed, 'threats': threats, 'normal': normal})

    batches = pd.DataFrame(rows)
    if not batches.empty:
        batches['run'] = (batches['batch'] == 1).cumsum()
    return batches


def latest_run(df):
    """Keep only the most recent monitor run."""
    if df is None or df.empty or 'run' not in df.columns:
        return df
    return df[df['run'] == df['run'].max()]


# --------------------------------------------------------------- Phase 3

@st.cache_resource
def load_model():
    """The trained Random Forest from Phase 3."""
    path = PHASE3_MODELS / 'best_random_forest.joblib'
    if not path.exists():
        raise FileNotFoundError(f"Model not found at {path}. Run train_models.py in phase-3 first.")
    model = joblib.load(path)
    model.n_jobs = 1   # tiny batches predict faster without a thread pool
    return model


def load_model_results():
    """Phase 3 comparison table (random-split scores)."""
    path = PHASE3_RESULTS / 'model_comparison.csv'
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, index_col=0)


# ----------------------------------------------- KDDTest+ scoring (Phases 1, 3, 4)

@st.cache_data
def load_test_set():
    """KDDTest+ transformed with the saved Phase 1 encoders and scaler."""
    X, y, full_df = simulator.load_test_data()
    return X, full_df


@st.cache_data
def get_test_predictions():
    """Attack probability for every KDDTest+ connection."""
    model = load_model()
    X, full_df = load_test_set()
    _, probabilities = classify(model, X)
    preds = full_df[['label', 'attack_category', 'is_attack']].copy()
    preds['probability'] = probabilities
    return preds


def evaluate_at_threshold(preds, threshold):
    """Confusion matrix and headline metrics at an alert threshold."""
    flagged = (preds['probability'] >= threshold).to_numpy()
    truth = (preds['is_attack'] == 1).to_numpy()
    tp = int((flagged & truth).sum())
    fp = int((flagged & ~truth).sum())
    fn = int((~flagged & truth).sum())
    tn = int((~flagged & ~truth).sum())
    total = tp + fp + fn + tn
    return {
        'threshold': threshold, 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
        'accuracy': (tp + tn) / total if total else 0.0,
        'attack_recall': tp / (tp + fn) if (tp + fn) else 0.0,
        'precision': tp / (tp + fp) if (tp + fp) else 0.0,
        'false_alarm_rate': fp / (fp + tn) if (fp + tn) else 0.0,
    }


def recall_by_category(preds, threshold):
    """How many attacks of each category are detected at a threshold."""
    attacks = preds[preds['is_attack'] == 1].copy()
    attacks['detected'] = attacks['probability'] >= threshold
    table = attacks.groupby('attack_category')['detected'].agg(total='count', detected='sum')
    table['recall_%'] = (100 * table['detected'] / table['total']).round(1)
    return table.reindex(['DoS', 'Probe', 'R2L', 'U2R']).dropna()


# ------------------------------------------------------------ shared UI helpers

def render_sidebar_status():
    """System status and latest-run stats, shown in every page's sidebar."""
    checks = {
        'Training data (Phase 1)': (PHASE1_PROCESSED / 'train_clean.csv').exists(),
        'SQLite database (Phase 1)': (PHASE1_PROCESSED / 'network_traffic.db').exists(),
        'Trained model (Phase 3)': (PHASE3_MODELS / 'best_random_forest.joblib').exists(),
        'Alert log (Phase 4)': (PHASE4_LOGS / 'alerts.log').exists(),
    }
    st.sidebar.header("System status")
    for label, ok in checks.items():
        st.sidebar.write(f"{'✅' if ok else '❌'} {label}")

    st.sidebar.header("Latest monitor run")
    alerts = latest_run(load_detection_logs())
    if alerts is None or alerts.empty:
        st.sidebar.caption("No alerts logged yet.")
    else:
        st.sidebar.metric("Alerts", f"{len(alerts):,}")
        st.sidebar.metric("CRITICAL", f"{int((alerts['threat_level'] == 'CRITICAL').sum()):,}")


def build_report_data(threshold=0.30):
    """Collect the statistics that the report generator needs."""
    df = load_processed_data()
    alerts = latest_run(load_detection_logs())
    batches = latest_run(load_batch_summaries())
    preds = get_test_predictions()
    model = load_model()

    has_alerts = alerts is not None and not alerts.empty
    has_batches = batches is not None and not batches.empty

    return {
        'dataset': {
            'records': len(df),
            'attack_records': int((df['is_attack'] == 1).sum()),
            'category_counts': df['attack_category'].value_counts().to_dict(),
        },
        'monitor': {
            'connections': int(batches['processed'].sum()) if has_batches else 0,
            'alerts': len(alerts) if has_alerts else 0,
            'by_level': alerts['threat_level'].value_counts().to_dict() if has_alerts else {},
        },
        'model': {
            'name': type(model).__name__,
            'trees': getattr(model, 'n_estimators', None),
            'threshold': threshold,
            'result': evaluate_at_threshold(preds, threshold),
            'recall_by_category': recall_by_category(preds, threshold).to_dict(orient='index'),
        },
        'phase3_results': load_model_results().to_dict(orient='index'),
    }