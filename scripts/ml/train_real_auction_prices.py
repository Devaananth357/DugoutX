"""Train prices on official IPL sales; reserve 2026 as a season holdout."""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/ml/player_market_training.csv"
SALES = ROOT / "data/ml/official-auction-prices.csv"
OUTPUT = ROOT / "data/ml/player-market-values.candidate.json"
REPORT = ROOT / "data/ml/real-auction-training-report.json"
MODEL = ROOT / "data/ml/models/official_price.joblib"
CATEGORICAL = ["role", "nationality", "consistency_type"]
NUMERIC = [
    "overseas", "capped", "batting_rating", "bowling_rating", "fielding_rating",
    "form_rating", "confidence", "fitness", "expected_strike_rate",
    "wicket_taking_rating", "death_rating", "brand_value", "leadership_value",
    "role_scarcity", "availability", "age_market_factor", "core_team_affinity",
]
FEATURES = CATEGORICAL + NUMERIC


def pipeline():
    return Pipeline([
        ("features", ColumnTransformer([
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("number", "passthrough", NUMERIC),
        ])),
        ("model", ExtraTreesRegressor(
            n_estimators=300, min_samples_leaf=2, max_features=.85,
            random_state=42, n_jobs=-1,
        )),
    ])


def main():
    players = pd.read_csv(DATA)
    sales = pd.read_csv(SALES)
    joined = sales.merge(players, on="player_id", suffixes=("_sale", ""))
    train = joined[joined.season < 2026]
    holdout = joined[joined.season == 2026]
    model = pipeline()
    model.fit(train[FEATURES], train.winning_bid_cr)
    test_predictions = model.predict(holdout[FEATURES])
    baseline = [train.winning_bid_cr.median()] * len(holdout)
    holdout_mae = mean_absolute_error(holdout.winning_bid_cr, test_predictions)
    baseline_mae = mean_absolute_error(holdout.winning_bid_cr, baseline)
    # Fit all observed seasons only after evaluating the untouched 2026 season.
    model.fit(joined[FEATURES], joined.winning_bid_cr)
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)
    predictions = model.predict(players[FEATURES])
    observed_ids = set(sales.player_id)
    output = {}
    for index, row in players.iterrows():
        midpoint = max(.5, min(20.0, float(predictions[index])))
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
    report = {
        "source": "Official IPL sold lists, 2024–2026",
        "sales": len(sales), "matchedSaleRecords": len(joined),
        "trainSeasons": [2024, 2025], "holdoutSeason": 2026,
        "trainRows": len(train), "holdoutRows": len(holdout),
        "holdoutPriceMaeCr": round(holdout_mae, 3),
        "holdoutMedianBaselineMaeCr": round(baseline_mae, 3),
        "note": "Sold-player prices only; unsold probability and retention remain unvalidated.",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
