"""Reports: build a text report and download it."""

import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

_UTILS_DIR = str(Path(__file__).resolve().parent.parent / 'utils')
if _UTILS_DIR not in sys.path:
    sys.path.insert(0, _UTILS_DIR)

from data_loader import build_report_data, render_sidebar_status
from report_generator import generate_report

st.set_page_config(page_title="Reports", page_icon="📄", layout="wide")
st.header("Incident Reports")
render_sidebar_status()

report_type = st.selectbox("Report type", [
    "Daily Summary",
    "Threat Analysis Report",
    "Model Performance Report",
])
threshold = st.slider("Alert threshold used for the model results", 0.05, 0.95, 0.30, 0.05)

with st.spinner("Building report..."):
    report_content = generate_report(report_type, build_report_data(threshold))

with st.container(height=500):
    st.code(report_content, language=None)

st.download_button(
    label="Download report",
    data=report_content,
    file_name=f"threat_report_{datetime.now().strftime('%Y%m%d')}.txt",
    mime="text/plain",
)