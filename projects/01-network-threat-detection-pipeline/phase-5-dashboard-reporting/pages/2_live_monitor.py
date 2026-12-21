"""Live monitor: replay KDDTest+ batch by batch through the trained model."""

import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

_UTILS_DIR = str(Path(__file__).resolve().parent.parent / 'utils')
if _UTILS_DIR not in sys.path:
    sys.path.insert(0, _UTILS_DIR)

from data_loader import (classify, get_threat_level, load_model, load_test_set,
                         render_sidebar_status)

st.set_page_config(page_title="Live Monitor", page_icon="📡", layout="wide")
st.header("Live Threat Monitor")
render_sidebar_status()
st.caption("Replays the KDDTest+ benchmark through the trained model. "
           "This is a simulation, not a capture of real network traffic.")

LEVEL_COLORS = {'LOW': '#2f9e44', 'MEDIUM': '#d4a017', 'HIGH': '#e8590c', 'CRITICAL': '#e03131'}

c1, c2, c3, c4 = st.columns(4)
threshold = c1.slider("Alert threshold", 0.05, 0.95, 0.30, 0.05)
batch_size = c2.slider("Batch size", 5, 100, 10, 5)
delay = c3.slider("Seconds between batches", 0.0, 1.0, 0.2, 0.1)
num_batches = c4.slider("Batches to process", 10, 200, 50, 10)

b1, b2, _ = st.columns([2, 1, 5])
start = b1.button("Start monitoring", type="primary")
b2.button("Stop")   # any click re-runs the page, which interrupts a running loop


def color_level(value):
    return f"color: {LEVEL_COLORS.get(value, 'inherit')}; font-weight: bold"


if start:
    model = load_model()
    X, full_df = load_test_set()
    truth_all = full_df['is_attack'].to_numpy()
    category_all = full_df['attack_category'].to_numpy()

    feed = []
    threats_per_batch = []
    counts = {'tp': 0, 'fp': 0, 'fn': 0, 'tn': 0}

    status = st.status("Monitoring...", expanded=False)
    view = st.empty()

    for batch_num in range(1, num_batches + 1):
        lo = (batch_num - 1) * batch_size
        hi = lo + batch_size

        _, probabilities = classify(model, X.iloc[lo:hi])
        flagged = probabilities >= threshold
        truth = truth_all[lo:hi]

        for i, probability in enumerate(probabilities):
            real_attack = int(truth[i]) == 1
            if flagged[i]:
                counts['tp' if real_attack else 'fp'] += 1
                feed.insert(0, {
                    'time': datetime.now().strftime('%H:%M:%S'),
                    'batch': batch_num,
                    'level': get_threat_level(probability),
                    'probability %': round(float(probability) * 100, 1),
                    'actually': category_all[lo + i] if real_attack else 'Normal (false alarm)',
                })
            else:
                counts['fn' if real_attack else 'tn'] += 1

        feed = feed[:30]
        threats_per_batch.append(int(flagged.sum()))

        analyzed = batch_num * batch_size
        attacks_seen = counts['tp'] + counts['fn']

        with view.container():
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Connections analyzed", f"{analyzed:,}")
            k2.metric("Alerts raised", f"{counts['tp'] + counts['fp']:,}")
            k3.metric("False alarms", f"{counts['fp']:,}")
            k4.metric("Attack recall so far",
                      f"{counts['tp'] / attacks_seen:.1%}" if attacks_seen else "n/a")
            st.line_chart(pd.Series(threats_per_batch, name='threats per batch'))
            if feed:
                st.dataframe(pd.DataFrame(feed).style.map(color_level, subset=['level']),
                             hide_index=True)

        status.update(label=f"Monitoring... batch {batch_num}/{num_batches}")
        time.sleep(delay)

    status.update(label=f"Finished {num_batches} batches", state="complete")
else:
    st.info("Press **Start monitoring** to replay traffic through the model.")