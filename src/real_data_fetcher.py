"""Récupération de données de marché réelles via Yahoo Finance (yfinance)."""

from pathlib import Path
from typing import Iterable, List
import pandas as pd

from src.data_loader import load_market_data

DEFAULT_TICKERS: List[str] = ["AAPL", "MSFT", "GOOGL", "AMZN", "BTC-USD"]
DEFAULT_REAL_CSV = Path("data/real_market_data.csv")


def normalize_yfinance_frame(raw: pd.DataFrame, tickers: List[str], num_days: int = 120) -> pd.DataFrame:
    """Normalise la sortie de `yf.download` au format (date, asset, price, volume)."""
    if raw.empty:
        return pd.DataFrame(columns=["date", "asset", "price", "volume"])

    rows = []
    is_multi = isinstance(raw.columns, pd.MultiIndex)

    for ticker in tickers:
        if is_multi:
            if ticker not in raw.columns.get_level_values(0):
                continue
            sub = raw[ticker].dropna(subset=["Close"]).tail(num_days)
        else:
            sub = raw.dropna(subset=["Close"]).tail(num_days)

        for idx, row in sub.iterrows():
            dt = pd.to_datetime(idx).date().isoformat()
            price = round(float(row["Close"]), 4)
            vol_val = row.get("Volume", 0)
            volume = 0 if pd.isna(vol_val) else int(vol_val)
            rows.append(
                {
                    "date": dt,
                    "asset": ticker,
                    "price": price,
                    "volume": volume,
                }
            )

    df = pd.DataFrame(rows)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values(["asset", "date"]).reset_index(drop=True)
    return df


def fetch_real_market_data(
    tickers: Iterable[str] = DEFAULT_TICKERS,
    num_days: int = 120,
    period: str = "9mo",
    output_csv: Path | None = DEFAULT_REAL_CSV,
) -> pd.DataFrame:
    """Télécharge les `num_days` derniers relevés quotidiens via yfinance."""
    ticker_list = [t.strip().upper() for t in tickers if t.strip()]
    if not ticker_list:
        raise ValueError("La liste des tickers ne peut pas être vide.")

    df = load_market_data(
        source="yahoo",
        tickers=ticker_list,
        period=period,
        interval="1d",
        force_refresh=True,
    )
    if df.empty:
        raise ValueError(f"Aucune donnée retournée par Yahoo Finance pour : {ticker_list}")

    df = (
        df.sort_values(["asset", "date"])
        .groupby("asset", group_keys=False)
        .tail(num_days)
        .reset_index(drop=True)
    )

    if output_csv is not None:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_csv, index=False)

    return df
