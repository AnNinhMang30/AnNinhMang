"""Làm sạch dữ liệu, tạo nhãn, chia train / validation / test."""
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")
DROP = ["id", "Flow ID", "Src IP", "Dst IP", "Src Port", "Dst Port", "Attempted Category"]


def main():
    files = sorted(RAW.glob("*.csv"))
    if not files:
        raise SystemExit("Chưa có file CSV trong data/raw/")
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df = df.drop(columns=DROP, errors="ignore")
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="mixed")

    normal = (df["Label"] == "BENIGN") | df["Label"].str.contains("Attempted")
    df["y"] = (~normal).astype(int)

    is_scan = df["Label"].str.contains("portscan", case=False)
    unseen, df = df[is_scan], df[~is_scan]

    df = df.sort_values("Timestamp")
    g = df.groupby([df["Timestamp"].dt.date, df["Label"]])
    pos = g.cumcount() / g["Label"].transform("size")
    df["split"] = np.select([pos < 0.6, pos < 0.8], ["train", "val"], "test")

    features = df.columns.difference(["Timestamp", "Label", "y", "split"])
    df = df.drop_duplicates(subset=list(features))

    OUT.mkdir(parents=True, exist_ok=True)
    for name, part in df.groupby("split"):
        part.drop(columns=["Timestamp", "split"]).to_csv(OUT / f"{name}.csv", index=False)
    unseen.drop(columns="Timestamp").to_csv(OUT / "unseen.csv", index=False)
    print(df.groupby(["split", "y"]).size())


if __name__ == "__main__":
    main()
