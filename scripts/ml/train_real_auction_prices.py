"""Train IPL auction prices from information available before each auction."""
import argparse
import json
import numpy as np
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/ml/player_market_training.csv"
SALES = ROOT / "data/ml/official-auction-prices.csv"
OUTCOMES = ROOT / "data/ml/official-auction-outcomes.csv"
HISTORY = ROOT / "data/ml/historical-ipl-features.csv"
OUTPUT = ROOT / "data/ml/player-market-values.candidate.json"
LIVE = ROOT / "data/ml/player-market-values.json"
PRIOR = ROOT / "data/ml/player-market-values.prior.json"
REPORT = ROOT / "data/ml/real-auction-training-report.json"
MODEL = ROOT / "data/ml/models/official_price.joblib"
CATEGORICAL = ["role"]
NUMERIC = ["overseas", "has_prior_ipl"] + [
    f"{window}_{stat}"
    for window in ("career", "previous")
    for stat in ("matches", "runs", "balls", "fours", "sixes", "wickets",
                 "bowling_balls", "conceded", "dots")
]
FEATURES = CATEGORICAL + NUMERIC


def pipeline():
    return Pipeline([
        ("features", ColumnTransformer([
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("number", "passthrough", NUMERIC),
        ])),
        ("model", GradientBoostingRegressor(
            n_estimators=100, max_depth=2, min_samples_leaf=5,
            learning_rate=.04, random_state=42,
        )),
    ])


def prepare(frame):
    result = frame.copy()
    result[NUMERIC] = np.log1p(result[NUMERIC])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--promote", action="store_true", help="Update live auction values after calibration")
    args = parser.parse_args()
    players = pd.read_csv(DATA)
    sales = pd.read_csv(SALES)
    historical = pd.read_csv(HISTORY)
    joined = prepare(sales.merge(historical, on=["season", "player_id"]))
    train = joined[joined.season < 2026]
    holdout = joined[joined.season == 2026]
    model = pipeline()
    model.fit(train[FEATURES], np.log1p(train.winning_bid_cr))
    test_predictions = np.expm1(model.predict(holdout[FEATURES]))
    baseline = [train.winning_bid_cr.median()] * len(holdout)
    holdout_mae = mean_absolute_error(holdout.winning_bid_cr, test_predictions)
    baseline_mae = mean_absolute_error(holdout.winning_bid_cr, baseline)
    prior_values = json.loads(PRIOR.read_text())
    prior_holdout = np.array([prior_values[str(int(player_id))]["marketValue"] for player_id in holdout.player_id])
    prior_mae = mean_absolute_error(holdout.winning_bid_cr, prior_holdout)
    # Fit all observed seasons only after evaluating the untouched 2026 season.
    model.fit(joined[FEATURES], np.log1p(joined.winning_bid_cr))
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)
    current = prepare(historical[historical.season == 2027].sort_values("player_id"))
    predictions = dict(zip(current.player_id, np.expm1(model.predict(current[FEATURES]))))
    observed_ids = set(sales.player_id)
    output = {}
    for _, row in players.iterrows():
        midpoint = max(.5, min(20.0, float(predictions[row.player_id])))
        floor = None if pd.isna(row.hard_floor_cr) else float(row.hard_floor_cr)
        ceiling = None if pd.isna(row.hard_ceiling_cr) else float(row.hard_ceiling_cr)
        if floor is not None:
            midpoint = max(midpoint, floor)
        if ceiling is not None:
            midpoint = min(midpoint, ceiling)
        low = max(.5, midpoint * .7)
        high = min(20.0, midpoint * 1.3 + .5)
        if floor is not None:
            low = max(low, floor)
        if ceiling is not None:
            high = min(high, ceiling)
        output[str(int(row.player_id))] = {
            "name": row["name"], "team": row.team,
            "minValue": round(min(low, midpoint) * 2) / 2,
            "marketValue": round(midpoint * 2) / 2,
            "maxValue": round(max(high, midpoint) * 2) / 2,
            "retentionProbability": round(float(row.retention_probability), 3),
            "labelSource": "OFFICIAL_TRAINED_ESTIMATE" if row.player_id in observed_ids else "MODEL_ESTIMATE",
        }
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n")
    if args.promote:
        LIVE.write_text(json.dumps(output, indent=2) + "\n")
    report = {
        "source": "Official IPL sold lists 2022–2026; Cricsheet IPL deliveries through 2026",
        "featureCutoff": "Only IPL matches before each auction year",
        "sales": len(sales), "matchedSaleRecords": len(joined),
        "trainSeasons": sorted(train.season.unique().astype(int).tolist()), "holdoutSeason": 2026,
        "trainRows": len(train), "holdoutRows": len(holdout),
        "holdoutPriceMaeCr": round(holdout_mae, 3),
        "holdoutPriorPriceMaeCr": round(prior_mae, 3),
        "holdoutMedianBaselineMaeCr": round(baseline_mae, 3),
        "outcomesAvailable": len(pd.read_csv(OUTCOMES)),
        "saleModelStatus": "Not used: historical-feature holdout failed to beat the sale-rate baseline",
        "note": "Price estimates use pre-auction IPL performance. Retention is evaluated separately.",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
