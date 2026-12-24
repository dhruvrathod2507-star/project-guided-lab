# Network Threat Detection Pipeline

An end-to-end machine learning intrusion detection system built on the NSL-KDD benchmark: data engineering, exploratory analysis, model training, a real-time detection monitor, and a Streamlit SOC-style dashboard.

**Headline result:** a Random Forest scores **99.7%** accuracy on a random split of the training file, but only **78.1%** on the official KDDTest+ benchmark, which contains attack types never seen in training. Explaining that gap, and measuring how far the alert threshold can close it, is the core of this project.

> Built from the guided lab [`masterpradeep/project-guided-lab`](https://github.com/masterpradeep/project-guided-lab), which provides the project structure and starter code. I implemented and ran every phase, and added the KDDTest+ evaluation, the threshold and per-category analysis, and the dashboard logic described below.

## Architecture

```mermaid
flowchart LR
    A[NSL-KDD raw data] --> B[Phase 1: ETL pipeline]
    B --> C[Phase 2: Exploratory analysis]
    B --> D[Phase 3: Train and evaluate models]
    D --> E[Phase 4: Real-time monitor]
    D --> F[Phase 5: Streamlit dashboard]
    E --> F
```

| Phase | What it does | Main output |
|---|---|---|
| 1. Data engineering | Loads 125,973 labeled connections, cleans them, maps about 40 attack names into 5 categories, engineers 4 features, encodes and scales | CSV, Parquet and SQLite files, plus saved encoders and scaler |
| 2. Exploratory analysis | Class balance, feature distributions, correlations, attack signatures | Notebook with 8 charts and written findings |
| 3. Model training | Logistic Regression, Decision Tree, Random Forest, hyperparameter search, evaluation on KDDTest+ | Saved model and evaluation reports |
| 4. Real-time monitor | Streams connections in batches, scores them, raises severity-rated alerts, logs JSON Lines | Alert and batch logs |
| 5. Dashboard | Overview, live monitor, analysis and downloadable reports | Streamlit app |

## Results

### Random split vs the realistic test

The random 80/20 split of KDDTrain+ is the easy test: near-identical flood records land on both sides. KDDTest+ is the realistic one.

| Model | Accuracy (random split) | Attack recall (random split) |
|---|---|---|
| Logistic Regression | 95.32% | 93.46% |
| Decision Tree | 99.48% | 99.13% |
| Random Forest | 99.73% | 99.51% |

The same Random Forest on **KDDTest+** (22,544 connections, 12,833 attacks): **78.10% accuracy, 63.61% attack recall**, 267 false alarms, 4,670 missed attacks at the default 0.5 threshold.

Hyperparameter tuning (randomized search, 10 settings x 3 folds) moved KDDTest+ accuracy from 78.10% to 78.36%. The limit is data coverage, not model settings.

### Why it drops: unseen attack types and rare classes

| Attacks in KDDTest+ | Detected (threshold 0.5) |
|---|---|
| Attack types seen in training (9,083 records) | 75.7% |
| Attack types never seen in training (3,750 records) | 34.3% |

### The alert threshold is a trade-off

Lowering the threshold at which a connection is flagged catches more attacks and raises more false alarms:

| Threshold | Attack recall | False alarms | Accuracy |
|---|---|---|---|
| 0.5 (default) | 63.6% | 267 | 78.1% |
| 0.4 | 67.9% | 294 | 80.4% |
| **0.3** | **71.4%** | **307** | **82.3%** |
| 0.2 | 75.5% | 638 | 83.2% |
| 0.1 | 81.5% | 906 | 85.4% |
| 0.05 | 87.7% | 1,099 | 88.1% |

Going from 0.5 to 0.3 buys about 8 points of recall for roughly 40 extra false alarms. Because this curve was measured on the test set, it is presented as a trade-off, not as a tuned result.

### Detection by attack category

| Category | KDDTest+ records | Detected at 0.5 | Detected at 0.3 |
|---|---|---|---|
| DoS | 7,458 | 81.5% | 87.4% |
| Probe | 2,421 | 83.4% | 91.2% |
| R2L | 2,887 | 2.1% | 14.5% |
| U2R | 67 | 6.0% | 22.4% |

R2L (remote-to-local) attacks look like ordinary logged-in sessions and make up 0.8% of the training data but 12.8% of KDDTest+. They remain the weakest category, and the main target for future work.

### Real-time monitor

On a shuffled sample of 1,000 KDDTest+ connections at threshold 0.3: 415 alerts (295 CRITICAL, 45 HIGH, 75 MEDIUM), attack recall 70.8%, accuracy 82.3%, 10 false alarms, 167 missed attacks. This matches the offline evaluation. Processing speed was about 119 connections per second with batches of 10, limited mainly by per-batch overhead.

### What the model relies on

The top features are `error_rate` (engineered in Phase 1), `flag`, `same_srv_rate`, `logged_in` and `diff_srv_rate`, consistent with the SYN-flood and scanning signatures found in the exploratory analysis.

## Dashboard

**Overview**

![Overview page](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/overview.png)

**Live monitor** (replays KDDTest+ through the model; a simulation, not live network capture)

![Live monitor page](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/live_monitor.png)

**Performance on KDDTest+** with an adjustable alert threshold

![Performance on KDDTest+](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/analysis_kddtest.png)

**Feature importance**

![Feature importance](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/analysis_feature_importance.png)

**Model comparison**

![Model comparison](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/analysis_model_comparison.png)

**Reports** (downloadable as text)

![Reports page](projects/01-network-threat-detection-pipeline/phase-5-dashboard-reporting/assets/reports.png)

## Design decisions

- **Reproducible preprocessing.** The label encoders and scaler fitted in Phase 1 are saved and reused to transform KDDTest+ and the monitor's traffic with `transform` only, never refitting.
- **Honest evaluation.** The monitor and dashboard stream KDDTest+, which the model has not seen, instead of the training data.
- **Reuse, not copy.** The dashboard imports the Phase 4 simulator and detector, so the dashboard and the monitor cannot disagree.
- **Medians over means.** Byte counts and connection counts are heavily skewed, so summaries use medians.
- **Run-aware logging.** Alerts are stored as JSON Lines. The dashboard detects run boundaries and shows the latest run.

## Project structure

```
projects/01-network-threat-detection-pipeline/
  phase-1-data-engineering/     ingest, clean, features, store, pipeline
  phase-2-exploratory-analysis/ notebooks/02_eda.ipynb, plots/
  phase-3-ai-ml-model/          train_models.py, evaluate_on_test.py, tune_model.py
  phase-4-realtime-detection/   simulator, detector, alerter, monitor
  phase-5-dashboard-reporting/  app.py, pages/, utils/, assets/
datasets/                       download instructions
```

## How to run

These commands are for Windows PowerShell. On macOS or Linux, use `source venv/bin/activate` and forward slashes.

```powershell
git clone https://github.com/dhruvrathod2507-star/project-guided-lab.git
cd project-guided-lab
python -m venv venv
venv\Scripts\activate
pip install -r projects\01-network-threat-detection-pipeline\requirements.txt

# Download NSL-KDD
cd datasets
curl.exe -L -o "KDDTrain+.txt" "https://raw.githubusercontent.com/Jehuty4949/NSL_KDD/master/KDDTrain%2B.txt"
curl.exe -L -o "KDDTest+.txt" "https://raw.githubusercontent.com/Jehuty4949/NSL_KDD/master/KDDTest%2B.txt"

# Put the data where Phase 1 expects it
cd ..\projects\01-network-threat-detection-pipeline
mkdir phase-1-data-engineering\data\raw
Copy-Item "..\..\datasets\KDDTrain+.txt" phase-1-data-engineering\data\raw\
Copy-Item "..\..\datasets\KDDTest+.txt" phase-1-data-engineering\data\raw\

# Phase 1: ETL
cd phase-1-data-engineering
python src\pipeline.py

# Phase 3: train, then evaluate on KDDTest+
cd ..\phase-3-ai-ml-model
python src\train_models.py
python src\evaluate_on_test.py

# Phase 4: real-time monitor
cd ..\phase-4-realtime-detection
python src\monitor.py

# Phase 5: dashboard (opens at http://localhost:8501)
cd ..\phase-5-dashboard-reporting
streamlit run app.py
```

The exploratory analysis lives in `phase-2-exploratory-analysis\notebooks\02_eda.ipynb`. Run each phase from its own folder, because some paths are relative.

## Limitations and next steps

- **Unseen attacks.** A supervised model learns known signatures. An anomaly detector trained only on normal traffic (for example Isolation Forest) could flag attack types the classifier has never seen.
- **Rare classes.** R2L and U2R have very few training examples. Next steps: class weights, resampling, and 5-class classification.
- **Threshold selection.** The threshold curve was measured on the test set. A rigorous version would pick the threshold on a validation split carved from the training data.
- **Minor leakage.** The scaler was fitted on all training rows before the train/test split. This is harmless for tree models, but fitting it on the training split alone would be cleaner.
- **Simulation.** The monitor replays a benchmark. It does not capture or parse real network packets.
- **Dataset age.** NSL-KDD dates from the late 1990s traffic profile, so these numbers do not transfer directly to modern networks.

## Credits

- Guided lab structure and starter code: [masterpradeep/project-guided-lab](https://github.com/masterpradeep/project-guided-lab)
- Dataset: NSL-KDD, Tavallaee, Bagheri, Lu and Ghorbani, "A Detailed Analysis of the KDD CUP 99 Data Set" (2009)
- Built with Python, pandas, scikit-learn, SQLite, Streamlit and Git. I used an AI assistant (Claude) for explanations and code help, and ran, debugged and validated every phase myself.