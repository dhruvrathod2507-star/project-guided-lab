"""Analysis: feature importance, performance on KDDTest+, attack patterns."""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

_UTILS_DIR = str(Path(__file__).resolve().parent.parent / 'utils')
if _UTILS_DIR not in sys.path:
    sys.path.insert(0, _UTILS_DIR)

from data_loader import (evaluate_at_threshold, get_test_predictions, load_model,
                         load_model_results, load_processed_data, recall_by_category,
                         render_sidebar_status)

st.set_page_config(page_title="Analysis", page_icon="🔍", layout="wide")
st.header("Attack Analysis")
render_sidebar_status()

category = st.sidebar.selectbox("Attack category", ["All", "DoS", "Probe", "R2L", "U2R"])
KEY_FEATURES = ['duration', 'src_bytes', 'dst_bytes', 'count', 'srv_count', 'serror_rate']

# ---- 1. Feature importance ----
st.subheader("Which features does the model rely on?")
model = load_model()
importances = pd.Series(model.feature_importances_, index=model.feature_names_in_).sort_values()
fig, ax = plt.subplots(figsize=(8, 5))
importances.tail(15).plot(kind='barh', ax=ax, color='#b22222')
ax.set_xlabel("Importance")
st.pyplot(fig)
plt.close(fig)

# ---- 2. Performance on KDDTest+ ----
st.subheader("Performance on KDDTest+ (includes attack types never seen in training)")
preds = get_test_predictions()
threshold = st.slider("Alert threshold", 0.05, 0.95, 0.30, 0.05)
res = evaluate_at_threshold(preds, threshold)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Accuracy", f"{res['accuracy']:.1%}")
m2.metric("Attack recall", f"{res['attack_recall']:.1%}")
m3.metric("False alarms", f"{res['fp']:,}")
m4.metric("Missed attacks", f"{res['fn']:,}")

left, right = st.columns(2)
with left:
    matrix = np.array([[res['tn'], res['fp']], [res['fn'], res['tp']]])
    fig, ax = plt.subplots(figsize=(5, 4))
    sns.heatmap(matrix, annot=True, fmt='d', cmap='Blues', cbar=False, ax=ax,
                xticklabels=['Normal', 'Attack'], yticklabels=['Normal', 'Attack'])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(f"Confusion matrix (threshold {threshold:.2f})")
    st.pyplot(fig)
    plt.close(fig)
with right:
    st.caption("Attacks detected, by category")
    by_category = recall_by_category(preds, threshold)
    st.dataframe(by_category)
    st.bar_chart(by_category['recall_%'])

# ---- 3. Phase 3 comparison ----
st.subheader("Phase 3 model comparison (random split, the easy test)")
results = load_model_results()
if results.empty:
    st.info("No Phase 3 results found. Run train_models.py in the phase-3 folder.")
else:
    st.dataframe(results)
    st.bar_chart(results[['accuracy', 'attack_recall']], stack=False)

# ---- 4. Category deep-dive ----
st.subheader(f"Category deep-dive: {category}")
df = load_processed_data()
view = df if category == "All" else df[df['attack_category'] == category]

s1, s2 = st.columns(2)
s1.metric("Records", f"{len(view):,}")
s2.metric("Share of training data", f"{len(view) / len(df):.1%}")

t1, t2, t3 = st.columns(3)
with t1:
    st.caption("Top 5 services")
    st.dataframe(view['service'].value_counts().head(5))
with t2:
    st.caption("Protocol mix (%)")
    st.dataframe((view['protocol_type'].value_counts(normalize=True) * 100).round(1))
with t3:
    st.caption("Median of key features (medians, since averages are distorted by outliers)")
    st.dataframe(view[KEY_FEATURES].median().round(2))

# ---- 5. Feature explorer ----
st.subheader("Feature explorer")
numeric_cols = [c for c in df.select_dtypes('number').columns if c != 'is_attack']
e1, e2, e3 = st.columns(3)
x_col = e1.selectbox("X axis", numeric_cols, index=numeric_cols.index('count'))
y_col = e2.selectbox("Y axis", numeric_cols, index=numeric_cols.index('serror_rate'))
use_log = e3.checkbox("Log scale: log(1 + value)")

if x_col == y_col:
    st.warning("Pick two different features.")
else:
    sample = view.sample(min(3000, len(view)), random_state=1)
    plot_df = sample[[x_col, y_col, 'attack_category']].copy()
    if use_log:
        plot_df[x_col] = np.log1p(plot_df[x_col])
        plot_df[y_col] = np.log1p(plot_df[y_col])
    st.scatter_chart(plot_df, x=x_col, y=y_col, color='attack_category')
    st.caption("A random sample of up to 3,000 connections, coloured by attack category.")