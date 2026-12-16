"""Analyse numérique (variations, SMA 5/10) et calcul formel via SymPy."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
import sympy as sp


def analyze_asset(df_asset: pd.DataFrame) -> pd.DataFrame:
    """Calcule les variations et moyennes mobiles (SMA 5 et SMA 10) pour un actif."""
    if df_asset.empty:
        out = df_asset.copy()
        for col in (
            "prev_price",
            "variation_abs",
            "prev_zero_flag",
            "variation_pct",
            "sma_5",
            "sma_10",
            "sma_diff_abs",
            "sma_diff_rel",
            "sma_diff_pct",
        ):
            out[col] = pd.Series(dtype=float)
        return out

    out = df_asset.copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
    out = out.sort_values("date").reset_index(drop=True)

    prices = pd.to_numeric(out["price"], errors="coerce").astype(float)
    prev_price = prices.shift(1)

    variation_abs = prices - prev_price
    prev_zero_flag = prev_price.isna() | (prev_price == 0.0)

    safe_prev = prev_price.where(~prev_zero_flag, np.nan)
    variation_pct = (variation_abs / safe_prev) * 100.0
    variation_pct = variation_pct.where(~prev_zero_flag & ~prices.isna(), np.nan)

    sma_5 = prices.rolling(window=5, min_periods=5).mean()
    sma_10 = prices.rolling(window=10, min_periods=10).mean()

    sma_diff_abs = sma_5 - sma_10
    safe_sma10 = sma_10.where(~sma_10.isna() & (sma_10 != 0.0), np.nan)
    sma_diff_rel = (sma_5 - sma_10) / safe_sma10
    sma_diff_pct = sma_diff_rel * 100.0

    out["prev_price"] = prev_price
    out["variation_abs"] = variation_abs
    out["prev_zero_flag"] = prev_zero_flag.astype(bool)
    out["variation_pct"] = variation_pct
    out["sma_5"] = sma_5
    out["sma_10"] = sma_10
    out["sma_diff_abs"] = sma_diff_abs
    out["sma_diff_rel"] = sma_diff_rel
    out["sma_diff_pct"] = sma_diff_pct
    return out


def analyze_market_data(df: pd.DataFrame) -> pd.DataFrame:
    """Applique l'analyse numérique à chaque actif du jeu de données."""
    if df is None or df.empty:
        return analyze_asset(pd.DataFrame(columns=["date", "asset", "price", "volume"]))

    work = df.copy()
    work["asset"] = work["asset"].astype(str).str.strip().str.upper()

    analyzed_parts: list[pd.DataFrame] = []
    for _, group in work.groupby("asset", sort=True):
        analyzed_parts.append(analyze_asset(group))

    result = pd.concat(analyzed_parts, ignore_index=True)
    result = result.sort_values(["asset", "date"]).reset_index(drop=True)
    return result


def get_symbolic_formulas() -> dict[str, dict[str, Any]]:
    """Retourne les formules formelles (SymPy) des indicateurs calculés."""
    t, i = sp.symbols("t i", integer=True)
    p = sp.IndexedBase("P")
    sma5_sym, sma10_sym = sp.symbols("SMA_5 SMA_10", real=True)

    delta_abs_sym = sp.Symbol("Delta_P")
    delta_pct_sym = sp.Symbol("Delta_P_pct")
    spread_sym = sp.Symbol("delta_SMA")

    expr_var_abs = p[t] - p[t - 1]
    expr_var_pct = ((p[t] - p[t - 1]) / p[t - 1]) * 100
    expr_sma5 = sp.Rational(1, 5) * sp.Sum(p[t - i], (i, 0, 4))
    expr_sma10 = sp.Rational(1, 10) * sp.Sum(p[t - i], (i, 0, 9))
    expr_sma_spread = (sma5_sym - sma10_sym) / sma10_sym

    formulas = {
        "variation_abs": {
            "symbol": delta_abs_sym,
            "expression": expr_var_abs,
            "equation": sp.Eq(delta_abs_sym, expr_var_abs),
            "latex": sp.latex(sp.Eq(delta_abs_sym, expr_var_abs)),
            "description": "Variation absolue journalière entre deux relevés successifs.",
        },
        "variation_pct": {
            "symbol": delta_pct_sym,
            "expression": expr_var_pct,
            "equation": sp.Eq(delta_pct_sym, expr_var_pct),
            "latex": sp.latex(sp.Eq(delta_pct_sym, expr_var_pct)),
            "description": "Variation relative en pourcentage (NaN si valeur précédente nulle ou NaN).",
        },
        "sma_5": {
            "symbol": sma5_sym,
            "expression": expr_sma5,
            "equation": sp.Eq(sma5_sym, expr_sma5),
            "latex": sp.latex(sp.Eq(sma5_sym, expr_sma5)),
            "description": "Moyenne mobile simple sur 5 observations (min_periods=5).",
        },
        "sma_10": {
            "symbol": sma10_sym,
            "expression": expr_sma10,
            "equation": sp.Eq(sma10_sym, expr_sma10),
            "latex": sp.latex(sp.Eq(sma10_sym, expr_sma10)),
            "description": "Moyenne mobile simple sur 10 observations (min_periods=10).",
        },
        "sma_spread": {
            "symbol": spread_sym,
            "expression": expr_sma_spread,
            "equation": sp.Eq(spread_sym, expr_sma_spread),
            "latex": sp.latex(sp.Eq(spread_sym, expr_sma_spread)),
            "description": "Écart relatif entre la moyenne mobile courte (SMA 5) et longue (SMA 10).",
        },
    }
    return formulas
