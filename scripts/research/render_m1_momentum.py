"""Offline calendar comparison with the previous Trial 07 as the reference."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_m1_target import render

DOC = Path(__file__).resolve().parents[2]/"docs/research/m1-momentum-mt5-2026-12-26"
NAMES = {
    "Trial07": "Trial 07", "WinnersOnly": "Regular entries with 0.5R adds",
    "01": "Breakouts only", "02": "Regular plus breakouts",
    "03": "M5 and M15 confirmation", "04": "Second candle confirmation",
    "05": "Longer hold and 5R target", "06": "30-minute breakout adds at 0.5R",
    "07": "30-minute breakout adds at 1R", "08": "10-minute breakout adds at 0.5R",
    "09": "M5 and M15 confirmation with 0.5R adds", "10": "Confirmed adds with longer hold",
}

if __name__ == "__main__":
    render(DOC, NAMES, "Trial07", "09", "MT5 broker history",
           "MT5 gold history · Breakouts and adding to winners")
