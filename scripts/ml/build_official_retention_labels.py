"""Label the 2025 mega-auction retention decisions for 2024 IPL players.

The labels are transcribed from the official IPL 2025 retention announcement.
Candidates are players in DugoutX who appeared for that franchise in 2024.
"""
import csv
import json
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from build_historical_ipl_features import (
    ARCHIVE_URL, ROOT, match_game_players, player_ids, read_matches,
)

SOURCE = "https://www.iplt20.com/news/article/tata-ipl-2025-player-retentions-list-announced"
OUT = ROOT / "data/ml/official-retention-2025.csv"
RETAINED = {
    "CSK": "Ruturaj Gaikwad,Matheesha Pathirana,Shivam Dube,Ravindra Jadeja,MS Dhoni",
    "DC": "Axar Patel,Kuldeep Yadav,Tristan Stubbs,Abishek Porel",
    "GT": "Rashid Khan,Shubman Gill,Sai Sudharsan,Rahul Tewatia,Shahrukh Khan",
    "KKR": "Rinku Singh,Varun Chakravarthy,Sunil Narine,Andre Russell,Harshit Rana,Ramandeep Singh",
    "LSG": "Nicholas Pooran,Ravi Bishnoi,Mayank Yadav,Mohsin Khan,Ayush Badoni",
    "MI": "Jasprit Bumrah,Suryakumar Yadav,Hardik Pandya,Rohit Sharma,Tilak Varma",
    "PBKS": "Shashank Singh,Prabhsimran Singh",
    "RR": "Sanju Samson,Yashasvi Jaiswal,Riyan Parag,Dhruv Jurel,Shimron Hetmyer,Sandeep Sharma",
    "RCB": "Virat Kohli,Rajat Patidar,Yash Dayal",
    "SRH": "Pat Cummins,Abhishek Sharma,Nitish Kumar Reddy,Heinrich Klaasen,Travis Head",
}
TEAM_NAMES = {
    "Chennai Super Kings": "CSK", "Delhi Capitals": "DC",
    "Gujarat Titans": "GT", "Kolkata Knight Riders": "KKR",
    "Lucknow Super Giants": "LSG", "Mumbai Indians": "MI",
    "Punjab Kings": "PBKS", "Rajasthan Royals": "RR",
    "Royal Challengers Bengaluru": "RCB", "Sunrisers Hyderabad": "SRH",
}


def main():
    sheet = json.loads((ROOT / "data/ai/sheet-data.json").read_text())
    players = sheet["tables"]["playerMaster.Players"]
    request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "DugoutX auction research"})
    matches = list(read_matches(urllib.request.urlopen(request, timeout=45).read()))
    ids, _ = match_game_players(players, player_ids(matches))
    by_id = {identifier: player_id for player_id, identifier in ids.items()}
    appearances = defaultdict(Counter)
    for year, match in matches:
        if year != 2024:
            continue
        registry = match["info"]["registry"]["people"]
        for team, squad in match["info"]["players"].items():
            if team not in TEAM_NAMES:
                continue
            for name in squad:
                player_id = by_id.get(registry[name])
                if player_id is not None:
                    appearances[player_id][TEAM_NAMES[team]] += 1
    retained = {team: set(names.split(",")) for team, names in RETAINED.items()}
    rows = []
    for player in players:
        player_id = player["player_id"]
        if not appearances[player_id]:
            continue
        team, matches_played = appearances[player_id].most_common(1)[0]
        rows.append({
            "season": 2025, "team": team, "player_id": player_id,
            "name": player["player_name"],
            "prior_team_matches": matches_played,
            "retained": int(player["player_name"] in retained[team]),
            "source_url": SOURCE,
        })
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (row["team"], row["player_id"])))
    expected = {name for names in retained.values() for name in names}
    observed = {row["name"] for row in rows if row["retained"]}
    print(f"{len(rows)} candidates, {len(observed)} retained labels, {len(expected - observed)} missing official names")
    print("Missing:", sorted(expected - observed))


if __name__ == "__main__":
    main()
