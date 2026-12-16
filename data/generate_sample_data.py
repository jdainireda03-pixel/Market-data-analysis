"""Générateur de données de marché fictives (120 relevés quotidiens pour 5 actifs)."""

from datetime import date, timedelta
from pathlib import Path
import random
import csv

ASSETS = ["ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON"]
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "market_data.csv"


def generate_market_data(
    output_path: Path = DEFAULT_OUTPUT,
    num_days: int = 120,
    seed: int = 42,
) -> Path:
    """Génère un fichier CSV avec `num_days` relevés quotidiens pour 5 actifs fictifs."""
    rng = random.Random(seed)
    start_date = date(2026, 1, 1)
    base_prices = {
        "ALPHA": 100.0,
        "BETA": 55.0,
        "GAMMA": 210.0,
        "DELTA": 35.0,
        "EPSILON": 140.0,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "asset", "price", "volume"])

        for asset in ASSETS:
            price = base_prices[asset]
            for day_idx in range(num_days):
                current_date = start_date + timedelta(days=day_idx)
                # Oscillation sinusoïdale légère + bruit aléatoire pour produire des croisements
                drift = 0.002 if (day_idx // 20) % 2 == 0 else -0.002
                shock = rng.uniform(-0.025, 0.025)
                price = max(1.0, round(price * (1.0 + drift + shock), 2))
                volume = rng.randint(1_000, 25_000)
                writer.writerow([current_date.isoformat(), asset, price, volume])

    return output_path


if __name__ == "__main__":
    path = generate_market_data()
    print(f"Données générées avec succès : {path}")
