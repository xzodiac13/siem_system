# preprocessing.py
import pandas as pd
from sklearn.preprocessing import StandardScaler

def preprocess_data(path):
    df = pd.read_csv(path)
    df = df.dropna()

    features = df[["cpu", "ram", "disk", "network"]]

    scaler = StandardScaler()
    scaled = scaler.fit_transform(features)

    return df, scaled