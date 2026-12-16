"""Chargement sample/Yahoo avec cache par ticker et repli hors ligne."""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Dict, Iterable

import pandas as pd

from data.generate_sample_data import generate_market_data
from src.yahoo_source import (
    CANONICAL_COLUMNS,
    YFRateLimitError,
    YahooDataError,
    fetch_yahoo,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SAMPLE_CSV = PROJECT_ROOT / "data" / "market_data.csv"
DEFAULT_CACHE_DIR = PROJECT_ROOT / "data" / "cache"


def _symbols(tickers: str | Iterable[str] | None) -> list[str]:
    if isinstance(tickers, str):
        values = tickers.replace(",", " ").split()
    else:
        values = list(tickers or [])
    symbols = list(dict.fromkeys(str(value).strip().upper() for value in values if str(value).strip()))
    if not symbols:
        raise ValueError("Fournissez au moins un ticker lorsque source='yahoo'.")
    return symbols


def _cache_path(cache_dir: Path, ticker: str) -> Path:
    invalid = '<>:"/\\|?*'
    filename = "".join("_" if character in invalid else character for character in ticker)
    return cache_dir / f"{filename}.csv"


def _read_cache(cache_dir: Path, tickers: list[str]) -> tuple[pd.DataFrame, set[str]]:
    frames: list[pd.DataFrame] = []
    found: set[str] = set()
    for ticker in tickers:
        path = _cache_path(cache_dir, ticker)
        if not path.is_file():
            continue
        try:
            cached = pd.read_csv(path, parse_dates=["date"])
            if not cached.empty and set(CANONICAL_COLUMNS).issubset(cached.columns):
                frames.append(cached[CANONICAL_COLUMNS])
                found.add(ticker)
        except (OSError, ValueError, pd.errors.ParserError):
            continue
    if not frames:
        return pd.DataFrame(columns=CANONICAL_COLUMNS), found
    data = pd.concat(frames, ignore_index=True)
    return data.sort_values(["asset", "date"]).reset_index(drop=True), found


def _write_cache(data: pd.DataFrame, cache_dir: Path, tickers: list[str]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    for ticker in tickers:
        rows = data.loc[data["asset"].astype(str).str.upper() == ticker, CANONICAL_COLUMNS]
        if not rows.empty:
            rows.to_csv(
                _cache_path(cache_dir, ticker), index=False, date_format="%Y-%m-%d %H:%M:%S"
            )


def _read_sample(csv_path: str | Path) -> pd.DataFrame:
    path = Path(csv_path)
    if not path.exists():
        generate_market_data(output_path=path)
    data = pd.read_csv(path, parse_dates=["date"])[CANONICAL_COLUMNS]
    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    data["volume"] = pd.to_numeric(data["volume"], errors="coerce")
    return data


def _fallback(
    reason: Exception,
    cached: pd.DataFrame,
    sample_path: str | Path,
) -> pd.DataFrame:
    if not cached.empty:
        warnings.warn(
            f"Yahoo Finance indisponible ({reason}); utilisation du cache.",
            RuntimeWarning,
            stacklevel=2,
        )
        return cached
    warnings.warn(
        f"Yahoo Finance indisponible ({reason}); utilisation des données fictives.",
        RuntimeWarning,
        stacklevel=2,
    )
    return _read_sample(sample_path)


def load_market_data(
    csv_path: str | Path | None = DEFAULT_SAMPLE_CSV,
    source: str = "sample",
    *,
    tickers: str | Iterable[str] | None = None,
    period: str = "9mo",
    interval: str = "1d",
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
    sample_path: str | Path = DEFAULT_SAMPLE_CSV,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Charge les relevés triés au format ``date, asset, price, volume``.

    ``source='sample'`` reste le défaut. Le mode Yahoo réutilise un cache
    complet sans réseau; ``force_refresh=True`` demande une actualisation.
    """
    normalized_source = source.strip().lower()
    if normalized_source == "sample":
        sample_file = csv_path if csv_path is not None else sample_path
        data = _read_sample(sample_file)
        return data.sort_values(["asset", "date"]).reset_index(drop=True)
    if normalized_source != "yahoo":
        raise ValueError("source doit valoir 'sample' ou 'yahoo'.")

    symbols = _symbols(tickers)
    cache_root = Path(cache_dir)
    cached, found = _read_cache(cache_root, symbols)
    if len(found) == len(symbols) and not force_refresh:
        return cached

    try:
        data = fetch_yahoo(symbols, period, interval)
    except YFRateLimitError as exc:
        return _fallback(exc, cached, sample_path)
    except YahooDataError as exc:
        return _fallback(exc, cached, sample_path)
    except Exception as exc:
        return _fallback(exc, cached, sample_path)

    _write_cache(data, cache_root, symbols)
    return data[CANONICAL_COLUMNS].sort_values(["asset", "date"]).reset_index(drop=True)


def split_by_asset(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Découpe le DataFrame global en ``{actif: DataFrame trié}``."""
    return {
        str(asset): group.sort_values("date").reset_index(drop=True)
        for asset, group in df.groupby("asset")
    }
