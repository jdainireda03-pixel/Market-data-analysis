"""Chargement et préparation des données de marché."""

from pathlib import Path
from typing import Dict
import pandas as pd


def load_market_data(csv_path: str | Path) -> pd.DataFrame:
    """Charge le CSV des relevés et convertit les dates en datetime trié."""
    df = pd.read_csv(csv_path)
    df["date"] = pd.to_datetime(df["date"])
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    df = df.sort_values(["asset", "date"]).reset_index(drop=True)
    return df


def split_by_asset(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Découpe le DataFrame global en un dictionnaire {actif: DataFrame trié}."""
    return {
        str(asset): group.sort_values("date").reset_index(drop=True)
        for asset, group in df.groupby("asset")
    }
