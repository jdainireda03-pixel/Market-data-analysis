"""Contrôle qualité des données de marché (prix, volumes, doublons, trous calendaires)."""

from __future__ import annotations

from typing import Iterable
import pandas as pd

from src.models import (
    REQUIRED_COLUMNS,
    AssetValidationDetail,
    CalendarMode,
    ValidationReport,
)


def validate_market_data(
    df: pd.DataFrame | None,
    calendar_mode: CalendarMode = "calendar",
    expected_assets: Iterable[str] | None = None,
) -> ValidationReport:
    """Valide un DataFrame de marché selon les règles qualité du projet.

    Paramètres
    ----------
    df : pd.DataFrame | None
        Données au format `date, asset, price, volume`.
    calendar_mode : {"calendar", "business"}
        - "calendar" : tous les jours calendaires (`freq="D"`) sont attendus (jeu fictif).
        - "business" : seuls les jours ouvrés (`freq="B"`) sont attendus (données Yahoo).
    expected_assets : Iterable[str] | None
        Liste optionnelle d'actifs devant obligatoirement contenir au moins une ligne.
    """
    if calendar_mode not in {"calendar", "business"}:
        raise ValueError(
            f"calendar_mode invalide : '{calendar_mode}'. Valeurs attendues : 'calendar' ou 'business'."
        )

    errors: list[str] = []
    warnings: list[str] = []

    if df is None or df.empty:
        errors.append("Le jeu de données est vide (aucune ligne à valider).")
        empty_list = [str(a).strip().upper() for a in expected_assets] if expected_assets else []
        return ValidationReport(
            is_valid=False,
            calendar_mode=calendar_mode,
            total_rows=0,
            assets=[],
            empty_dataset=True,
            empty_assets=empty_list,
            errors=errors,
            warnings=warnings,
        )

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        errors.append(f"Colonnes obligatoires manquantes : {missing_cols}.")
        return ValidationReport(
            is_valid=False,
            calendar_mode=calendar_mode,
            total_rows=len(df),
            errors=errors,
            warnings=warnings,
        )

    work = df.loc[:, list(REQUIRED_COLUMNS)].copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work["asset"] = work["asset"].fillna("").astype(str).str.strip().str.upper()
    work["price"] = pd.to_numeric(work["price"], errors="coerce")
    work["volume"] = pd.to_numeric(work["volume"], errors="coerce")

    blank_assets = int((work["asset"] == "").sum())
    if blank_assets > 0:
        errors.append(f"{blank_assets} ligne(s) sans nom d'actif valide.")

    present_assets = sorted(a for a in work["asset"].unique() if a != "")
    if not present_assets:
        errors.append("Aucun actif valide présent dans le jeu de données.")
        return ValidationReport(
            is_valid=False,
            calendar_mode=calendar_mode,
            total_rows=len(work),
            empty_dataset=True,
            errors=errors,
            warnings=warnings,
        )

    empty_assets: list[str] = []
    if expected_assets is not None:
        for asset in expected_assets:
            norm_asset = str(asset).strip().upper()
            if norm_asset and int((work["asset"] == norm_asset).sum()) == 0:
                empty_assets.append(norm_asset)
                errors.append(f"L'actif attendu '{norm_asset}' ne contient aucune ligne.")

    freq = "D" if calendar_mode == "calendar" else "B"
    asset_details: dict[str, AssetValidationDetail] = {}

    total_invalid_prices = 0
    total_negative_volumes = 0
    total_nan_volumes = 0
    total_duplicate_dates = 0
    total_missing_dates = 0

    for asset in present_assets:
        sub = work[work["asset"] == asset].copy()
        row_count = len(sub)

        invalid_price_count = int((sub["price"].isna() | (sub["price"] <= 0)).sum())
        negative_volume_count = int((sub["volume"] < 0).sum())
        nan_volume_count = int(sub["volume"].isna().sum())

        nat_count = int(sub["date"].isna().sum())
        if nat_count > 0:
            errors.append(f"[{asset}] {nat_count} date(s) invalide(s) (NaT).")

        valid_dates_series = sub["date"].dropna()
        duplicate_date_count = int(valid_dates_series.duplicated().sum())

        missing_date_strs: list[str] = []
        if not valid_dates_series.empty:
            min_date = valid_dates_series.min()
            max_date = valid_dates_series.max()
            expected_range = pd.date_range(start=min_date, end=max_date, freq=freq)
            actual_dates = set(valid_dates_series.unique())
            missing_dates_dt = sorted(set(expected_range) - actual_dates)
            missing_date_strs = [dt.strftime("%Y-%m-%d") for dt in missing_dates_dt]

        missing_date_count = len(missing_date_strs)

        if invalid_price_count > 0:
            errors.append(f"[{asset}] {invalid_price_count} prix invalide(s) (<= 0 ou NaN).")
        if negative_volume_count > 0:
            errors.append(f"[{asset}] {negative_volume_count} volume(s) négatif(s) (< 0).")
        if nan_volume_count > 0:
            warnings.append(f"[{asset}] {nan_volume_count} volume(s) manquant(s) (NaN).")
        if duplicate_date_count > 0:
            errors.append(f"[{asset}] {duplicate_date_count} doublon(s) de dates.")
        if missing_date_count > 0:
            errors.append(
                f"[{asset}] {missing_date_count} trou(s) calendaire(s) en mode '{calendar_mode}'."
            )

        total_invalid_prices += invalid_price_count
        total_negative_volumes += negative_volume_count
        total_nan_volumes += nan_volume_count
        total_duplicate_dates += duplicate_date_count
        total_missing_dates += missing_date_count

        asset_details[asset] = AssetValidationDetail(
            asset=asset,
            row_count=row_count,
            invalid_price_count=invalid_price_count,
            negative_volume_count=negative_volume_count,
            nan_volume_count=nan_volume_count,
            duplicate_date_count=duplicate_date_count,
            missing_date_count=missing_date_count,
            missing_dates=missing_date_strs,
        )

    is_valid = len(errors) == 0
    return ValidationReport(
        is_valid=is_valid,
        calendar_mode=calendar_mode,
        total_rows=len(work),
        assets=present_assets,
        empty_dataset=False,
        empty_assets=empty_assets,
        invalid_prices=total_invalid_prices,
        negative_volumes=total_negative_volumes,
        nan_volumes=total_nan_volumes,
        duplicate_dates=total_duplicate_dates,
        missing_dates=total_missing_dates,
        asset_details=asset_details,
        errors=errors,
        warnings=warnings,
    )
