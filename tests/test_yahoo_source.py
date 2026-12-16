"""Tests hors-ligne (mock) de src/yahoo_source.py et du repli dans src/data_loader.py."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from src import yahoo_source
from src.data_loader import load_market_data_with_info
from src.models import REQUIRED_COLUMNS
from src.yahoo_source import YahooEmptyDataError, YahooRateLimitError, fetch_yahoo


class MockYFRateLimitError(Exception):
    """Exception simulant yfinance.exceptions.YFRateLimitError (HTTP 429)."""


MockYFRateLimitError.__name__ = "YFRateLimitError"


def _build_multi_ticker_download_df() -> pd.DataFrame:
    dates = pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-06"])
    columns = pd.MultiIndex.from_tuples(
        [
            ("Adj Close", "AAPL"),
            ("Adj Close", "MSFT"),
            ("Close", "AAPL"),
            ("Close", "MSFT"),
            ("Volume", "AAPL"),
            ("Volume", "MSFT"),
        ]
    )
    data = [
        [180.5, 410.0, 181.0, 411.0, 1_000_000, 800_000],
        [182.0, 412.5, 182.5, 413.0, 1_200_000, 0],
        [181.0, 415.0, 181.5, 415.5, 950_000, 750_000],
    ]
    return pd.DataFrame(data, index=dates, columns=columns)


def test_fetch_yahoo_formats_multi_ticker_and_caches_csv(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mock_yf = MagicMock()
    mock_yf.download.return_value = _build_multi_ticker_download_df()
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    df = fetch_yahoo(
        tickers=["AAPL", "MSFT"],
        period="1mo",
        interval="1d",
        cache_dir=tmp_path,
    )

    mock_yf.download.assert_called_once()
    assert list(df.columns) == list(REQUIRED_COLUMNS)
    assert set(df["asset"].unique()) == {"AAPL", "MSFT"}
    assert len(df) == 6
    # Vérifie que le prix provient bien de Adj Close (180.5 et non Close 181.0)
    aapl_first = df[(df["asset"] == "AAPL") & (df["date"] == pd.Timestamp("2026-01-02"))]
    assert float(aapl_first["price"].iloc[0]) == pytest.approx(180.5)

    # Vérifie l'écriture du cache dans data/cache/<ticker>.csv
    assert (tmp_path / "AAPL.csv").exists()
    assert (tmp_path / "MSFT.csv").exists()


def test_fetch_yahoo_single_ticker_flat_dataframe(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dates = pd.to_datetime(["2026-01-02", "2026-01-05"])
    flat_df = pd.DataFrame(
        {
            "Open": [179.0, 181.0],
            "Close": [181.0, 183.0],
            "Adj Close": [180.25, 182.25],
            "Volume": [1_100_000, 900_000],
        },
        index=dates,
    )
    mock_yf = MagicMock()
    mock_yf.download.return_value = flat_df
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    df = fetch_yahoo("AAPL", period="5d", interval="1d", cache_dir=tmp_path)
    assert list(df.columns) == list(REQUIRED_COLUMNS)
    assert len(df) == 2
    assert df["price"].tolist() == [180.25, 182.25]


def test_fetch_yahoo_empty_dataframe_raises_explicit_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mock_yf = MagicMock()
    mock_yf.download.return_value = pd.DataFrame()
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    with pytest.raises(YahooEmptyDataError):
        fetch_yahoo(["AAPL"], period="1mo", interval="1d", cache_dir=tmp_path)


def test_fetch_yahoo_rate_limit_429_falls_back_to_cache(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Pré-remplit un cache avec des dates anciennes pour forcer l'appel réseau
    cached_csv = tmp_path / "AAPL.csv"
    pd.DataFrame(
        {
            "date": ["2025-12-01", "2025-12-02"],
            "asset": ["AAPL", "AAPL"],
            "price": [190.0, 191.5],
            "volume": [1_000_000, 1_100_000],
        }
    ).to_csv(cached_csv, index=False)

    mock_yf = MagicMock()
    mock_yf.download.side_effect = MockYFRateLimitError("HTTP 429 Too Many Requests")
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    df = fetch_yahoo(["AAPL"], period="1mo", interval="1d", cache_dir=tmp_path)
    mock_yf.download.assert_called_once()
    assert len(df) == 2
    assert df["asset"].tolist() == ["AAPL", "AAPL"]
    assert df["price"].tolist() == [190.0, 191.5]


def test_fetch_yahoo_real_yfinance_rate_limit_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from yfinance.exceptions import YFRateLimitError

    mock_yf = MagicMock()
    mock_yf.download.side_effect = YFRateLimitError()
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    with pytest.raises(YahooRateLimitError):
        fetch_yahoo(["AAPL"], period="1mo", interval="1d", cache_dir=tmp_path)


def test_fetch_yahoo_uses_fresh_cache_without_network_call(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    today = date.today()
    recent_day = today.strftime("%Y-%m-%d")
    prev_day = (today - timedelta(days=1)).strftime("%Y-%m-%d")
    pd.DataFrame(
        {
            "date": [prev_day, recent_day],
            "asset": ["AAPL", "AAPL"],
            "price": [200.0, 201.0],
            "volume": [500_000, 600_000],
        }
    ).to_csv(tmp_path / "AAPL.csv", index=False)

    mock_yf = MagicMock()
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    df = fetch_yahoo(["AAPL"], period="1mo", interval="1d", cache_dir=tmp_path)
    mock_yf.download.assert_not_called()
    assert len(df) == 2


def test_data_loader_yahoo_429_without_cache_falls_back_to_sample(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mock_yf = MagicMock()
    mock_yf.download.side_effect = MockYFRateLimitError("429 Rate Limit")
    monkeypatch.setattr(yahoo_source, "yf", mock_yf)

    df, info = load_market_data_with_info(
        source="yahoo",
        tickers=["AAPL"],
        cache_dir=tmp_path,
        fallback_to_sample=True,
    )
    assert info["requested_source"] == "yahoo"
    assert info["effective_source"] == "sample"
    assert "429" in str(info["fallback_reason"])
    assert set(df["asset"].unique()) == {"ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON"}
