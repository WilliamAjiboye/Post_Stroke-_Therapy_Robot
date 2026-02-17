# =============================================================================
# ml/train_model.py — Standalone Model Training Script
# =============================================================================
# HOW TO USE:
#   You do NOT need to run the full rehab robot project to use this.
#   Just run:  python ml/train_model.py
#
# THIS SCRIPT:
#   1. Loads your training CSV (from logs/ OR from a Kaggle dataset you cleaned)
#   2. Validates and explores the data
#   3. Trains a Random Forest model (and an optional second model to compare)
#   4. Evaluates performance with cross-validation
#   5. Saves the trained model to ml/saved_model/rehab_model.pkl
#   6. Saves a feature importance chart so you can see what matters
#
# ABOUT THE DATA:
#   If you have real patient sessions:     use logs/PAT_001_ml_training.csv
#   If you have a Kaggle dataset:          set TRAINING_DATA_PATH below
#                                          and set USING_KAGGLE_DATA = True
#
# KAGGLE DATASETS THAT WORK FOR THIS PROJECT:
#   1. EMG + Movement datasets:
#      https://www.kaggle.com/datasets/shaunaksen/emg-dataset-for-gesture-recognition
#      https://www.kaggle.com/datasets/ulrikthygepedersen/emg-data-for-gesture-recognition
#
#   2. Heart Rate + Exercise datasets:
#      https://www.kaggle.com/datasets/jonathanbouchet/heartrate-prediction
#      https://www.kaggle.com/datasets/kukuroo3/body-signal-of-smoking (HR + vitals)
#
#   3. Rehabilitation/Physical therapy:
#      https://www.kaggle.com/datasets/niteshyadav3103/stroke-prediction-dataset
#      https://www.kaggle.com/datasets/fedesoriano/stroke-prediction-dataset
#
#   NOTE ON KAGGLE DATA: The column names won't match ours directly.
#   You'll need to clean and rename them. See the KAGGLE COLUMN MAPPING
#   section below for guidance.
#
# WHY RANDOM FOREST (detailed explanation):
#   See the long comment at the bottom of this file.
# =============================================================================

import os
import sys
import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.model_selection import train_test_split, cross_val_score, KFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline

# ── Path setup ─────────────────────────────────────────────────────────────
# Allows this script to be run from any directory
BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# ── CONFIGURATION ───────────────────────────────────────────────────────────
# Change these to point at your data

USING_KAGGLE_DATA   = False                                # True = external dataset
TRAINING_DATA_PATH  = "logs/PAT_001_ml_training.csv"       # your generated training data
KAGGLE_DATA_PATH    = "ml/kaggle_data/cleaned_data.csv"    # cleaned Kaggle data goes here
MODEL_OUTPUT_PATH   = "ml/saved_model/rehab_model.pkl"
PLOT_OUTPUT_PATH    = "ml/saved_model/feature_importance.png"

# How much data to hold out for final evaluation (0.2 = 20%)
TEST_SIZE           = 0.2
RANDOM_STATE        = 42   # makes results reproducible

# Minimum samples needed before we trust the training
MIN_SAMPLES         = 20

# ── FEATURE AND LABEL COLUMN NAMES ─────────────────────────────────────────
# These must match what data_logger.py writes to the CSV
# If using Kaggle data, rename your columns to match these (or edit the lists)

FEATURE_COLUMNS = [
    "latest_avg_hr",
    "latest_max_hr",
    "latest_emg_avg",
    "latest_max_angle",
    "window_avg_hr",
    "window_avg_emg",
    "window_max_angle",
    "hr_trend",
    "angle_trend",
    "total_sessions",
]

LABEL_COLUMNS = [
    "label_max_angle",  # what the rule-based system recommended (max angle)
    "label_speed",      # what the rule-based system recommended (speed)
]


# =============================================================================
# KAGGLE COLUMN MAPPING
# =============================================================================
# When you download a Kaggle dataset, the column names will be different.
# Use this dictionary to rename them to our expected format.
#
# LEFT  = Kaggle column name (what it's called in the CSV)
# RIGHT = our column name (what train_model.py expects)
#
# Example for an EMG dataset:
KAGGLE_COLUMN_MAP = {
    "mean_emg":         "latest_emg_avg",
    "heart_rate":       "latest_avg_hr",
    "max_heart_rate":   "latest_max_hr",
    "max_angle_rom":    "latest_max_angle",
    # Add your actual Kaggle column names here
}

# If your Kaggle dataset doesn't have labels (max_angle and speed recommendations),
# you have two options:
# A) Generate synthetic labels using the rule-based system (see generate_labels below)
# B) Use clustering to find natural groupings and label those
KAGGLE_HAS_LABELS = False


# =============================================================================
# LOAD DATA
# =============================================================================

