"""Rebuild the five offline DDoS acceptance cases from stored address-free window rows."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deploy" / "professional-live"))
ROOT = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "professional-soc-live"

def load():
    c = json.load(open(ROOT / "abc-botnet-ddos-20261207/paket_c_windows.json", encoding="utf-8"))
    s = json.load(open(ROOT / "cicids2017-specialists-20261207/target-windows.json", encoding="utf-8"))["observations_without_labels"]
    return c, s

def ctx(rows, name):
    return sorted((r for r in rows if r["context"] == name), key=lambda r: r["start_utc"])

def tgt(rows, t):
    return sorted((r for r in rows if r["target"] == t), key=lambda r: r["start_utc"])
