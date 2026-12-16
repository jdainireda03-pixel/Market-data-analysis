"""Tests unitaires pour les modules de la Personne B (visualizer, exporter, alerter)."""

from datetime import date, timedelta
import pandas as pd

from src.alerter import send_signal_alerts
from src.analyzer import compute_indicators
from src.exporter import (
    compute_descriptive_stats,
    export_descriptive_report,
    export_html_report,
    export_signals_csv,
)
from src.models import SignalEvent, ThresholdComparison
from src.visualizer import (
    build_price_sma_chart,
    build_threshold_comparison_chart,
    export_illustrated_chart,
)


def _sample_df_and_signals():
    prices = [100 + i for i in range(15)]
    df = pd.DataFrame(
        {
            "date": [date(2026, 1, 1) + timedelta(days=i) for i in range(len(prices))],
            "asset": ["ALPHA"] * len(prices),
            "price": prices,
            "volume": [2000] * len(prices),
        }
    )
    df = compute_indicators(df)
    signals = [
        SignalEvent(
            date=date(2026, 1, 10),
            asset="ALPHA",
            signal_type="BUY",
            sma_short=107.0,
            sma_long=104.5,
            spread_pct=0.0239,
            threshold=0.0,
        )
    ]
    comp = ThresholdComparison(
        asset="ALPHA",
        threshold_1=0.0,
        threshold_2=0.01,
        signals_1=signals,
        signals_2=signals,
    )
    return df, signals, comp


def test_visualizer_builds_plotly_figures_and_png(tmp_path):
    df, signals, comp = _sample_df_and_signals()
    fig_price = build_price_sma_chart(df, "ALPHA", signals)
    assert len(fig_price.data) >= 4

    fig_comp = build_threshold_comparison_chart(comp)
    assert len(fig_comp.data) == 1

    png_path = export_illustrated_chart(df, "ALPHA", signals, tmp_path / "chart.png")
    assert png_path.exists()
    assert png_path.stat().st_size > 0


def test_exporter_generates_csv_md_and_html(tmp_path):
    df, signals, comp = _sample_df_and_signals()
    stats = compute_descriptive_stats(df, "ALPHA")
    assert stats["observations"] == 15
    assert stats["median_price"] == 107.0

    chart_path = export_illustrated_chart(df, "ALPHA", signals, tmp_path / "chart.png")
    csv_path = export_signals_csv(signals, tmp_path / "signals.csv")
    md_path = export_descriptive_report(stats, comp, chart_path, tmp_path / "report.md")
    html_path = export_html_report(stats, comp, chart_path, tmp_path / "report.html")

    assert csv_path.exists()
    assert md_path.exists()
    assert html_path.exists()
    assert "data:image/png;base64," in html_path.read_text(encoding="utf-8")


def test_alerter_dry_run_logs_and_handles_empty(tmp_path):
    log_file = tmp_path / "alerts.log"
    assert send_signal_alerts([], dry_run=True, log_path=log_file) == 0
    assert not log_file.exists()

    _, signals, _ = _sample_df_and_signals()
    sent = send_signal_alerts(signals, dry_run=True, log_path=log_file)
    assert sent == 1
    assert "DRY-RUN EMAIL" in log_file.read_text(encoding="utf-8")
