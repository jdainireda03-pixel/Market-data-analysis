"""Tableau de bord interactif Streamlit — Swiss Institutional Financial Desk."""

from html import escape
from pathlib import Path
import pandas as pd
import streamlit as st

from data.generate_sample_data import generate_market_data
from src.alerter import send_signal_alerts
from src.analyzer import compute_indicators, get_symbolic_formulas
from src.data_loader import load_market_data, split_by_asset
from src.exporter import (
    compute_descriptive_stats,
    export_descriptive_report,
    export_html_report,
    export_signals_csv,
)
from src.real_data_fetcher import (
    DEFAULT_REAL_CSV,
    DEFAULT_TICKERS,
    fetch_real_market_data,
)
from src.signals import compare_thresholds
from src.validator import validate_asset_series
from src.visualizer import (
    build_price_sma_chart,
    build_threshold_comparison_chart,
    export_illustrated_chart,
)

DATA_PATH = Path("data/market_data.csv")

st.set_page_config(
    page_title="Analyse des Tendances du Marché",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] {
        font-family: 'IBM Plex Sans', system-ui, sans-serif;
        color: #0F1E2E;
    }
    .desk-header {
        border-bottom: 1px solid #D6E0EA;
        padding-bottom: 12px;
        margin-bottom: 16px;
    }
    .desk-title {
        font-size: 26px;
        font-weight: 700;
        letter-spacing: -0.02em;
        margin: 0;
        color: #0F1E2E;
    }
    .desk-subtitle {
        font-size: 14px;
        color: #52657A;
        margin-top: 4px;
        max-width: 78ch;
    }
    .summary-strip {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 20px;
    }
    .summary-cell {
        background: #FFFFFF;
        border: 1px solid #D6E0EA;
        padding: 12px 14px;
    }
    .summary-label {
        font-size: 12px;
        color: #52657A;
        margin-bottom: 4px;
    }
    .summary-value {
        font-family: 'IBM Plex Mono', monospace;
        font-variant-numeric: tabular-nums;
        font-size: 20px;
        font-weight: 600;
        color: #0F1E2E;
    }
    .status-ok { color: #0D7A5F; }
    .status-warn { color: #B8332A; }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- Barre latérale : Source & Paramètres ---
st.sidebar.header("Source de données")
data_source = st.sidebar.radio(
    "Mode d'alimentation",
    ["Données fictives (120j)", "Données réelles (Yahoo Finance)"],
)
is_real_data = data_source == "Données réelles (Yahoo Finance)"

if is_real_data:
    tickers_input = st.sidebar.text_input(
        "5 symboles (séparés par des virgules)",
        value=", ".join(DEFAULT_TICKERS),
    )
    tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]
    if st.sidebar.button("Actualiser Yahoo Finance") or not DEFAULT_REAL_CSV.exists():
        try:
            with st.spinner("Téléchargement des relevés quotidiens..."):
                df_all = fetch_real_market_data(tickers=tickers, num_days=120, output_csv=DEFAULT_REAL_CSV)
        except Exception as exc:
            st.error(f"Impossible de charger les données Yahoo Finance : {exc}")
            st.stop()
    else:
        df_all = load_market_data(DEFAULT_REAL_CSV)
else:
    if not DATA_PATH.exists():
        generate_market_data(DATA_PATH)
    df_all = load_market_data(DATA_PATH)

assets_dict = split_by_asset(df_all)

st.sidebar.header("Paramètres d'analyse")
selected_asset = st.sidebar.selectbox("Actif analysé", sorted(assets_dict.keys()))
threshold_1 = st.sidebar.number_input("Seuil 1 (%)", min_value=0.0, max_value=10.0, value=0.0, step=0.1) / 100.0
threshold_2 = st.sidebar.number_input("Seuil 2 (%)", min_value=0.0, max_value=10.0, value=0.5, step=0.1) / 100.0

df_asset = compute_indicators(assets_dict[selected_asset])
report = validate_asset_series(df_asset, asset=selected_asset, ignore_weekends=is_real_data)
comparison = compare_thresholds(df_asset, asset=selected_asset, threshold_1=threshold_1, threshold_2=threshold_2)
stats = compute_descriptive_stats(df_asset, asset=selected_asset)

last_price = float(df_asset["price"].dropna().iloc[-1]) if not df_asset["price"].dropna().empty else 0.0
status_class = "status-ok" if report.is_valid else "status-warn"
status_text = "Série valide" if report.is_valid else "Anomalies détectées"

# --- En-tête éditorial & Barre de synthèse ---
st.markdown(
    f"""
    <div class="desk-header">
      <div class="desk-title">Analyse des tendances du marché — {escape(selected_asset)}</div>
      <div class="desk-subtitle">
        Analyse descriptive sur {stats['observations']} relevés quotidiens (SMA 5 et SMA 10).
        Ce tableau de bord ne constitue pas un conseil en investissement.
      </div>
    </div>
    <div class="summary-strip">
      <div class="summary-cell">
        <div class="summary-label">Dernier prix observé</div>
        <div class="summary-value">{last_price:.2f}</div>
      </div>
      <div class="summary-cell">
        <div class="summary-label">Variation période ({stats['observations']}j)</div>
        <div class="summary-value">{stats['total_return_pct']:+.2f}%</div>
      </div>
      <div class="summary-cell">
        <div class="summary-label">Signaux uniques (Seuil 1)</div>
        <div class="summary-value">{comparison.count_1}</div>
      </div>
      <div class="summary-cell">
        <div class="summary-label">Intégrité des relevés</div>
        <div class="summary-value {status_class}">{status_text}</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Espace de travail à 3 onglets ---
tab_trends, tab_compare, tab_quality = st.tabs(
    ["Tendances & Signaux", "Comparaison & Exports", "Qualité des données & Alertes"]
)

with tab_trends:
    st.plotly_chart(
        build_price_sma_chart(df_asset, selected_asset, comparison.signals_1),
        use_container_width=True,
    )
    st.subheader(f"Historique des signaux uniques (Seuil 1 : {threshold_1:.2%})")
    if comparison.signals_1:
        sig_df = pd.DataFrame([vars(s) for s in comparison.signals_1])
        st.dataframe(sig_df, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun croisement SMA 5 / SMA 10 détecté pour ce seuil sur la période.")

with tab_compare:
    col_chart, col_stats = st.columns([3, 2])
    with col_chart:
        st.plotly_chart(build_threshold_comparison_chart(comparison), use_container_width=True)
    with col_stats:
        st.subheader("Statistiques descriptives")
        st.table(
            pd.DataFrame(
                [
                    {"Indicateur": "Prix moyen", "Valeur": f"{stats['mean_price']:.2f}"},
                    {"Indicateur": "Prix médian", "Valeur": f"{stats['median_price']:.2f}"},
                    {"Indicateur": "Écart-type", "Valeur": f"{stats['std_price']:.2f}"},
                    {"Indicateur": "Minimum / Maximum", "Valeur": f"{stats['min_price']:.2f} / {stats['max_price']:.2f}"},
                    {"Indicateur": "Volume moyen", "Valeur": f"{int(stats['mean_volume']):,}"},
                ]
            )
        )

    formulas = get_symbolic_formulas()
    with st.expander("Formules formelles (SymPy)"):
        st.latex(formulas["variation_pct_latex"])
        st.latex(formulas["sma_latex"])

    st.subheader("Exporter l'historique illustré")
    if st.button("Générer les exports (PNG, CSV, Markdown, HTML)"):
        chart_path = export_illustrated_chart(
            df_asset, selected_asset, comparison.signals_1, f"exports/{selected_asset}_chart.png"
        )
        csv_path = export_signals_csv(comparison.signals_1, f"exports/{selected_asset}_signals.csv")
        md_path = export_descriptive_report(
            stats, comparison, chart_path, f"exports/{selected_asset}_rapport.md"
        )
        html_path = export_html_report(
            stats, comparison, chart_path, f"exports/{selected_asset}_rapport.html"
        )
        st.success("Exports générés dans le dossier exports/.")
        dl1, dl2, dl3 = st.columns(3)
        dl1.download_button("Télécharger CSV", csv_path.read_bytes(), file_name=csv_path.name, mime="text/csv")
        dl2.download_button("Télécharger HTML", html_path.read_bytes(), file_name=html_path.name, mime="text/html")
        dl3.download_button("Télécharger Markdown", md_path.read_bytes(), file_name=md_path.name, mime="text/markdown")

with tab_quality:
    st.subheader(f"Contrôle qualité — {selected_asset}")
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Observations", report.total_rows)
    q2.metric("Prix invalides", report.invalid_prices_count)
    q3.metric("Volumes invalides", report.invalid_volumes_count)
    q4.metric("Jours manquants (trous)", len(report.missing_dates))

    if report.missing_dates:
        st.warning(f"Dates manquantes détectées : {', '.join(d.isoformat() for d in report.missing_dates[:15])}")
    if report.duplicate_dates:
        st.warning(f"Dates en double : {', '.join(d.isoformat() for d in report.duplicate_dates)}")

    st.subheader("Automatisation des alertes e-mail")
    st.write("Envoie ou journalise (mode simulation `dry-run`) les nouveaux signaux uniques détectés sous le Seuil 1.")
    if st.button("Simuler l'envoi d'alertes (dry-run)"):
        sent = send_signal_alerts(comparison.signals_1, dry_run=True)
        if sent > 0:
            st.success(f"{sent} alerte(s) journalisée(s) dans exports/alerts.log.")
        else:
            st.info("Aucun signal à notifier pour ce seuil.")
