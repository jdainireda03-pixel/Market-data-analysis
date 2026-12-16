"""Scénarios de validation et cas limites du backend (Exigences 1 à 4)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from data.generate_sample_data import ASSETS, NUM_DAYS
from src.analyzer import analyze_asset, analyze_market_data, get_symbolic_formulas
from src.data_loader import load_market_data
from src.signals import compare_thresholds, detect_signals_from_states, generate_signals
from src.validator import validate_market_data


def test_sample_data_120_rows_five_assets_valid_calendar() -> None:
    df = load_market_data(source="sample")
    assert set(df["asset"].unique()) == set(ASSETS)
    for asset in ASSETS:
        assert int((df["asset"] == asset).sum()) == NUM_DAYS

    report = validate_market_data(df, calendar_mode="calendar", expected_assets=ASSETS)
    assert report.is_valid is True
    assert report.total_rows == NUM_DAYS * len(ASSETS)
    assert report.invalid_prices == 0
    assert report.negative_volumes == 0
    assert report.duplicate_dates == 0
    assert report.missing_dates == 0
    assert report.empty_assets == []


def test_validator_rejects_empty_dataset_and_empty_asset() -> None:
    empty_report = validate_market_data(pd.DataFrame(columns=["date", "asset", "price", "volume"]))
    assert empty_report.is_valid is False
    assert empty_report.empty_dataset is True

    none_report = validate_market_data(None)
    assert none_report.is_valid is False
    assert none_report.empty_dataset is True

    df_partial = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=3, freq="D"),
            "asset": ["ALPHA", "ALPHA", "ALPHA"],
            "price": [100.0, 101.0, 102.0],
            "volume": [1000, 1100, 1200],
        }
    )
    missing_asset_report = validate_market_data(
        df_partial,
        calendar_mode="calendar",
        expected_assets=["ALPHA", "BETA"],
    )
    assert missing_asset_report.is_valid is False
    assert missing_asset_report.empty_assets == ["BETA"]


def test_validator_catches_price_volume_and_duplicates() -> None:
    df = pd.DataFrame(
        {
            "date": ["2026-01-01", "2026-01-01", "2026-01-02"],
            "asset": ["ALPHA", "ALPHA", "ALPHA"],
            "price": [100.0, -5.0, 102.0],
            "volume": [100, 200, -10],
        }
    )
    report = validate_market_data(df, calendar_mode="calendar")
    assert report.is_valid is False
    assert report.invalid_prices == 1
    assert report.negative_volumes == 1
    assert report.duplicate_dates == 1


def test_validator_calendar_mode_business_skips_weekends() -> None:
    # 2026-01-02 est un vendredi, 2026-01-05 est un lundi (samedi 3 et dimanche 4 absents)
    dates = pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-06"])
    df = pd.DataFrame(
        {
            "date": dates,
            "asset": ["AAPL", "AAPL", "AAPL"],
            "price": [180.0, 182.0, 181.5],
            "volume": [1_000_000, 0, 950_000],
        }
    )

    business_report = validate_market_data(df, calendar_mode="business")
    assert business_report.is_valid is True
    assert business_report.missing_dates == 0

    calendar_report = validate_market_data(df, calendar_mode="calendar")
    assert calendar_report.is_valid is False
    assert calendar_report.missing_dates == 2
    assert calendar_report.asset_details["AAPL"].missing_dates == ["2026-01-03", "2026-01-04"]


def test_short_series_produces_no_sma10_and_no_signals() -> None:
    df_short = pd.DataFrame(
        {
            "date": pd.date_range("2026-02-01", periods=7, freq="D"),
            "asset": ["ALPHA"] * 7,
            "price": [100.0, 102.0, 104.0, 106.0, 108.0, 110.0, 112.0],
            "volume": [1000] * 7,
        }
    )
    analyzed = analyze_market_data(df_short)
    assert analyzed["sma_10"].isna().all()
    assert analyzed["sma_5"].iloc[:4].isna().all()
    assert analyzed["sma_5"].iloc[4:].notna().all()

    enriched, events = generate_signals(analyzed, threshold=0.005)
    assert events == []
    assert (enriched["position"] == "NEUTRAL").all()


def test_prev_zero_flag_and_nan_edge_cases() -> None:
    df = pd.DataFrame(
        {
            "date": pd.date_range("2026-03-01", periods=5, freq="D"),
            "asset": ["TEST"] * 5,
            "price": [10.0, 0.0, 15.0, np.nan, 20.0],
            "volume": [100.0, 0.0, np.nan, 50.0, 0.0],
        }
    )
    analyzed = analyze_asset(df)
    # Ligne 0 : pas de valeur précédente -> prev_zero_flag=True, variation_pct=NaN
    assert bool(analyzed.loc[0, "prev_zero_flag"]) is True
    assert pd.isna(analyzed.loc[0, "variation_pct"])
    # Ligne 2 : valeur précédente nulle (0.0) -> prev_zero_flag=True, variation_pct=NaN
    assert bool(analyzed.loc[2, "prev_zero_flag"]) is True
    assert pd.isna(analyzed.loc[2, "variation_pct"])
    # Ligne 4 : valeur précédente NaN -> prev_zero_flag=True, variation_pct=NaN
    assert bool(analyzed.loc[4, "prev_zero_flag"]) is True
    assert pd.isna(analyzed.loc[4, "variation_pct"])
    # Ligne 1 : valeur précédente = 10.0 -> prev_zero_flag=False, variation_pct = -100%
    assert bool(analyzed.loc[1, "prev_zero_flag"]) is False
    assert analyzed.loc[1, "variation_pct"] == pytest.approx(-100.0)


def test_no_signal_on_first_defined_state_and_single_signal_on_above_above_above() -> None:
    # 1) Pas de faux signal BUY sur le premier état défini à la sortie des 9 jours NaN
    rising = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=14, freq="D"),
            "asset": ["ALPHA"] * 14,
            "price": [100.0 + i * 2.0 for i in range(14)],
            "volume": [1000] * 14,
        }
    )
    _, rising_events = generate_signals(rising, threshold=0.005)
    assert rising_events == []

    # 2) Scénario explicite NEUTRAL -> ABOVE -> ABOVE -> ABOVE : exactement 1 signal
    events_seq = detect_signals_from_states(
        states=["NEUTRAL", "ABOVE", "ABOVE", "ABOVE"],
        asset="ALPHA",
        threshold=0.005,
    )
    assert len(events_seq) == 1
    assert events_seq[0].action == "BUY"
    assert events_seq[0].previous_state == "NEUTRAL"
    assert events_seq[0].new_state == "ABOVE"

    # 3) Série complète de prix : plateau initial (NEUTRAL défini) puis hausse (ABOVE, ABOVE, ABOVE) -> 1 seul BUY
    plateau_then_rally = [100.0] * 11 + [105.0, 112.0, 120.0, 128.0, 136.0]
    df_rally = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-01", periods=len(plateau_then_rally), freq="D"),
            "asset": ["ALPHA"] * len(plateau_then_rally),
            "price": plateau_then_rally,
            "volume": [1000] * len(plateau_then_rally),
        }
    )
    enriched, rally_events = generate_signals(df_rally, threshold=0.005)
    above_count = int((enriched["position"] == "ABOVE").sum())
    assert above_count >= 3
    assert len(rally_events) == 1
    assert rally_events[0].action == "BUY"


def test_symbolic_formulas_and_compare_thresholds() -> None:
    formulas = get_symbolic_formulas()
    assert {"variation_abs", "variation_pct", "sma_5", "sma_10", "sma_spread"} <= set(formulas.keys())
    for entry in formulas.values():
        assert isinstance(entry["latex"], str) and len(entry["latex"]) > 0

    df = load_market_data(source="sample")
    comparison = compare_thresholds(df, threshold_1=0.005, threshold_2=0.02)
    assert len(comparison.summary_df) == len(ASSETS)
    assert len(comparison.signals_1) >= len(comparison.signals_2)
