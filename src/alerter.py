"""Automatisation des alertes par e-mail (SMTP avec mode simulation/dry-run)."""

from datetime import datetime, timezone
from email.message import EmailMessage
import os
from pathlib import Path
import smtplib
from typing import List
from dotenv import load_dotenv
from src.models import SignalEvent

load_dotenv()


def send_signal_alerts(
    signals: List[SignalEvent],
    dry_run: bool | None = None,
    log_path: str | Path = "exports/alerts.log",
) -> int:
    """Envoie une alerte e-mail pour les nouveaux signaux (ou journalise en dry-run)."""
    if not signals:
        return 0

    if dry_run is None:
        dry_run = os.getenv("ALERT_DRY_RUN", "true").lower() == "true"

    recipient = os.getenv("ALERT_RECIPIENT", "destinataire@example.com")
    sender = os.getenv("SMTP_USER", "noreply@example.com")
    subject = f"[Alerte Marché] {len(signals)} nouveau(x) signal(aux) détecté(s)"
    lines = [
        f"- {s.date.isoformat()} | {s.asset} | {s.signal_type} | SMA5={s.sma_short} vs SMA10={s.sma_long} (écart {s.spread_pct:.2%})"
        for s in signals
    ]
    body = "Nouveaux signaux détectés (analyse descriptive) :\n\n" + "\n".join(lines)

    if dry_run:
        out = Path(log_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with out.open("a", encoding="utf-8") as f:
            f.write(
                f"=== DRY-RUN EMAIL ({timestamp}) ===\n"
                f"To: {recipient}\nSubject: {subject}\n{body}\n\n"
            )
        return len(signals)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(body)

    host = os.getenv("SMTP_HOST", "localhost")
    port = int(os.getenv("SMTP_PORT", "587"))
    password = os.getenv("SMTP_PASSWORD", "")

    with smtplib.SMTP(host, port) as server:
        server.starttls()
        if sender and password:
            server.login(sender, password)
        server.send_message(msg)

    return len(signals)
