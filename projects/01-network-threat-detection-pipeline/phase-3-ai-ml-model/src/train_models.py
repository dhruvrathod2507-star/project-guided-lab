"""
Model Training Module
=====================
Train multiple ML models for network intrusion detection.

YOUR TASKS:
1. Implement prepare_data() to split features and labels
2. Implement train_logistic_regression()
3. Implement train_decision_tree()
4. Implement train_random_forest()
5. Implement evaluate_model() to compute metrics
6. Implement compare_models() to rank all models
7. Save the best model to the models/ directory
"""

import pandas as pd
import numpy as np
import os
import time
import joblib

from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, confusion_matrix, classification_report
)

import matplotlib
matplotlib.use('Agg')          # draw to image files only, no windows
import matplotlib.pyplot as plt
import seaborn as sns


LABEL_COLUMNS = ['label', 'attack_category', 'is_attack']
RESULTS_DIR = 'results'
MODELS_DIR = 'models'

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)


def prepare_data(df):
    """Split into features (X) and label (y), then into train and test sets."""
    X = df.drop(columns=LABEL_COLUMNS)
    y = df['is_attack']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    print(f"Features: {X.shape[1]} columns")
    print(f"Train: {X_train.shape[0]} rows | Test: {X_test.shape[0]} rows")
    print(f"Attack share - train: {y_train.mean():.3f}, test: {y_test.mean():.3f}")
    return X_train, X_test, y_train, y_test


def train_logistic_regression(X_train, y_train):
    """Baseline model."""
    model = LogisticRegression(max_iter=1000, random_state=42)
    model.fit(X_train, y_train)
    print(f"       Training accuracy: {model.score(X_train, y_train):.4f}")
    return model


def train_decision_tree(X_train, y_train):
    """A flowchart of yes/no questions."""
    model = DecisionTreeClassifier(max_depth=10, random_state=42)
    model.fit(X_train, y_train)
    print(f"       Training accuracy: {model.score(X_train, y_train):.4f}")
    return model


def train_random_forest(X_train, y_train):
    """100 decision trees voting together."""
    model = RandomForestClassifier(n_estimators=100, max_depth=15,
                                   random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)
    print(f"       Training accuracy: {model.score(X_train, y_train):.4f}")
    return model


def plot_confusion_matrix(y_test, y_pred, model_name):
    """Heatmap of correct and wrong predictions."""
    cm = confusion_matrix(y_test, y_pred)
    tn, fp, fn, tp = cm.ravel()
    print(f"       True negatives: {tn} | False positives (false alarms): {fp}")
    print(f"       False negatives (MISSED attacks): {fn} | True positives: {tp}")

    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', cbar=False,
                xticklabels=['Normal', 'Attack'], yticklabels=['Normal', 'Attack'], ax=ax)
    ax.set_xlabel('Predicted')
    ax.set_ylabel('Actual')
    ax.set_title(f'{model_name}: confusion matrix')

    filename = model_name.lower().replace(' ', '_')
    fig.savefig(os.path.join(RESULTS_DIR, f'{filename}_confusion_matrix.png'),
                dpi=150, bbox_inches='tight')
    plt.close(fig)


def evaluate_model(model, X_test, y_test, model_name):
    """Score a model on the test set."""
    y_pred = model.predict(X_test)

    metrics = {
        'accuracy': accuracy_score(y_test, y_pred),
        'precision': precision_score(y_test, y_pred, average='weighted'),
        'recall': recall_score(y_test, y_pred, average='weighted'),
        'f1': f1_score(y_test, y_pred, average='weighted'),
        'attack_precision': precision_score(y_test, y_pred, pos_label=1),
        'attack_recall': recall_score(y_test, y_pred, pos_label=1),
    }

    print(classification_report(y_test, y_pred, target_names=['Normal', 'Attack'], digits=4))
    plot_confusion_matrix(y_test, y_pred, model_name)
    return metrics


def plot_feature_importance(model, feature_names, top_n=20):
    """Bar chart of the features the forest relied on most."""
    importances = pd.Series(model.feature_importances_, index=feature_names)
    top = importances.sort_values(ascending=False).head(top_n)

    print("Top 10 features:")
    print(top.head(10).round(4).to_string())

    fig, ax = plt.subplots(figsize=(10, 8))
    top.sort_values().plot(kind='barh', ax=ax, color='#b22222')
    ax.set_title(f'Top {top_n} most important features (Random Forest)')
    ax.set_xlabel('Importance')
    fig.savefig(os.path.join(RESULTS_DIR, 'feature_importance.png'),
                dpi=150, bbox_inches='tight')
    plt.close(fig)


