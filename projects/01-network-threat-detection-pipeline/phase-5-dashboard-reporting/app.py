"""
Network Threat Detection Dashboard
==================================
Main Streamlit app. Run with:  streamlit run app.py
"""

import sys
from pathlib import Path

import streamlit as st

_UTILS_DIR = str(Path(__file__).resolve().parent / 'utils')
if _UTILS_DIR not in sys.path:
    sys.path.insert(0, _UTILS_DIR)

from data_loader import render_sidebar_status

st.set_page_config(
    page_title="Network Threat Monitor",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("Network Threat Detection Dashboard")

st.markdown("""
Welcome to the **Network Threat Detection Dashboard**. It brings together the
data pipeline, the machine learning model and the real-time monitor you built
in Phases 1 to 4.

### Pages

- **Overview**: key numbers from the latest monitor run, the training data and the model
- **Live Monitor**: replay network traffic through the model and watch alerts appear
- **Analysis**: feature importance, performance on unseen attacks, and attack patterns
- **Reports**: generate and download text reports

### Where the data comes from

| Source | Used for |
|---|---|
| Phase 1 CSV and SQLite database | Training data and category counts |
| Phase 3 model and results | Predictions, feature importance, model comparison |
| Phase 4 logs | Alerts and batch statistics from the monitor |

*Select a page from the sidebar to get started.*
""")

render_sidebar_status()