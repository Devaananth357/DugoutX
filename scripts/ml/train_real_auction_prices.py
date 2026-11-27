"""Train prices on official IPL sales; reserve 2026 as a season holdout."""
import argparse
import json
import numpy as np
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, mean_absolute_error, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/ml/player_market_training.csv"
SALES = ROOT / "data/ml/official-auction-prices.csv"
OUTCOMES = ROOT / "data/ml/official-auction-outcomes.csv"
OUTPUT = ROOT / "data/ml/player-market-values.candidate.json"
LIVE = ROOT / "data/ml/player-market-values.json"
PRIOR = ROOT / "data/ml/player-market-values.prior.json"
REPORT = ROOT / "data/ml/real-auction-training-report.json"
MODEL = ROOT / "data/ml/models/official_price.joblib"
OUTCOME_MODEL = ROOT / "data/ml/models/official_sale_probability.joblib"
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
        ("model", RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3, max_features=.85,
            random_state=42, n_jobs=-1,
        )),
    ])


def outcome_pipeline():
    return Pipeline([
        ("features", ColumnTransformer([
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("number", StandardScaler(), NUMERIC),
        ])),
        ("model", LogisticRegression(max_iter=1000, C=.1)),
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--promote", action="store_true", help="Update the live auction values with the calibrated blend")
    args = parser.parse_args()
    players = pd.read_csv(DATA)
    sales = pd.read_csv(SALES)
    joined = sales.merge(players, on="player_id", suffixes=("_sale", ""))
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
    blended_holdout = .9 * test_predictions + .1 * prior_holdout
    blended_mae = mean_absolute_error(holdout.winning_bid_cr, blended_holdout)
    # Fit all observed seasons only after evaluating the untouched 2026 season.
    model.fit(joined[FEATURES], np.log1p(joined.winning_bid_cr))
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)
    predictions = np.expm1(model.predict(players[FEATURES]))
    outcomes = pd.read_csv(OUTCOMES).merge(players, on="player_id", suffixes=("_outcome", ""))
    outcome_train = outcomes[outcomes.season < 2026]
    outcome_holdout = outcomes[outcomes.season == 2026]
    sale_model = outcome_pipeline()
    sale_model.fit(outcome_train[FEATURES], outcome_train.sold)
    holdout_sale_prob = sale_model.predict_proba(outcome_holdout[FEATURES])[:, 1]
    sale_brier = brier_score_loss(outcome_holdout.sold, holdout_sale_prob)
    sale_baseline = brier_score_loss(
        outcome_holdout.sold,
        [outcome_train.sold.mean()] * len(outcome_holdout),
    )
    sale_auc = roc_auc_score(outcome_holdout.sold, holdout_sale_prob)
    sale_model.fit(outcomes[FEATURES], outcomes.sold)
    joblib.dump(sale_model, OUTCOME_MODEL)
    sale_probabilities = sale_model.predict_proba(players[FEATURES])[:, 1]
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
            "saleProbability": round(float(sale_probabilities[index]), 3),
            "labelSource": "OFFICIAL_TRAINED_ESTIMATE" if row.player_id in observed_ids else "MODEL_ESTIMATE",
        }
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n")
    if args.promote:
        live = {}
        for player_id, estimate in output.items():
            prior = prior_values[player_id]
            live[player_id] = {**estimate}
            for key in ("minValue", "marketValue", "maxValue"):
                live[player_id][key] = round((.9 * estimate[key] + .1 * prior[key]) * 2) / 2
        LIVE.write_text(json.dumps(live, indent=2) + "\n")
    report = {
        "source": "Official IPL sold and unsold lists, 2024–2026",
        "sales": len(sales), "matchedSaleRecords": len(joined),
        "trainSeasons": [2024, 2025], "holdoutSeason": 2026,
        "trainRows": len(train), "holdoutRows": len(holdout),
        "holdoutPriceMaeCr": round(holdout_mae, 3),
        "holdoutBlendedPriceMaeCr": round(blended_mae, 3),
        "holdoutMedianBaselineMaeCr": round(baseline_mae, 3),
        "outcomes": len(outcomes), "outcomeTrainRows": len(outcome_train),
        "outcomeHoldoutRows": len(outcome_holdout),
        "holdoutSaleAuc": round(sale_auc, 3),
        "holdoutSaleBrier": round(sale_brier, 3),
        "holdoutSaleBaselineBrier": round(sale_baseline, 3),
        "note": "Auction prices and sale outcomes are season-held-out estimates; retention remains unvalidated.",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
