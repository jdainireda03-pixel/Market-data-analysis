"""Tests couvrant les exigences et les scénarios de validation."""

from datetime import date, timedelta
import pandas as pd

from src.analyzer import compute_indicators
from src.real_data_fetcher import normalize_yfinance_frame
from src.signals import compare_thresholds, detect_signals
from src.validator import validate_asset_series


def _make_series(prices, start=date(2026, 1, 1)):
    return pd.DataFrame(
        {
            "date": [start + timedelta(days=i) for i in range(len(prices))],
            "asset": ["ALPHA"] * len(prices),
            "price": prices,
            "volume": [1000] * len(prices),
        }
    )


def test_short_series_produces_no_sma10():
    """Scénario de validation 1 : une série < 10 valeurs ne produit pas de SMA10."""
    df = _make_series([10, 11, 12, 13, 14, 15, 16, 17, 18])  # 9 observations
    result = compute_indicators(df)
    assert result["sma_5"].notna().sum() == 5
    assert result["sma_10"].isna().all()


def test_no_duplicate_alerts_without_signal_change():
    """Scénario de validation 2 : deux jours sans changement de signal ne créent pas deux alertes."""
    # La série part d'un état neutre, passe au-dessus, puis y reste sans répéter l'alerte.
    prices = [100] * 10 + [110, 120, 130, 140, 150]
    df = compute_indicators(_make_series(prices))
    signals = detect_signals(df, asset="ALPHA", threshold=0.0)
    assert len(signals) == 1
    assert signals[0].signal_type == "BUY"


def test_first_defined_state_does_not_emit_a_signal():
    """Un premier état ABOVE défini établit la référence sans envoyer d'alerte."""
    df = compute_indicators(_make_series([100 + i * 2 for i in range(15)]))
    assert detect_signals(df, asset="ALPHA", threshold=0.0) == []


def test_previous_zero_price_handling():
    """Exigence 2 : une valeur précédente nulle est signalée sans division par zéro."""
    df = _make_series([0.0, 100.0, 110.0])
    result = compute_indicators(df)
    assert bool(result.loc[1, "prev_zero_flag"]) is True
    assert pd.isna(result.loc[1, "variation_pct"])
    assert round(float(result.loc[2, "variation_pct"]), 2) == 0.10


def test_validator_detects_missing_dates_and_invalid_values():
    """Exigence 1 : détection des trous calendaires et valeurs invalides."""
    df = pd.DataFrame(
        {
            "date": [date(2026, 1, 1), date(2026, 1, 3)],  # 2026-01-02 manquant
            "asset": ["ALPHA", "ALPHA"],
            "price": [100.0, -5.0],
            "volume": [500, -10],
        }
    )
    report = validate_asset_series(df, asset="ALPHA", expected_rows=3)
    assert report.is_valid is False
    assert report.invalid_prices_count == 1
    assert report.invalid_volumes_count == 1
    assert report.missing_dates == [date(2026, 1, 2)]


def test_compare_thresholds():
    """Exigence 4 : comparaison des signaux sous deux seuils."""
    prices = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 108, 107, 106, 105, 104]
    df = compute_indicators(_make_series(prices))
    comp = compare_thresholds(df, asset="ALPHA", threshold_1=0.0, threshold_2=0.05)
    assert comp.count_1 >= comp.count_2


def test_validator_ignores_weekends_when_enabled():
    """Les week-ends ne sont pas comptés comme des trous pour les données boursières réelles."""
    # 2026-01-02 est un vendredi, 2026-01-05 est un lundi
    df = pd.DataFrame(
        {
            "date": [date(2026, 1, 2), date(2026, 1, 5)],
            "asset": ["AAPL", "AAPL"],
            "price": [180.0, 182.0],
            "volume": [10000, 12000],
        }
    )
    report = validate_asset_series(df, asset="AAPL", expected_rows=2, ignore_weekends=True)
    assert report.is_valid is True
    assert report.missing_dates == []


def test_validator_business_calendar_ignores_weekends():
    """Le mode business ne signale pas le samedi et dimanche comme des trous."""
    df = pd.DataFrame(
        {
            "date": [date(2026, 1, 2), date(2026, 1, 5)],
            "asset": ["AAPL", "AAPL"],
            "price": [180.0, 182.0],
            "volume": [10000, 12000],
        }
    )
    report = validate_asset_series(df, asset="AAPL", expected_rows=2, calendar_mode="business")
    assert report.is_valid is True
    assert report.missing_dates == []


def test_empty_series_is_rejected():
    """Une série vide est invalide même lorsque ses colonnes sont présentes."""
    df = pd.DataFrame(columns=["date", "asset", "price", "volume"])
    report = validate_asset_series(df, asset="ALPHA")
    assert report.is_valid is False
    assert report.total_rows == 0


def test_normalize_yfinance_frame():
    """Vérifie la normalisation d'un DataFrame MultiIndex issu de yfinance."""
    idx = pd.to_datetime(["2026-01-02", "2026-01-05"])
    cols = pd.MultiIndex.from_product([["AAPL"], ["Close", "Volume"]])
    raw = pd.DataFrame([[180.5, 1000], [182.0, 1500]], index=idx, columns=cols)
    df = normalize_yfinance_frame(raw, tickers=["AAPL"], num_days=120)
    assert list(df.columns) == ["date", "asset", "price", "volume"]
    assert len(df) == 2
    assert df.loc[0, "asset"] == "AAPL"
    assert df.loc[1, "price"] == 182.0
