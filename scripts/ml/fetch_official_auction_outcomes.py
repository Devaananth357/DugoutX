"""Collect sold and unsold IPL auction results for players in the game."""
import csv
import json
import urllib.request
from pathlib import Path

from fetch_official_auction_prices import ROOT, normalize

OUT = ROOT / "data/ml/official-auction-outcomes.csv"
SALES = ROOT / "data/ml/official-auction-prices.csv"


def main():
    sheet = json.loads((ROOT / "data/ai/sheet-data.json").read_text())
    by_name = {
        normalize(row["player_name"]): row["player_id"]
        for row in sheet["tables"]["playerMaster.Players"]
    }
    sold = list(csv.DictReader(SALES.open(newline="")))
    records = {
        (int(row["season"]), int(row["player_id"])): {
            "season": int(row["season"]), "player_id": int(row["player_id"]),
            "name": row["name"], "sold": 1,
            "base_price_cr": row["base_price_cr"],
            "source_url": row["source_url"],
        }
        for row in sold
    }
    for year in (2024, 2025, 2026):
        url = f"https://www.iplt20.com/api/bff/auction/{year}/unsold"
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        response = json.load(urllib.request.urlopen(request, timeout=30))
        for player in response["data"]["players"]:
            player_id = by_name.get(normalize(player["displayName"]))
            if player_id is None:
                continue
            # Players can appear in an early unsold list before being bought
            # in an accelerated round. The final sale takes precedence.
            key = year, player_id
            if key in records:
                continue
            records[key] = {
                "season": year, "player_id": player_id,
                "name": player["displayName"], "sold": 0,
                "base_price_cr": player.get("basePrice", ""),
                "source_url": f"https://www.iplt20.com/auction/{year}/unsold",
            }
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "season", "player_id", "name", "sold", "base_price_cr", "source_url",
        ], lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(records.values(), key=lambda row: (row["season"], row["player_id"])))
    print(f"Wrote {len(records)} outcomes ({sum(row['sold'] for row in records.values())} sold) to {OUT}")


if __name__ == "__main__":
    main()
