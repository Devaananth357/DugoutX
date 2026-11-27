# Auction model review

## Real auction evidence

The [official IPL auction pages](https://www.iplt20.com/auction/2025/sold) supplied 262 matched sale prices and 160 matched final unsold outcomes from 2024–2026. The source of each observation is stored in `data/ml/official-auction-prices.csv` or `data/ml/official-auction-outcomes.csv`. A player initially unsold but later bought is counted as sold.

The 2026 auction was held out while training on 2024–2025. On 72 held-out sale prices, the real-price model's mean absolute error was ₹2.294 crore, against ₹2.431 crore for the training-price median. The live 90% real-price and 10% prior-price blend had ₹2.375 crore error on the same holdout. The blend prevents the smaller 2026 auction sample from disrupting squad construction. The model was then refit on all three seasons and its values promoted to live bidding.

On 119 held-out sold and unsold outcomes, the sale model scored 0.781 AUC and 0.196 Brier error, compared with 0.239 Brier error from always predicting the training sale rate. Its probabilities make a modest adjustment to AI bids; squad needs and expert price floors still govern decisions. Sale probability describes players **listed for auction**. It should not be read as the chance that a retained player enters an auction. Retention choices still use the previous model because no real retention outcome test is available.

## Full auction behavior

In 500 seeded auctions with the game's real player pool, all 5,000 AI squads were valid and had 22–25 players, with required openers, keepers, all-rounders, pace bowlers and spinners. Mean remaining purse was ₹0.073 crore. Two teams, both already at the 25-player limit, ended with ₹1.04 and ₹1.11 crore. The cap prevents buying another player, so a universal sub-₹1 crore guarantee would require changing the 25-player rule or artificially inflating a final winning bid.

The live bidder now aims to spend its available purse rather than reserving money after its squad is built. Actual auction prices can still differ from model estimates as teams compete, and the model's held-out error is an average rather than a per-player guarantee.
