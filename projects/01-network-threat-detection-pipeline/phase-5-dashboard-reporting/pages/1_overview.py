"""Overview: latest monitor run, training data breakdown, model performance."""

import sys
from pathlib import Path

import streamlit as st

_UTILS_DIR = str(Path(__file__).resolve().parent.parent / 'utils')
if _UTILS_DIR not in sys.path:
    sys.path.insert(0, _UTILS_DIR)

from data_loader import (evaluate_at_threshold, get_test_predictions, latest_run,
                         load_batch_summaries, load_detection_logs, load_model_results,
                         render_sidebar_status, run_query)

st.set_page_config(page_title="Overview", page_icon="📊", layout="wide")
st.header("Threat Overview")
render_sidebar_status()

LEVELS = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

# ---- Latest monitor run (Phase 4 logs) ----
st.subheader("Latest monitor run")
alerts = latest_run(load_detection_logs())
batches = latest_run(load_batch_summaries())

if alerts is None or alerts.empty:
    st.info("No alerts logged yet. Run `python src\\monitor.py` in the phase-4 folder, then refresh.")
else:
    processed = int(batches['processed'].sum()) if not batches.empty else 0
    by_level = alerts['threat_level'].value_counts().reindex(LEVELS).fillna(0).astype(int)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Connections analyzed", f"{processed:,}")
    c2.metric("Alerts raised", f"{len(alerts):,}")
    c3.metric("CRITICAL alerts", f"{by_level['CRITICAL']:,}")
    c4.metric("Share of traffic flagged", f"{len(alerts) / processed:.1%}" if processed else "n/a")

    left, right = st.columns(2)
    with left:
        st.caption("Threats flagged per batch")
        if not batches.empty:
            st.line_chart(batches.set_index('batch')['threats'])
    with right:
        st.caption("Alerts by threat level")
        st.bar_chart(by_level)

    st.subheader("Recent alerts")
    chosen = st.multiselect("Threat levels to show", LEVELS, default=['MEDIUM', 'HIGH', 'CRITICAL'])
    recent = (alerts[alerts['threat_level'].isin(chosen)]
              .sort_values('alert_id', ascending=False)
              .head(20)[['timestamp', 'alert_id', 'threat_level', 'probability',
                         'batch_number', 'connection_index']])
    st.dataframe(recent, hide_index=True)

# ---- Training data (Phase 1 SQLite database) ----
st.subheader("Training dataset (from the Phase 1 SQLite database)")
counts = run_query("""
    SELECT attack_category, COUNT(*) AS records
    FROM network_traffic
    GROUP BY attack_category
    ORDER BY records DESC
""")
total = int(counts['records'].sum())
attacks = int(counts.loc[counts['attack_category'] != 'Normal', 'records'].sum())

d1, d2, d3 = st.columns(3)
d1.metric("Total records", f"{total:,}")
d2.metric("Attack records", f"{attacks:,}")
d3.metric("Attack share", f"{attacks / total:.1%}")
st.bar_chart(counts.set_index('attack_category'))
st.caption("U2R is under 0.1% of the data, which is why rare attacks are hard to detect.")

# ---- Model performance (Phase 3) ----
st.subheader("Model performance")
results = load_model_results()
with st.spinner("Scoring the model on KDDTest+ (slow only the first time)..."):
    preds = get_test_predictions()
test = evaluate_at_threshold(preds, 0.30)

m1, m2, m3 = st.columns(3)
if 'Random Forest' in results.index:
    m1.metric("Accuracy, random split", f"{results.loc['Random Forest', 'accuracy']:.1%}")
m2.metric("Accuracy on KDDTest+", f"{test['accuracy']:.1%}")
m3.metric("Attack recall on KDDTest+ (threshold 0.3)", f"{test['attack_recall']:.1%}")
st.caption("The random split is the easy test. KDDTest+ contains attack types never seen "
           "in training, so it is the realistic one.")