def compare_models(results):
    """Table and bar chart comparing all models."""
    table = pd.DataFrame(results).T.round(4)
    print("\n" + table.to_string())

    for column in table.columns:
        print(f"Best {column}: {table[column].idxmax()} ({table[column].max():.4f})")

    table.to_csv(os.path.join(RESULTS_DIR, 'model_comparison.csv'))

    lower = max(0, table.min().min() - 0.05)
    ax = table[['accuracy', 'f1', 'attack_precision', 'attack_recall']].plot(
        kind='bar', figsize=(11, 6), rot=0)
    ax.set_ylim(lower, 1.0)
    ax.set_title('Model comparison (y-axis starts at {:.2f} so differences are visible)'.format(lower))
    ax.set_ylabel('Score')
    ax.legend(loc='lower right')
    plt.savefig(os.path.join(RESULTS_DIR, 'model_comparison.png'), dpi=150, bbox_inches='tight')
    plt.close()


def save_best_model(model, name, X_check=None):
    """Save the model with joblib and verify it reloads correctly."""
    path = os.path.join(MODELS_DIR, name)
    joblib.dump(model, path)
    print(f"Saved: {path} ({os.path.getsize(path) / (1024 * 1024):.1f} MB)")

    if X_check is not None:
        reloaded = joblib.load(path)
        same = (reloaded.predict(X_check) == model.predict(X_check)).all()
        print(f"Reload check - predictions identical: {same}")

def missed_attacks_by_category(model, X_test, df):
    """Show how many attacks of each category the model misses."""
    info = df.loc[X_test.index, ['attack_category', 'is_attack']].copy()
    info['predicted'] = model.predict(X_test)

    attacks = info[info['is_attack'] == 1].copy()
    attacks['missed'] = (attacks['predicted'] == 0).astype(int)

    summary = attacks.groupby('attack_category')['missed'].agg(total='count', missed='sum')
    summary['recall_%'] = (100 * (1 - summary['missed'] / summary['total'])).round(1)
    print(summary.to_string())

if __name__ == '__main__':
    print("=" * 60)
    print("  NETWORK THREAT DETECTION — MODEL TRAINING")
    print("=" * 60)

    # Load data
    data_path = '../phase-1-data-engineering/data/features/train_features.parquet'
    if not os.path.exists(data_path):
        data_path = '../phase-1-data-engineering/data/processed/train_clean.csv'

    print(f"\nLoading data from: {data_path}")
    df = pd.read_parquet(data_path) if data_path.endswith('.parquet') else pd.read_csv(data_path)
    print(f"Loaded: {df.shape}")

    # Prepare
    X_train, X_test, y_train, y_test = prepare_data(df)

    # Train models
    models = {}

    print("\n[1/3] Training Logistic Regression...")
    start = time.time()
    models['Logistic Regression'] = train_logistic_regression(X_train, y_train)
    print(f"       Done in {time.time() - start:.1f}s")

    print("\n[2/3] Training Decision Tree...")
    start = time.time()
    models['Decision Tree'] = train_decision_tree(X_train, y_train)
    print(f"       Done in {time.time() - start:.1f}s")

    print("\n[3/3] Training Random Forest...")
    start = time.time()
    models['Random Forest'] = train_random_forest(X_train, y_train)
    print(f"       Done in {time.time() - start:.1f}s")

    # Evaluate all models
    print("\n" + "=" * 60)
    print("  EVALUATION RESULTS")
    print("=" * 60)

    results = {}
    for name, model in models.items():
        print(f"\n--- {name} ---")
        results[name] = evaluate_model(model, X_test, y_test, name)
    
    print("\n--- Which attacks does the Random Forest miss? ---")
    missed_attacks_by_category(models['Random Forest'], X_test, df)
    # Compare
    compare_models(results)

    # Feature importance for best tree model
    print("\nGenerating feature importance plot...")
    feature_names = [c for c in df.columns if c not in LABEL_COLUMNS]
    plot_feature_importance(models['Random Forest'], feature_names)

    # Save best model
    print("\nSaving best model...")
    save_best_model(models['Random Forest'], 'best_random_forest.joblib', X_test.head(200))

    print("\nDone! Check the 'results/' and 'models/' directories.")
