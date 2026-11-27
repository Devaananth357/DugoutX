# Auction and retention model review

## Historical auction prices

The training set contains 406 sales matched to DugoutX players from the [official IPL sold lists](https://www.iplt20.com/auction/2026/sold) for 2022–2026. Player features are reconstructed from [Cricsheet IPL ball-by-ball data](https://cricsheet.org/downloads/), using only matches **before** each auction year. The source archive stays out of the repository; the derived features are in `data/ml/historical-ipl-features.csv`. Cricsheet data is provided under its [Open Data Commons Attribution license](https://cricsheet.org/licensing/).

The 2026 auction was left untouched for testing. Training on 334 sales from 2022–2025 gave a mean absolute price error of **₹2.058 crore** on 72 sales from 2026. The training-price median scored ₹2.424 crore and the previous model scored ₹3.438 crore. After this test, the model was refit on all 406 sales to produce current estimates. Bidding still applies squad needs, purse constraints, price floors, and competition; the model does not dictate a fixed sale price.

The previous sold/unsold classifier was removed from live bidding. When rebuilt with pre-auction information, its 2026 holdout Brier score was worse than a simple sale-rate baseline, so its apparently good earlier score was misleading.

## Official retention decisions

The [IPL 2025 mega-auction retention announcement](https://www.iplt20.com/news/article/tata-ipl-2025-player-retentions-list-announced) labels 45 retained players among 160 game-roster players who appeared in the 2024 IPL. Andre Russell, the one remaining official retention, is absent from the game roster. The retention model uses pre-2025 IPL data and was tested by leaving one franchise out at a time. It found **30 of 45** actual retentions in each team's top-ranked slots, versus **23 of 45** for the previous ranking. AUC improved from 0.746 to 0.820; Brier error improved from 0.168 to 0.151. The model is trained on one mega-auction year, so future retention behavior remains uncertain.

## Auction replay and game behavior

The 2026 held-out replay compares estimated final prices with the [official final sale prices](https://www.iplt20.com/auction/2026/sold). The official list does not contain chronological bids, so this is a final-price comparison rather than a reconstruction of bid sequences. The largest misses were rare high-price sales: Cameron Green was ₹25.2 crore against a ₹2.19 crore estimate, while two ₹14.2 crore sales were estimated at ₹0.71 crore. Across all 72 sales the model underpredicted by ₹0.959 crore on average. This is a known limitation; game bidding retains expert price floors and the game's practical price limits rather than chasing a few exceptional real sales.

In 500 seeded full auctions using the real game roster and learned retention choices, all **5,000 squads** were valid, with 22–25 players and the required role balance. Average remaining purse was **₹0.054 crore**. Four teams finished at or above ₹1 crore because the 25-player cap prevented another purchase. A further 100 synthetic auctions and 100 synthetic retention auctions each produced 1,000 valid squads. These tests cover auction construction and budgets, not real player-specific price accuracy.
