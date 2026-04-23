# anomaly_detector.py
from sklearn.ensemble import IsolationForest
import pandas as pd

def detect_anomalies_with_feature(df):
    features = ["cpu", "ram", "disk", "network"]
    feature_scores = {}
    predictions = []
    features_anomaly = []

    # Вычисляем score для каждого признака отдельно
    for f in features:
        model = IsolationForest(contamination=0.05, random_state=42)
        model.fit(df[[f]])
        feature_scores[f] = model.decision_function(df[[f]])
    
    for i in range(len(df)):
        # Определяем наиболее аномальный признак
        scores = {f: feature_scores[f][i] for f in features}
        min_feature = min(scores, key=scores.get)
        features_anomaly.append(min_feature)
        # Если хоть один score < 0, это аномалия
        if any(score < 0 for score in scores.values()):
            predictions.append(-1)
        else:
            predictions.append(1)

    df["anomaly"] = predictions
    df["score"] = [min([feature_scores[f][i] for f in features]) for i in range(len(df))]
    df["feature"] = features_anomaly

    return df