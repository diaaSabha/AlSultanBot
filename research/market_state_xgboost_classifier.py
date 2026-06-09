from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

from research.market_state_constants import FEATURE_COLUMNS, MARKET_STATE_CLASSES
from research.market_state_dependencies import require_exact_dependencies


def train_xgboost_market_state_classifier(labeled_features: pd.DataFrame, random_state: int = 42):
    require_exact_dependencies()
    from xgboost import XGBClassifier

    df = labeled_features.copy().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    missing = [c for c in FEATURE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing XGBoost feature columns: {missing}")
    if "target_market_state" not in df.columns:
        raise ValueError("Missing target_market_state for XGBoost training")
    usable = df[df["target_market_state"].isin(MARKET_STATE_CLASSES)].copy()
    if usable["target_market_state"].nunique() < 2:
        raise ValueError("XGBoost requires at least two target market states")
    encoder = LabelEncoder()
    y = encoder.fit_transform(usable["target_market_state"])
    X = usable[FEATURE_COLUMNS].to_numpy(dtype=float)
    stratify = y if np.min(np.bincount(y)) >= 2 else None
    X_train, X_test, y_train, y_test, idx_train, idx_test = train_test_split(
        X,
        y,
        usable.index.to_numpy(),
        test_size=0.25,
        random_state=random_state,
        stratify=stratify,
    )
    model = XGBClassifier(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.045,
        subsample=0.85,
        colsample_bytree=0.85,
        objective="multi:softprob",
        eval_metric="mlogloss",
        reg_lambda=2.0,
        reg_alpha=0.25,
        random_state=random_state,
        n_jobs=1,
    )
    model.fit(X_train, y_train)
    pred_test = model.predict(X_test)
    accuracy = float(accuracy_score(y_test, pred_test))
    all_pred = model.predict(X)
    all_proba = model.predict_proba(X)
    predictions = usable[["symbol", "timeframe", "timestamp", "close", "target_market_state"]].copy()
    predictions["predicted_market_state"] = encoder.inverse_transform(all_pred)
    predictions["prediction_confidence"] = all_proba.max(axis=1)
    for class_idx, class_name in enumerate(encoder.classes_):
        predictions[f"xgb_prob_{class_name}"] = all_proba[:, class_idx]
    report = {
        "classifier_backend": "xgboost.XGBClassifier",
        "xgboost_required": True,
        "fallback_used": False,
        "validation_accuracy_percent": round(accuracy * 100.0, 6),
        "target_class_count": int(usable["target_market_state"].nunique()),
        "training_record_count": int(len(X_train)),
        "validation_record_count": int(len(X_test)),
        "classification_report": classification_report(y_test, pred_test, output_dict=True, zero_division=0),
    }
    return model, encoder, predictions, report
