"""Chargement unifié des données de marché (source 'sample' par défaut ou 'yahoo')."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from data.generate_sample_data import DEFAULT_OUTPUT_PATH, generate_sample_market_data
from src.models import REQUIRED_COLUMNS
from src.yahoo_source import DEFAULT_CACHE_DIR, YahooSourceError, fetch_yahoo

logger = logging.getLogger(__name__)

DEFAULT_SAMPLE_PATH: Path = DEFAULT_OUTPUT_PATH
DEFAULT_YAHOO_TICKERS: tuple[str, ...] = ("AAPL", "MSFT", "GOOGL")


def _standardize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Colonnes manquantes dans les données : {missing_cols}")

    out = df.loc[:, list(REQUIRED_COLUMNS)].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
    out["asset"] = out["asset"].astype(str).str.strip().str.upper()
    out["price"] = pd.to_numeric(out["price"], errors="coerce").astype(float)
    out["volume"] = pd.to_numeric(out["volume"], errors="coerce").astype(float)
    out = out.sort_values(["asset", "date"]).reset_index(drop=True)
    return out


def load_sample_data(filepath: str | Path = DEFAULT_SAMPLE_PATH) -> pd.DataFrame:
    """Charge le jeu fictif CSV (le génère s'il s'agit du chemin par défaut manquant)."""
    path = Path(filepath)
    if not path.exists():
        if path.resolve() == DEFAULT_SAMPLE_PATH.resolve():
            generate_sample_market_data(output_path=path)
        else:
            raise FileNotFoundError(f"Fichier de données introuvable : {path}")

    raw = pd.read_csv(path)
    return _standardize_dataframe(raw)


def load_market_data_with_info(
    source: str = "sample",
    filepath: str | Path = DEFAULT_SAMPLE_PATH,
    tickers: str | Iterable[str] | None = None,
    period: str = "6mo",
    interval: str = "1d",
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
    use_cache: bool = True,
    force_refresh: bool = False,
    fallback_to_sample: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Charge les données et retourne également les métadonnées d'exécution (source effective, repli)."""
    normalized_source = source.strip().lower()
    if normalized_source not in {"sample", "yahoo"}:
        raise ValueError(f"Source inconnue '{source}'. Valeurs attendues : 'sample' ou 'yahoo'.")

    if normalized_source == "sample":
        df = load_sample_data(filepath=filepath)
        return df, {"requested_source": "sample", "effective_source": "sample", "fallback_reason": None}

    target_tickers = DEFAULT_YAHOO_TICKERS if tickers is None else tickers
    try:
        df_yahoo = fetch_yahoo(
            tickers=target_tickers,
            period=period,
            interval=interval,
            cache_dir=cache_dir,
            use_cache=use_cache,
            force_refresh=force_refresh,
        )
        return (
            _standardize_dataframe(df_yahoo),
            {"requested_source": "yahoo", "effective_source": "yahoo", "fallback_reason": None},
        )
    except YahooSourceError as exc:
        if not fallback_to_sample:
            raise
        logger.warning("Repli sur le jeu fictif ('sample') suite à une erreur Yahoo : %s", exc)
        df_sample = load_sample_data(filepath=filepath)
        return (
            df_sample,
            {
                "requested_source": "yahoo",
                "effective_source": "sample",
                "fallback_reason": str(exc),
            },
        )


def load_market_data(
    source: str = "sample",
    filepath: str | Path = DEFAULT_SAMPLE_PATH,
    tickers: str | Iterable[str] | None = None,
    period: str = "6mo",
    interval: str = "1d",
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
    use_cache: bool = True,
    force_refresh: bool = False,
    fallback_to_sample: bool = True,
) -> pd.DataFrame:
    """Charge les données de marché au format unifié `date, asset, price, volume`."""
    df, _ = load_market_data_with_info(
        source=source,
        filepath=filepath,
        tickers=tickers,
        period=period,
        interval=interval,
        cache_dir=cache_dir,
        use_cache=use_cache,
        force_refresh=force_refresh,
        fallback_to_sample=fallback_to_sample,
    )
    return df
