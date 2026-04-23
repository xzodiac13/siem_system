# main.py
import pandas as pd
import time
from collector import collect_metrics
from preprocessing import preprocess_data
from anomaly_detector import detect_anomalies_with_feature

data = []

while True:
    metrics = collect_metrics()
    data.append(metrics)

    df = pd.DataFrame(data)
    df.to_csv("data/metrics.csv", index=False)

    # Нормализация данных для модели
    _, scaled = preprocess_data("data/metrics.csv")
    
    # Обнаружение аномалий с указанием признака
    df = detect_anomalies_with_feature(df)

    df.to_csv("data/metrics.csv", index=False)
    time.sleep(2)