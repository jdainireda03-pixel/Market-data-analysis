"""Collecte de données boursières via yfinance, mise en cache CSV et gestion des erreurs."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from pathlib import Path
import re
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

try:
    import yfinance as yf
    from yfinance.exceptions import YFRateLimitError as _YFRateLimitError
except ImportError:  # pragma: no cover - géré dynamiquement ou via mock
    yf = None  # type: ignore[assignment]
    _YFRateLimitError = None  # type: ignore[assignment,misc]

from src.models import REQUIRED_COLUMNS

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = PROJECT_ROOT / "data" / "cache"


class YahooSourceError(RuntimeError):
    """Erreur générique liée à la collecte Yahoo Finance."""


class YahooRateLimitError(YahooSourceError):
    """Erreur levée lorsque Yahoo Finance renvoie une limite de requêtes (HTTP 429)."""


class YahooEmptyDataError(YahooSourceError):
    """Erreur levée lorsque Yahoo Finance renvoie un DataFrame vide ou sans prix valides."""


def _normalize_tickers(tickers: str | Iterable[str]) -> list[str]:
    if isinstance(tickers, str):
        raw_items = re.split(r"[\s,;]+", tickers.strip())
    elif isinstance(tickers, Iterable):
        raw_items = [str(item).strip() for item in tickers]
    else:
        raise ValueError("Le paramètre 'tickers' doit être une chaîne ou un itérable.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        sym = item.strip().upper()
        if sym and sym not in seen:
            cleaned.append(sym)
            seen.add(sym)

    if not cleaned:
        raise ValueError("Aucun ticker valide fourni pour la source Yahoo.")
    return cleaned


def _safe_cache_filename(ticker: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", ticker.upper())
    return f"{safe}.csv"


def _get_cache_path(ticker: str, cache_dir: Path) -> Path:
    return cache_dir / _safe_cache_filename(ticker)


def _is_rate_limit_exception(exc: Exception) -> bool:
    if _YFRateLimitError is not None and isinstance(exc, _YFRateLimitError):
        return True
    exc_name = type(exc).__name__.lower()
    exc_msg = str(exc).lower()
    return (
        "yfratelimiterror" in exc_name
        or "ratelimit" in exc_name
        or "429" in exc_msg
        or "too many requests" in exc_msg
        or "rate limit" in exc_msg
    )


def _latest_expected_trading_day(today: date | None = None) -> date:
    """Retourne le dernier jour ouvré précédent (ou aujourd'hui si jour ouvré)."""
    ref = today or date.today()
    # Sur les barres journalières, la clôture du jour même peut ne pas encore être publiée
    # avant la fin de séance : on considère le cache à jour s'il couvre jusqu'au dernier jour ouvré passé.
    candidate = ref - timedelta(days=1)
    while candidate.weekday() >= 5:  # 5=samedi, 6=dimanche
        candidate -= timedelta(days=1)
    return candidate


def _load_ticker_cache(ticker: str, cache_dir: Path) -> pd.DataFrame | None:
    path = _get_cache_path(ticker, cache_dir)
    if not path.exists() or path.stat().st_size == 0:
        return None
    df = pd.read_csv(path)
    if df.empty or not set(REQUIRED_COLUMNS).issubset(df.columns):
        return None
    df = df.loc[:, list(REQUIRED_COLUMNS)].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["asset"] = df["asset"].astype(str).str.strip().str.upper()
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    return df


def _save_ticker_cache(ticker: str, df_ticker: pd.DataFrame, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = _get_cache_path(ticker, cache_dir)

    incoming = df_ticker.loc[:, list(REQUIRED_COLUMNS)].copy()
    incoming["date"] = pd.to_datetime(incoming["date"]).dt.normalize()

    existing = _load_ticker_cache(ticker, cache_dir)
    if existing is not None and not existing.empty:
        # Fusionne les barres passées en cache avec les nouvelles barres (les plus récentes priment)
        merged = pd.concat([existing, incoming], ignore_index=True)
        merged = merged.drop_duplicates(subset=["asset", "date"], keep="last")
        merged = merged.sort_values("date").reset_index(drop=True)
    else:
        merged = incoming.drop_duplicates(subset=["asset", "date"], keep="last")
        merged = merged.sort_values("date").reset_index(drop=True)

    to_write = merged.copy()
    to_write["date"] = to_write["date"].dt.strftime("%Y-%m-%d")
    to_write.to_csv(path, index=False)
    return path


def _is_cache_fresh(df_cached: pd.DataFrame | None, interval: str) -> bool:
    if df_cached is None or df_cached.empty:
        return False
    if interval != "1d":
        return False
    max_dt = pd.to_datetime(df_cached["date"]).max()
    if pd.isna(max_dt):
        return False
    return max_dt.date() >= _latest_expected_trading_day()


def _extract_single_ticker_frame(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Convertit un DataFrame OHLCV mono-ticker vers date, asset, price, volume."""
    if raw is None or raw.empty:
        return pd.DataFrame(columns=list(REQUIRED_COLUMNS))

    frame = raw.copy()
    if "Date" in frame.columns:
        dates = pd.to_datetime(frame["Date"], errors="coerce")
    elif "Datetime" in frame.columns:
        dates = pd.to_datetime(frame["Datetime"], errors="coerce")
    else:
        dates = pd.to_datetime(frame.index, errors="coerce")

    if getattr(dates, "tz", None) is not None:
        dates = dates.tz_localize(None)

    # Priorité à la clôture ajustée (Adj Close), sinon Close (ex. auto_adjust=True)
    price_col = None
    for candidate in ("Adj Close", "Adj_Close", "Close"):
        if candidate in frame.columns and not frame[candidate].isna().all():
            price_col = candidate
            break
    if price_col is None:
        return pd.DataFrame(columns=list(REQUIRED_COLUMNS))

    prices = pd.to_numeric(frame[price_col], errors="coerce")
    if "Volume" in frame.columns:
        volumes = pd.to_numeric(frame["Volume"], errors="coerce")
    else:
        volumes = pd.Series(np.nan, index=frame.index, dtype=float)

    out = pd.DataFrame(
        {
            "date": pd.Series(dates).dt.normalize().values,
            "asset": ticker.upper(),
            "price": prices.astype(float).values,
            "volume": volumes.astype(float).values,
        }
    )
    out = out.dropna(subset=["date"])
    return out


def normalize_yahoo_dataframe(raw: pd.DataFrame, tickers: Sequence[str]) -> pd.DataFrame:
    """Convertit la sortie brute de yf.download() vers date, asset, price, volume."""
    if raw is None or raw.empty:
        raise YahooEmptyDataError("yf.download() a retourné un DataFrame vide.")

    parts: list[pd.DataFrame] = []

    if isinstance(raw.columns, pd.MultiIndex):
        level0 = {str(v) for v in raw.columns.get_level_values(0)}
        level1 = {str(v) for v in raw.columns.get_level_values(1)}
        price_fields = {"Open", "High", "Low", "Close", "Adj Close", "Volume"}

        if level0 & price_fields:
            # Format (Champ, Ticker), ex. yf.download(..., group_by="column")
            for ticker in tickers:
                if ticker in level1:
                    sub = raw.xs(ticker, axis=1, level=1)
                    part = _extract_single_ticker_frame(sub, ticker)
                    if not part.empty:
                        parts.append(part)
        else:
            # Format (Ticker, Champ), ex. yf.download(..., group_by="ticker")
            for ticker in tickers:
                if ticker in level0:
                    sub = raw[ticker]
                    part = _extract_single_ticker_frame(sub, ticker)
                    if not part.empty:
                        parts.append(part)
    else:
        # Format mono-niveau (un seul ticker demandé)
        target_ticker = tickers[0]
        part = _extract_single_ticker_frame(raw, target_ticker)
        if not part.empty:
            parts.append(part)

    if not parts:
        raise YahooEmptyDataError(
            "yf.download() n'a fourni aucune donnée exploitable (colonnes ou prix manquants)."
        )

    combined = pd.concat(parts, ignore_index=True)
    if combined.empty or combined["price"].isna().all():
        raise YahooEmptyDataError(
            "yf.download() a retourné uniquement des valeurs de prix manquantes (NaN)."
        )

    combined = combined.drop_duplicates(subset=["asset", "date"], keep="last")
    combined = combined.sort_values(["asset", "date"]).reset_index(drop=True)
    return combined.loc[:, list(REQUIRED_COLUMNS)]


def _load_all_from_cache(tickers: Sequence[str], cache_dir: Path) -> pd.DataFrame | None:
    cached_parts: list[pd.DataFrame] = []
    for ticker in tickers:
        cached = _load_ticker_cache(ticker, cache_dir)
        if cached is None or cached.empty:
            return None
        cached_parts.append(cached)
    if not cached_parts:
        return None
    df = pd.concat(cached_parts, ignore_index=True)
    return df.sort_values(["asset", "date"]).reset_index(drop=True)


def fetch_yahoo(
    tickers: str | Iterable[str],
    period: str = "6mo",
    interval: str = "1d",
    cache_dir: str | Path = DEFAULT_CACHE_DIR,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Récupère plusieurs symboles Yahoo en un seul appel yf.download() et met en cache.

    Paramètres
    ----------
    tickers : str | Iterable[str]
        Symbole(s) boursier(s), ex. ["AAPL", "MSFT"] ou "AAPL,MSFT".
    period : str
        Période yfinance (ex. "6mo", "1y").
    interval : str
        Intervalle yfinance (ex. "1d").
    cache_dir : str | Path
        Dossier de cache CSV par ticker (`data/cache/<ticker>.csv`).
    use_cache : bool
        Si True, utilise le cache lorsqu'il est à jour et en repli en cas d'erreur.
    force_refresh : bool
        Si True, force un appel réseau même si le cache local semble à jour.
    """
    ticker_list = _normalize_tickers(tickers)
    cache_path = Path(cache_dir)

    if use_cache and not force_refresh:
        fresh_parts: list[pd.DataFrame] = []
        all_fresh = True
        for ticker in ticker_list:
            cached_df = _load_ticker_cache(ticker, cache_path)
            if _is_cache_fresh(cached_df, interval) and cached_df is not None:
                fresh_parts.append(cached_df)
            else:
                all_fresh = False
                break
        if all_fresh and fresh_parts:
            logger.info("Chargement complet depuis le cache Yahoo (%s).", ", ".join(ticker_list))
            df_cached = pd.concat(fresh_parts, ignore_index=True)
            return df_cached.sort_values(["asset", "date"]).reset_index(drop=True)

    if yf is None:
        if use_cache:
            fallback = _load_all_from_cache(ticker_list, cache_path)
            if fallback is not None:
                return fallback
        raise YahooSourceError("Le package 'yfinance' n'est pas installé.")

    try:
        download_arg: str | list[str] = ticker_list[0] if len(ticker_list) == 1 else ticker_list
        raw = yf.download(
            tickers=download_arg,
            period=period,
            interval=interval,
            auto_adjust=False,
            progress=False,
        )
        normalized = normalize_yahoo_dataframe(raw, ticker_list)
    except YahooEmptyDataError as exc:
        if use_cache:
            fallback = _load_all_from_cache(ticker_list, cache_path)
            if fallback is not None:
                logger.warning("Réponse Yahoo vide (%s) : repli sur le cache local.", exc)
                return fallback
        raise
    except Exception as exc:
        if _is_rate_limit_exception(exc):
            if use_cache:
                fallback = _load_all_from_cache(ticker_list, cache_path)
                if fallback is not None:
                    logger.warning("Limite Yahoo 429 (%s) : repli sur le cache local.", exc)
                    return fallback
            raise YahooRateLimitError(
                f"Limite de requêtes Yahoo Finance atteinte (HTTP 429) : {exc}"
            ) from exc
        if use_cache:
            fallback = _load_all_from_cache(ticker_list, cache_path)
            if fallback is not None:
                logger.warning("Erreur Yahoo (%s) : repli sur le cache local.", exc)
                return fallback
        raise YahooSourceError(f"Échec de la collecte Yahoo Finance : {exc}") from exc

    # Sauvegarde du cache par ticker pour éviter de retélécharger l'historique
    if use_cache:
        persisted_parts: list[pd.DataFrame] = []
        for ticker in ticker_list:
            sub = normalized[normalized["asset"] == ticker]
            if not sub.empty:
                _save_ticker_cache(ticker, sub, cache_path)
                loaded = _load_ticker_cache(ticker, cache_path)
                persisted_parts.append(loaded if loaded is not None else sub)
        if persisted_parts:
            merged_all = pd.concat(persisted_parts, ignore_index=True)
            return merged_all.sort_values(["asset", "date"]).reset_index(drop=True)

    return normalized
