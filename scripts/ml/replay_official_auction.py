"""Replay held-out official auction prices against pre-auction estimates.

The official sold/unsold lists do not expose chronological bids. This checks
the final market results without pretending to reconstruct unavailable bids.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error

from train_real_auction_prices import FEATURES, HISTORY, SALES, pipeline, prepare

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "data/ml/official-auction-replay-report.json"


def group(frame):
    actual = frame.winning_bid_cr.to_numpy()
    predicted = frame.predicted_cr.to_numpy()
    return {
        "players": len(frame),
        "actualAverageCr": round(float(actual.mean()), 3),
        "predictedAverageCr": round(float(predicted.mean()), 3),
        "meanAbsoluteErrorCr": round(mean_absolute_error(actual, predicted), 3),
        "biasCr": round(float((predicted - actual).mean()), 3),
    }


def main():
    history = pd.read_csv(HISTORY)
    sales = pd.read_csv(SALES)
    frame = prepare(sales.merge(history, on=["season", "player_id"]))
    train = frame[frame.season < 2026]
    test = frame[frame.season == 2026].copy()
    model = pipeline()
    model.fit(train[FEATURES], np.log1p(train.winning_bid_cr))
    test["predicted_cr"] = np.expm1(model.predict(test[FEATURES]))
    test["absolute_error_cr"] = abs(test.predicted_cr - test.winning_bid_cr)
    bands = {
        "under_3cr": test[test.winning_bid_cr < 3],
        "3_to_8cr": test[(test.winning_bid_cr >= 3) & (test.winning_bid_cr < 8)],
        "8_to_18cr": test[(test.winning_bid_cr >= 8) & (test.winning_bid_cr < 18)],
        "18cr_and_above": test[test.winning_bid_cr >= 18],
    }
    report = {
        "source": "https://www.iplt20.com/auction/2026/sold",
        "holdoutSeason": 2026,
        "trainedOn": sorted(train.season.unique().astype(int).tolist()),
        "overall": group(test),
        "byRole": {role: group(part) for role, part in test.groupby("role")},
        "byActualPrice": {band: group(part) for band, part in bands.items() if len(part)},
        "largestErrors": [
            {"player": row.name, "actualCr": round(row.winning_bid_cr, 2),
             "predictedCr": round(row.predicted_cr, 2),
             "errorCr": round(row.absolute_error_cr, 2)}
            for row in test.nlargest(10, "absolute_error_cr").itertuples()
        ],
        "limitation": "Final sale prices only; no chronological bid-by-bid trace is available.",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
