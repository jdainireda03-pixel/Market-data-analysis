"""Téléchargement Yahoo et normalisation du format partagé."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

try:
    import yfinance as yf
    from yfinance.exceptions import YFRateLimitError
except ImportError:  # La source fictive reste utilisable sans yfinance.
    yf = None

    class YFRateLimitError(Exception):
        """Type de repli pour les environnements sans yfinance installé."""


CANONICAL_COLUMNS = ["date", "asset", "price", "volume"]


class YahooDataError(RuntimeError):
    """Yahoo a renvoyé un résultat vide ou inutilisable."""


def _normalize_tickers(tickers: str | Sequence[str]) -> list[str]:
    if isinstance(tickers, str):
        symbols = tickers.replace(",", " ").split()
    else:
        symbols = [str(ticker).strip() for ticker in tickers]
    normalized = list(dict.fromkeys(symbol.upper() for symbol in symbols if symbol))
    if not normalized:
        raise ValueError("Au moins un ticker Yahoo est requis.")
    return normalized


def _column_parts(column: object) -> tuple[str, ...]:
    values = column if isinstance(column, tuple) else (column,)
    return tuple(str(value).strip() for value in values)


def _field_series(
    raw: pd.DataFrame,
    ticker: str,
    field_names: Sequence[str],
    ticker_count: int,
) -> pd.Series | None:
    wanted = {field.lower() for field in field_names}
    matches: list[tuple[int, object]] = []
    for column in raw.columns:
        parts = _column_parts(column)
        normalized_parts = [part.lower() for part in parts]
        if not any(part in wanted for part in normalized_parts):
            continue
        if ticker_count == 1 or ticker.lower() in normalized_parts:
            priority = 0 if "adj close" in normalized_parts else 1
            matches.append((priority, column))
    if not matches:
        return None
    _, selected = min(matches, key=lambda item: item[0])
    value = raw[selected]
    return value.iloc[:, 0] if isinstance(value, pd.DataFrame) else value


def fetch_yahoo(
    tickers: str | Sequence[str],
    period: str,
    interval: str,
) -> pd.DataFrame:
    """Télécharge plusieurs symboles en un appel et retourne les colonnes canoniques.

    ``auto_adjust=True`` rend le champ ``Close`` ajusté des opérations sur titres.
    Si une réponse contient ``Adj Close``, ce champ est préféré.
    """
    symbols = _normalize_tickers(tickers)
    if not period or not interval:
        raise ValueError("period et interval doivent être renseignés.")
    if yf is None:
        raise YahooDataError("Installez les dépendances du projet pour utiliser Yahoo Finance.")

    try:
        raw = yf.download(
            tickers=symbols,
            period=period,
            interval=interval,
            auto_adjust=True,
            progress=False,
            group_by="column",
            threads=True,
        )
    except YFRateLimitError:
        raise
    except Exception as exc:
        if exc.__class__.__name__ == "YFRateLimitError":
            raise
        raise YahooDataError(f"Échec du téléchargement Yahoo Finance : {exc}") from exc

    if raw is None or not isinstance(raw, pd.DataFrame) or raw.empty:
        raise YahooDataError(
            "Yahoo Finance a renvoyé un jeu vide; vérifiez les tickers et réessayez."
        )

    frames: list[pd.DataFrame] = []
    for ticker in symbols:
        price = _field_series(raw, ticker, ("Adj Close", "Close"), len(symbols))
        if price is None:
            raise YahooDataError(f"Aucune clôture ajustée renvoyée pour {ticker}.")
        volume = _field_series(raw, ticker, ("Volume",), len(symbols))
        if volume is None:
            volume_values = pd.Series(0, index=raw.index, dtype="float64")
        else:
            volume_values = pd.Series(
                pd.to_numeric(volume.to_numpy(), errors="coerce"), index=raw.index
            ).fillna(0)

        dates = pd.DatetimeIndex(pd.to_datetime(raw.index, errors="coerce"))
        if dates.tz is not None:
            dates = dates.tz_localize(None)
        part = pd.DataFrame(
            {
                "date": dates,
                "asset": ticker,
                "price": pd.to_numeric(price.to_numpy(), errors="coerce"),
                "volume": volume_values.to_numpy(),
            }
        )
        part = part.loc[part["price"].notna()].copy()
        if part.empty:
            raise YahooDataError(f"Aucune ligne avec clôture ajustée renvoyée pour {ticker}.")
        frames.append(part)

    result = pd.concat(frames, ignore_index=True)[CANONICAL_COLUMNS]
    if result.empty:
        raise YahooDataError("Yahoo Finance n'a renvoyé aucune clôture ajustée exploitable.")
    return result.sort_values(["asset", "date"]).reset_index(drop=True)
