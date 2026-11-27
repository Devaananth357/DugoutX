# Match simulation audit

Run `npm exec --yes --package=tsx@4.23.15 -- tsx scripts/ml/audit_match_simulation.ts` to regenerate the [full results](match-simulation-audit.json).

## Coverage

- All 300 roster players were tested as batters; all 178 bowling-capable players were also tested as bowlers.
- Each player received 100 independently sampled deliveries in each of 135 combinations: five pitches, three batting approaches, three bowling approaches, and three field settings. This is 13,500 batting deliveries per player and 6.45 million sampled deliveries overall.
- An additional 500 full matches were simulated, 100 on each pitch.
- The opponent pool contains low, middle, and high rated representatives of each relevant player role. Match state varies across powerplay, middle overs, death overs, and recent wickets.

## Main results

| Setting | Runs per 120 balls | Wickets per 120 balls |
| --- | ---: | ---: |
| Batting: defend | 114.5 | 4.1 |
| Batting: rotate | 150.1 | 6.3 |
| Batting: attack | 176.4 | 8.8 |
| Bowling: attack | 151.4 | 7.7 |
| Bowling: balanced | 147.9 | 6.7 |
| Bowling: contain | 141.8 | 4.7 |
| Field: attacking | 160.6 | 7.6 |
| Field: balanced | 151.9 | 6.7 |
| Field: defensive | 128.5 | 4.8 |

These are controlled comparisons with the same mix of players and match contexts, not projected scores for real innings. Specialist batters averaged 181.3 runs per 120 sampled balls; specialist pace and spin players each averaged about 108. The six rate fell from 4.68% in normal play to 3.58% during the first three balls after a wicket. Across the full grid, sampled runs and wickets stayed close to the engine's predicted rates, and all probability vectors were valid.

## Full matches by pitch

| Pitch | Average innings | Average wickets | Innings above 220 (of 200) |
| --- | ---: | ---: | ---: |
| Flat | 207.3 | 5.7 | 88 |
| Slow | 161.4 | 6.6 | 4 |
| Dry | 183.4 | 6.2 | 40 |
| Green | 163.0 | 6.7 | 14 |
| Bouncy | 180.9 | 6.4 | 35 |

None of the 1,000 innings exceeded ten wickets, no bowler delivered more than four overs, and no specialist bowler appeared in the first four batting positions. The flat-pitch scoring rate stands out: 44% of innings passed 220. It needs comparison against pitch-labelled real matches before deciding whether to lower it.

## Accuracy limit

The existing trained delivery model records 80,971 training deliveries from 2021–2025 and a separate 16,661-delivery 2026 holdout. Its holdout log loss is 1.5076, compared with 1.5177 for a phase-only baseline, a relative improvement of about 0.7%. This validates only the learned delivery prior. Player ratings, pitch effects, approaches, and field settings are additional game rules; the synthetic audit checks their behavior but cannot measure their real-world accuracy. A player can receive 13,500 sampled balls without 13,500 actual IPL balls to compare against.

An independent historical pitch and player comparison would require match data with comparable player and pitch labels. The official [Cricsheet IPL download](https://cricsheet.org/downloads/) was unavailable to the audit environment during this run, so no new real-match accuracy claim is made.

## Sustained defensive field check

Run `npm exec --yes --package=tsx@4.23.15 -- tsx scripts/ml/test_field_pressure.ts` to repeat this check. Across 81,000 controlled batter, bowler, pitch, phase, and approach cases, a fresh defensive field allowed 121.8 expected runs per 120 balls. After 24 consecutive defensive balls, it allowed 170.1; an attacking field allowed 152.5. The defensive field's wicket probability stayed exactly the same as the streak grew in every case. Playing a legal ball with a different field resets the streak.
