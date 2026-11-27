"""Train a retention ranking from official 2025 mega-auction decisions."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / "data/ml/historical-ipl-features.csv"
LABELS = ROOT / "data/ml/official-retention-2025.csv"
PRIOR = ROOT / "data/ml/player-market-values.prior.json"
CANDIDATE = ROOT / "data/ml/retention-probabilities.candidate.json"
LIVE = ROOT / "data/ml/retention-probabilities.json"
REPORT = ROOT / "data/ml/real-retention-training-report.json"
MODEL = ROOT / "data/ml/models/official_retention.joblib"
NUMERIC = ["overseas", "has_prior_ipl"] + [
    f"{window}_{stat}"
    for window in ("career", "previous")
    for stat in ("matches", "runs", "balls", "fours", "sixes", "wickets",
                 "bowling_balls", "conceded", "dots")
]
FEATURES = NUMERIC + ["role"]


def prepared(frame):
    result = frame.copy()
    result[NUMERIC] = np.log1p(result[NUMERIC])
    return result


def pipeline():
    return Pipeline([
        ("features", ColumnTransformer([
            ("numeric", StandardScaler(), NUMERIC),
            ("role", OneHotEncoder(handle_unknown="ignore"), ["role"]),
        ])),
        ("model", LogisticRegression(C=.1, max_iter=1000)),
    ])


def top_team_hits(frame, scores):
    total = 0
    for _, team in frame.groupby("team"):
        positions = team.index.to_numpy()
        picks = positions[np.argsort(-scores[positions])[:int(team.retained.sum())]]
        total += int(frame.iloc[picks].retained.sum())
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--promote", action="store_true")
    args = parser.parse_args()
    history = pd.read_csv(HISTORY)
    labels = pd.read_csv(LABELS)
    frame = prepared(labels.merge(history, on=["season", "player_id"]))
    predicted = np.zeros(len(frame))
    for train, test in LeaveOneGroupOut().split(frame, frame.retained, frame.team):
        model = pipeline()
        model.fit(frame.iloc[train][FEATURES], frame.iloc[train].retained)
        predicted[test] = model.predict_proba(frame.iloc[test][FEATURES])[:, 1]
    prior = json.loads(PRIOR.read_text())
    prior_scores = np.array([prior[str(player_id)]["retentionProbability"] for player_id in frame.player_id])
    report = {
        "source": "Official IPL 2025 mega-auction retention list; Cricsheet IPL deliveries through 2024",
        "candidates": len(frame), "retained": int(frame.retained.sum()),
        "validation": "Leave one franchise out",
        "holdoutAuc": round(roc_auc_score(frame.retained, predicted), 3),
        "holdoutBrier": round(brier_score_loss(frame.retained, predicted), 3),
        "holdoutTopTeamHits": top_team_hits(frame, predicted),
        "priorAuc": round(roc_auc_score(frame.retained, prior_scores), 3),
        "priorBrier": round(brier_score_loss(frame.retained, prior_scores), 3),
        "priorTopTeamHits": top_team_hits(frame, prior_scores),
        "note": "One mega-auction season only; one official retained player is absent from the game roster.",
    }
    model = pipeline()
    model.fit(frame[FEATURES], frame.retained)
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)
    current = prepared(history[history.season == 2027].sort_values("player_id"))
    probabilities = model.predict_proba(current[FEATURES])[:, 1]
    output = {str(player_id): round(float(probability), 3)
              for player_id, probability in zip(current.player_id, probabilities)}
    CANDIDATE.write_text(json.dumps(output, indent=2) + "\n")
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    if args.promote:
        LIVE.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
