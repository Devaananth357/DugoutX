"""Build pre-auction IPL features from Cricsheet delivery records.

For auction year Y, only matches played before January 1 of Y are used.
The raw Cricsheet archive is downloaded to a temporary directory and is not
copied into the repository. See reports/auction-model-review.md for credit.
"""
import csv
import io
import json
import re
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/ml/historical-ipl-features.csv"
ARCHIVE_URL = "https://cricsheet.org/downloads/ipl_json.zip"
MANUAL_NAMES = {
    "Aman Khan": "Aman Hakim Khan",
    "Cameron Green": "CJ Green",
    "Dushmantha Chameera": "PVD Chameera",
    "Jitesh Sharma": "JM Sharma",
    "Karn Sharma": "KV Sharma",
    "Kartik Sharma": "KS Sharma",
    "Prabhsimran Singh": "P Simran Singh",
    "Prasidh Krishna": "M Prasidh Krishna",
    "Prithvi Raj": "Y Prithvi Raj",
    "Rasikh Dar": "Rasikh Salam",
    "Mayank Yadav": "MP Yadav",
    "Shahrukh Khan": "M Shahrukh Khan",
    "Rinku Singh": "RK Singh",
    "Rohit Sharma": "RG Sharma",
    "Sai Sudharsan": "B Sai Sudharsan",
    "Varun Chakravarthy": "CV Varun",
    "Vyshak Vijaykumar": "Vijaykumar Vyshak",
    "Dasun Shanaka": "MD Shanaka",
    "Wanindu Hasaranga": "PWH de Silva",
    "Yudhvir Charak": "Yudhvir Singh",
    "Shubham Dubey": "SB Dubey",
}
# Similar initials and common surnames can otherwise attach a new player to
# someone else's IPL record. Leave these unmatched until an exact ID is known.
NO_MATCH = {"Mangesh Yadav", "Amit Kumar", "Kartikeya Singh"}
KEYS = ("matches", "runs", "balls", "fours", "sixes", "wickets", "bowling_balls", "conceded", "dots")


def normalized(name):
    return re.sub(r"[^a-z]", "", name.lower())


def empty_stats():
    return {key: 0 for key in KEYS}


def read_matches(archive):
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        for filename in sorted(files.namelist()):
            if filename.endswith(".json"):
                match = json.loads(files.read(filename))
                year = int(str(match["info"]["dates"][0])[:4])
                if year <= 2026:
                    yield year, match


def player_ids(matches):
    by_name = defaultdict(set)
    for _, match in matches:
        playing = {name for squad in match["info"]["players"].values() for name in squad}
        for name, identifier in match["info"]["registry"]["people"].items():
            if name in playing:
                by_name[name].add(identifier)
    return by_name


def match_game_players(players, by_name):
    matches = {}
    unresolved = []
    for player in players:
        name = player["player_name"]
        if name in NO_MATCH:
            unresolved.append((name, 0))
            continue
        alias = MANUAL_NAMES.get(name)
        if alias:
            choices = set(by_name.get(alias, ()))
        else:
            choices = {identifier for label, ids in by_name.items()
                       if normalized(label) == normalized(name) for identifier in ids}
            if not choices:
                first = normalized(name.split()[0])[:1]
                surname = normalized(name.split()[-1])
                choices = {identifier for label, ids in by_name.items()
                           if normalized(label.split()[-1]) == surname
                           and normalized(label.split()[0])[:1] == first
                           for identifier in ids}
        if len(choices) == 1:
            matches[player["player_id"]] = next(iter(choices))
        else:
            unresolved.append((name, len(choices)))
    return matches, unresolved


def tally(matches):
    yearly = defaultdict(lambda: defaultdict(empty_stats))
    for year, match in matches:
        registry = match["info"]["registry"]["people"]
        for squad in match["info"]["players"].values():
            for name in squad:
                yearly[year][registry[name]]["matches"] += 1
        for innings in match["innings"]:
            for over in innings["overs"]:
                for ball in over["deliveries"]:
                    batter = yearly[year][registry[ball["batter"]]]
                    bowler = yearly[year][registry[ball["bowler"]]]
                    extras = ball.get("extras", {})
                    batter_runs = ball["runs"]["batter"]
                    batter["runs"] += batter_runs
                    batter["balls"] += "wides" not in extras
                    batter["fours"] += batter_runs == 4
                    batter["sixes"] += batter_runs == 6
                    legal = "wides" not in extras and "noballs" not in extras
                    bowler["bowling_balls"] += legal
                    bowler["conceded"] += ball["runs"]["total"] - extras.get("byes", 0) - extras.get("legbyes", 0) - extras.get("penalty", 0)
                    bowler["dots"] += legal and ball["runs"]["total"] == 0
                    for wicket in ball.get("wickets", []):
                        if wicket["kind"] not in ("run out", "retired hurt", "retired out", "obstructing the field"):
                            bowler["wickets"] += 1
    return yearly


def aggregate(yearly, identifier, years):
    result = empty_stats()
    if identifier:
        for year in years:
            for key, value in yearly[year][identifier].items():
                result[key] += value
    return result


def main():
    source = json.loads((ROOT / "data/ai/sheet-data.json").read_text())
    players = source["tables"]["playerMaster.Players"]
    request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "DugoutX auction research"})
    archive = urllib.request.urlopen(request, timeout=45).read()
    matches = list(read_matches(archive))
    by_name = player_ids(matches)
    ids, unresolved = match_game_players(players, by_name)
    yearly = tally(matches)
    rows = []
    for season in (2022, 2023, 2024, 2025, 2026, 2027):
        for player in players:
            identifier = ids.get(player["player_id"])
            prior = aggregate(yearly, identifier, range(2008, season))
            recent = aggregate(yearly, identifier, (season - 1,))
            row = {"season": season, "player_id": player["player_id"],
                   "role": player["role"],
                   "overseas": int(str(player.get("overseas", "No")).lower() == "yes"),
                   "has_prior_ipl": int(prior["matches"] > 0)}
            for key, value in prior.items():
                row[f"career_{key}"] = value
            for key, value in recent.items():
                row[f"previous_{key}"] = value
            rows.append(row)
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(matches)} IPL matches; {len(ids)}/{len(players)} player names resolved; {len(rows)} pre-auction rows")
    print("Unresolved names:", ", ".join(name for name, _ in unresolved))


if __name__ == "__main__":
    main()
