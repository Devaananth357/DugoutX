"""Match official IPL sold prices (2022-2026) to DugoutX player IDs."""
import csv
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/ml/official-auction-prices.csv"


def normalize(name):
    return re.sub(r"[^a-z]", "", name.lower())


def official_players(year):
    url = f"https://www.iplt20.com/auction/{year}/sold"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(request, timeout=30).read().decode()
    position = html.index("soldPlayers")
    escaped = html[html.index("[", position):].replace('\\"', '"').replace("\\/", "/")
    players, _ = json.JSONDecoder().raw_decode(escaped)
    return url, players


def main():
    sheet = json.loads((ROOT / "data/ai/sheet-data.json").read_text())
    by_name = {
        normalize(row["player_name"]): row["player_id"]
        for row in sheet["tables"]["playerMaster.Players"]
    }
    records = []
    for year in (2022, 2023, 2024, 2025, 2026):
        url, players = official_players(year)
        matched = 0
        for player in players:
            player_id = by_name.get(normalize(player["displayName"]))
            if player_id is None or player.get("winningBid") is None:
                continue
            records.append({
                "season": year,
                "player_id": player_id,
                "name": player["displayName"],
                "winning_bid_cr": player["winningBid"],
                "base_price_cr": player.get("basePrice", ""),
                "source_url": url,
            })
            matched += 1
        print(f"{year}: matched {matched} of {len(players)} sold players")
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"Wrote {len(records)} official sale records to {OUT}")


if __name__ == "__main__":
    main()
