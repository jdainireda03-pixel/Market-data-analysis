"""Tableau de bord interactif Streamlit pour l'analyse des tendances du marché."""

from pathlib import Path
import streamlit as st

from data.generate_sample_data import generate_market_data
from src.alerter import send_signal_alerts
from src.analyzer import compute_indicators, get_symbolic_formulas
from src.data_loader import load_market_data, split_by_asset
from src.exporter import (
    compute_descriptive_stats,
    export_descriptive_report,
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

st.set_page_config(page_title="Analyse des Tendances du Marché", layout="wide")
st.title("Plateforme d'Analyse des Tendances du Marché")
st.caption("Analyse descriptive de séries temporelles — 5 actifs sur 120 relevés quotidiens.")

st.sidebar.header("Source de données")
data_source = st.sidebar.radio(
    "Mode",
    ["Données fictives (120j)", "Données réelles (Yahoo Finance)"],
)

is_real_data = data_source == "Données réelles (Yahoo Finance)"

if is_real_data:
    tickers_input = st.sidebar.text_input(
        "5 symboles (séparés par des virgules)",
        value=", ".join(DEFAULT_TICKERS),
    )
    tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]
    if st.sidebar.button("Télécharger / Actualiser Yahoo Finance") or not DEFAULT_REAL_CSV.exists():
        try:
            with st.spinner("Téléchargement depuis Yahoo Finance..."):
                df_all = fetch_real_market_data(tickers=tickers, num_days=120, output_csv=DEFAULT_REAL_CSV)
        except Exception as exc:
            st.error(f"Erreur lors du chargement Yahoo Finance : {exc}")
            st.stop()
    else:
        df_all = load_market_data(DEFAULT_REAL_CSV)
else:
    if not DATA_PATH.exists():
        generate_market_data(DATA_PATH)
    df_all = load_market_data(DATA_PATH)

assets_dict = split_by_asset(df_all)

st.sidebar.header("Paramètres")
selected_asset = st.sidebar.selectbox("Actif", sorted(assets_dict.keys()))
threshold_1 = st.sidebar.number_input("Seuil 1 (%)", min_value=0.0, max_value=10.0, value=0.0, step=0.1) / 100.0
threshold_2 = st.sidebar.number_input("Seuil 2 (%)", min_value=0.0, max_value=10.0, value=0.5, step=0.1) / 100.0

df_asset = compute_indicators(assets_dict[selected_asset])
report = validate_asset_series(df_asset, asset=selected_asset, ignore_weekends=is_real_data)
comparison = compare_thresholds(df_asset, asset=selected_asset, threshold_1=threshold_1, threshold_2=threshold_2)
stats = compute_descriptive_stats(df_asset, asset=selected_asset)

tab_quality, tab_trends, tab_compare = st.tabs(
    ["1. Qualité des données", "2. Tendances & Signaux", "3. Comparaison & Export"]
)

with tab_quality:
    st.subheader(f"Contrôle qualité — {selected_asset}")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Observations", report.total_rows)
    col2.metric("Prix invalides", report.invalid_prices_count)
    col3.metric("Volumes invalides", report.invalid_volumes_count)
    col4.metric("Jours manquants (trous)", len(report.missing_dates))
    st.info(f"Statut global de validation : {'VALIDE' if report.is_valid else 'ANOMALIES DÉTECTÉES'}")

with tab_trends:
    st.plotly_chart(
        build_price_sma_chart(df_asset, selected_asset, comparison.signals_1),
        use_container_width=True,
    )
    st.subheader(f"Signaux détectés (Seuil 1 : {threshold_1:.2%})")
    if comparison.signals_1:
        st.dataframe([vars(s) for s in comparison.signals_1], use_container_width=True)
    else:
        st.write("Aucun signal détecté pour ce seuil.")

with tab_compare:
    st.plotly_chart(build_threshold_comparison_chart(comparison), use_container_width=True)
    formulas = get_symbolic_formulas()
    st.markdown("**Formules formelles (SymPy) :**")
    st.latex(formulas["variation_pct_latex"])
    st.latex(formulas["sma_latex"])

    if st.button("Exporter l'historique illustré"):
        chart_path = export_illustrated_chart(
            df_asset, selected_asset, comparison.signals_1, f"exports/{selected_asset}_chart.png"
        )
        csv_path = export_signals_csv(comparison.signals_1, f"exports/{selected_asset}_signals.csv")
        md_path = export_descriptive_report(
            stats, comparison, chart_path, f"exports/{selected_asset}_rapport.md"
        )
        st.success(f"Exports générés : {md_path}, {csv_path}, {chart_path}")

    if st.button("Tester l'envoi d'alertes (dry-run)"):
        sent = send_signal_alerts(comparison.signals_1, dry_run=True)
        st.success(f"{sent} alerte(s) journalisée(s) dans exports/alerts.log")
