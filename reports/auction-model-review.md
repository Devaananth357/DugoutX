# Auction model review

## Official price data

The [IPL auction sold lists](https://www.iplt20.com/auction/2025/sold) supplied 262 sale records matching DugoutX players: 47 from 2024, 143 from 2025, and 72 from 2026. The records are in `data/ml/official-auction-prices.csv`, with a source URL for every row. The training script reserves 2026 as a season holdout and writes a candidate model separately from the live game model.

The candidate's 2026 mean absolute price error is ₹2.788 crore, worse than ₹2.431 crore from simply using the training set's median price. The 2026 auction was a smaller auction than the 2025 mega auction, and the data includes sold players only. This model is **not promoted** to live bidding. Retention and unsold likelihood also need real outcome labels before claiming predictive accuracy.

## Bidding behavior

The live bidder still uses the previous price estimates, but now chooses a team-specific squad target of 22–25 players and leaves a small, varying purse reserve. It continues to protect the required openers, keepers, all-rounders, pace bowlers, spinners, and overseas limit.

In 100 full auctions with the real roster, all 1,000 squads met the balance checks and reached 22–25 players. Average purse remaining was ₹0.38 crore. Four teams finished with at least ₹1 crore; the highest was ₹1.25 crore. This is a game-behavior test, not evidence that the market prices match real auctions.
