# DESIGN.md — Swiss Institutional Financial Desk

Ce document définit le système de design de la **Plateforme d’Analyse des Tendances du Marché**.

## 1. Direction Esthétique
- **Identité** : Note de recherche quantitative claire et structurée (*Swiss Institutional Financial Desk*).
- **Principes** :
  - Lisibilité maximale des séries temporelles et des chiffres (`tabular-nums`).
  - Séparation par filets fins (`1px solid #D6E0EA`) plutôt que par des ombres portées.
  - Aucune décoration superflue : le graphique Prix + SMA5 + SMA10 est l'élément visuel central.
  - Ton éditorial neutre, voix active en français, mention explicite d'analyse descriptive.

## 2. Palette de Couleurs

| Token | Hex | Rôle |
|---|---|---|
| `canvas` | `#F7F9FB` | Fond principal papier froid |
| `surface` | `#FFFFFF` | Panneaux, tableaux, fond des graphiques |
| `ink` | `#0F1E2E` | Texte principal, titres, axes |
| `muted` | `#52657A` | Texte secondaire, légendes, métadonnées |
| `border` | `#D6E0EA` | Filets de séparation 1px |
| `grid` | `#E8EEF4` | Grille horizontale des graphiques |
| `accent_primary` | `#1B4D89` | Courbe Prix & actions principales |
| `accent_short_sma` | `#D97706` | Moyenne mobile courte (`SMA 5`) |
| `accent_long_sma` | `#64748B` | Moyenne mobile longue (`SMA 10`) |
| `signal_buy` | `#0D7A5F` | Croisement haussier (`BUY`) & statut valide |
| `signal_sell` | `#B8332A` | Croisement baissier (`SELL`) & alerte anomalie |

## 3. Typographie
- **Interface & Titres** : `IBM Plex Sans` (fallback `system-ui, sans-serif`).
- **Chiffres, Prix, Écarts & Dates** : `IBM Plex Mono` avec `font-variant-numeric: tabular-nums`.
- **Longueur de ligne** : < 80 caractères pour les textes explicatifs.

## 4. Cohérence Graphiques & Exports
- Les graphiques interactifs Plotly (`src/visualizer.py`), les PNG Matplotlib (`export_illustrated_chart`) et les rapports HTML/Markdown (`src/exporter.py`) partagent exactement la même palette et les mêmes libellés.