def load_data() -> pd.DataFrame:
    """
    Loads training data from either our generated CSV or a Kaggle dataset.
    Validates that required columns exist and there are enough samples.
    """
    if USING_KAGGLE_DATA:
        path = KAGGLE_DATA_PATH
    else:
        path = TRAINING_DATA_PATH

    if not os.path.exists(path):
        print(f"ERROR: Data file not found at: {path}")
        print("\nOptions:")
        print("  1. Run the rehab robot project in simulation mode to generate training data")
        print("     (logs/PAT_001_ml_training.csv is created automatically)")
        print("  2. Download a Kaggle dataset, clean it, and set KAGGLE_DATA_PATH above")
        sys.exit(1)

    df = pd.read_csv(path)
    print(f"Loaded {len(df)} rows from {path}")
    print(f"Columns: {list(df.columns)}\n")

    return df


def apply_kaggle_mapping(df: pd.DataFrame) -> pd.DataFrame:
    """Rename Kaggle columns to our expected names."""
    df = df.rename(columns=KAGGLE_COLUMN_MAP)

    # If Kaggle data has no labels, generate them from the rule-based logic
    if not KAGGLE_HAS_LABELS:
        print("Kaggle data has no labels — generating via rule-based system...")
        df = generate_labels_from_rules(df)

    return df


def generate_labels_from_rules(df: pd.DataFrame) -> pd.DataFrame:
    """
    Applies the same rule-based logic as training_adaptation.py
    to synthetic-label Kaggle data that doesn't have recommendations.

    This means your ML model learns to replicate (and eventually improve)
    the rule-based behaviour.
    """
    def get_max_angle(avg_hr):
        if avg_hr <= 90:  return 120
        elif avg_hr <= 110: return 90
        else: return 60

    def get_speed(avg_hr):
        if avg_hr <= 90:  return 0.8
        elif avg_hr <= 110: return 0.5
        else: return 0.3

    # Use whatever HR column is available
    hr_col = "latest_avg_hr" if "latest_avg_hr" in df.columns else "window_avg_hr"
    df["label_max_angle"] = df[hr_col].apply(get_max_angle)
    df["label_speed"]     = df[hr_col].apply(get_speed)

    return df


# =============================================================================
# DATA VALIDATION & EXPLORATION
# =============================================================================

def validate_and_explore(df: pd.DataFrame) -> pd.DataFrame:
    """
    Checks the data is usable and prints a summary.
    Drops rows with missing values (NaN).
    """
    print("=" * 50)
    print("DATA EXPLORATION")
    print("=" * 50)

    # Check for missing columns
    all_needed = FEATURE_COLUMNS + LABEL_COLUMNS
    missing = [c for c in all_needed if c not in df.columns]
    if missing:
        print(f"ERROR: Missing columns: {missing}")
        print("Either rename your Kaggle columns in KAGGLE_COLUMN_MAP or check your CSV.")
        sys.exit(1)

    # Drop rows with any NaN
    original_len = len(df)
    df = df.dropna(subset=all_needed)
    dropped = original_len - len(df)
    if dropped > 0:
        print(f"Dropped {dropped} rows with missing values.")

    print(f"Usable rows: {len(df)}")

    if len(df) < MIN_SAMPLES:
        print(f"\nWARNING: Only {len(df)} samples — model may not generalise well.")
        print(f"Try running more simulation sessions to build up training data.")
        print(f"Recommended: at least {MIN_SAMPLES} samples before trusting the model.\n")

    # Summary stats
    print("\nFeature summary:")
    print(df[FEATURE_COLUMNS].describe().round(2).to_string())

    print("\nLabel distribution:")
    print(df[LABEL_COLUMNS].describe().round(2).to_string())

    return df


# =============================================================================
# TRAINING
# =============================================================================

def train(df: pd.DataFrame):
    """
    Trains a Random Forest model (and optionally Gradient Boosting for comparison).
    Returns the best model and its evaluation metrics.
    """
    X = df[FEATURE_COLUMNS]
    y = df[LABEL_COLUMNS]

    # Split: 80% train, 20% test
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )

    print(f"\n{'='*50}")
    print("TRAINING")
    print(f"{'='*50}")
    print(f"Train set: {len(X_train)} rows")
    print(f"Test set:  {len(X_test)} rows")

    # ── Model A: Random Forest ───────────────────────────────────────────────
    # n_estimators: number of trees — more = more accurate but slower
    # max_depth:    how deep each tree can grow — None = fully grown
    # random_state: makes results reproducible
    rf = RandomForestRegressor(
        n_estimators=200,
        max_depth=None,
        min_samples_leaf=2,     # each leaf must have at least 2 samples (prevents overfitting)
        random_state=RANDOM_STATE,
        n_jobs=-1               # use all CPU cores
    )
    rf.fit(X_train, y_train)

    # ── Model B: Gradient Boosting (for comparison) ──────────────────────────
    # Trains one tree for each label column separately (sklearn limitation)
    gb_models = {}
    for col in LABEL_COLUMNS:
        gb = GradientBoostingRegressor(n_estimators=100, random_state=RANDOM_STATE)
        gb.fit(X_train, y_train[col])
        gb_models[col] = gb

    # ── Evaluate both ────────────────────────────────────────────────────────
    print("\n--- Random Forest ---")
    rf_preds   = rf.predict(X_test)
    rf_metrics = evaluate(y_test.values, rf_preds, "Random Forest")

    print("\n--- Gradient Boosting ---")
    gb_preds = np.column_stack([gb_models[c].predict(X_test) for c in LABEL_COLUMNS])
    gb_metrics = evaluate(y_test.values, gb_preds, "Gradient Boosting")

    # ── Cross-validation (more reliable than a single split) ─────────────────
    print("\n--- Cross-Validation (5-fold, Random Forest) ---")
    kf = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    cv_scores = cross_val_score(rf, X, y, cv=kf, scoring='r2')
    print(f"R² per fold: {[round(s, 3) for s in cv_scores]}")
    print(f"Mean R²:     {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")

    # Pick winner
    best_model = rf  # extend this logic if GB wins on your data

    return best_model, X_train.columns.tolist()


def evaluate(y_true, y_pred, name: str) -> dict:
    """Prints and returns MAE and R² for each label column."""
    metrics = {}
    for i, col in enumerate(LABEL_COLUMNS):
        mae = mean_absolute_error(y_true[:, i], y_pred[:, i])
        r2  = r2_score(y_true[:, i], y_pred[:, i])
        print(f"  {col:20s} → MAE: {mae:.3f}  |  R²: {r2:.3f}")
        metrics[col] = {"mae": mae, "r2": r2}
    return metrics


# =============================================================================
# FEATURE IMPORTANCE PLOT
# =============================================================================

def plot_feature_importance(model, feature_names: list):
    """
    Saves a bar chart of which features the model thinks matter most.
    Use this to understand: 'what is actually driving the recommendations?'
    """
    importances = model.feature_importances_
    indices     = np.argsort(importances)[::-1]

    plt.figure(figsize=(10, 5))
    plt.bar(range(len(importances)), importances[indices], color='#3b82f6')
    plt.xticks(range(len(importances)),
               [feature_names[i] for i in indices],
               rotation=40, ha='right', fontsize=9)
    plt.title("Feature Importance — Rehab Robot Model")
    plt.tight_layout()

    os.makedirs(os.path.dirname(PLOT_OUTPUT_PATH), exist_ok=True)
    plt.savefig(PLOT_OUTPUT_PATH, dpi=150)
    print(f"\nFeature importance chart saved → {PLOT_OUTPUT_PATH}")
    plt.close()


# =============================================================================
# SAVE MODEL
# =============================================================================

def save_model(model):
    os.makedirs(os.path.dirname(MODEL_OUTPUT_PATH), exist_ok=True)
    joblib.dump(model, MODEL_OUTPUT_PATH)
    print(f"Model saved → {MODEL_OUTPUT_PATH}")
    print(f"\nNext steps:")
    print(f"  1. Open ml/model_interface.py")
    print(f"  2. Uncomment the sklearn predict() section")
    print(f"  3. Set ML_MODEL_ENABLED = True in config.py")


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("\n🤖 Rehab Robot — Model Training\n")

    # 1. Load
    df = load_data()
    if USING_KAGGLE_DATA:
        df = apply_kaggle_mapping(df)

    # 2. Validate + explore
    df = validate_and_explore(df)

    # 3. Train
    model, feature_names = train(df)

    # 4. Visualise
    plot_feature_importance(model, feature_names)

    # 5. Save
    save_model(model)

    print("\nDone. ✓")


# =============================================================================
# WHY RANDOM FOREST FOR THIS PROJECT
# (detailed explanation — read this when you start your ML work)
# =============================================================================
#
# A Random Forest is an ENSEMBLE of decision trees. Each tree independently
# decides a recommendation. The forest votes and averages those decisions.
# This makes it robust: if one tree is wrong, the others compensate.
#
# Why not simpler models (Linear Regression, SVM)?
# ─────────────────────────────────────────────────
# Linear Regression assumes the relationship between features and output is
# a straight line. Patient physiology is NOT linear. A 10 BPM HR rise from
# 80→90 means something very different than from 110→120.
# Random Forests can model these non-linear boundaries naturally.
#
# Why not Neural Networks?
# ─────────────────────────
# Neural networks need a LOT of data (thousands of samples) to outperform
# tree-based methods. You'll have hundreds of sessions at most. Random Forests
# perform very well on small tabular datasets (structured rows/columns).
# Also: Random Forests are interpretable — feature_importances_ tells you
# EXACTLY what the model is using to make decisions. With a neural network,
# you can't easily explain why it recommended a particular angle. For a
# medical device, explainability matters.
#
# Why not Gradient Boosting (XGBoost)?
# ─────────────────────────────────────
# Gradient Boosting often achieves better raw accuracy than Random Forest
# on structured data. But it requires careful hyperparameter tuning (learning
# rate, tree depth, n_estimators) to avoid overfitting on small datasets.
# Random Forest is more forgiving out of the box. Once you have more data
# and experience, switching to XGBoost is a good upgrade.
#
# What you should experiment with:
# ──────────────────────────────────
# 1. XGBoostRegressor / GradientBoostingRegressor (often slightly better)
# 2. Increase n_estimators until test MAE stops improving
# 3. Use GridSearchCV to tune max_depth and min_samples_leaf
# 4. Try training two separate models: one for max_angle, one for speed
#    (multi-output RF works, but separate models sometimes perform better)
#
# =============================================================================