/** Controlled regression check for repeated defensive fielding. */
import { SHEET_PLAYERS } from "../../src/lib/ai/sheet-data";
import { liveDeliveryProbabilities } from "../../src/lib/ai/match-simulator";
import { nextDefensiveFieldBalls } from "../../src/lib/ai/field-pressure";
import type { PitchType } from "../../src/lib/ai/types";

const pitches: PitchType[] = ["Flat", "Slow", "Dry", "Green", "Bouncy"];
const battingApproaches = ["Defend", "Rotate", "Attack"] as const;
const bowlingApproaches = ["Attack", "Balanced", "Contain"] as const;
const bowlers = [127, 52].map(id => SHEET_PLAYERS.find(player => player.id === id)!);
const runs = [0, 1, 2, 3, 4, 6, 0];
const expectedRuns = (probabilities: number[]) =>
  probabilities.reduce((total, probability, index) => total + probability * runs[index], 0);

let cases = 0, wicketChanges = 0, runReversals = 0, belowAttacking = 0;
let initialRuns = 0, midRuns = 0, sustainedRuns = 0, attackingRuns = 0;
for (const batter of SHEET_PLAYERS) {
  for (const bowler of bowlers) {
    for (const pitch of pitches) {
      for (const over of [3, 10, 18]) {
        for (const battingApproach of battingApproaches) {
          for (const bowlingApproach of bowlingApproaches) {
            const context = {
              batter, bowler, pitch, over, battingApproach, bowlingApproach,
              ballsFaced: 20, runsScored: 25, fours: 2, sixes: 1,
              inningsSeed: `field-audit:${batter.id}:${bowler.id}`,
              ballsAgainstBowler: 8, fieldingRating: 75, wickets: 3,
              battingPosition: batter.battingPosition ?? 5,
              ballsSinceWicket: 8, bowlerRuns: 20,
            };
            const fresh = liveDeliveryProbabilities({
              ...context, field: "Defensive", defensiveFieldBalls: 0,
            }).probabilities;
            const sustained = liveDeliveryProbabilities({
              ...context, field: "Defensive", defensiveFieldBalls: 24,
            }).probabilities;
            const threshold = liveDeliveryProbabilities({
              ...context, field: "Defensive", defensiveFieldBalls: 12,
            }).probabilities;
            const mid = liveDeliveryProbabilities({
              ...context, field: "Defensive", defensiveFieldBalls: 18,
            }).probabilities;
            const attacking = liveDeliveryProbabilities({
              ...context, field: "Attacking", defensiveFieldBalls: 0,
            }).probabilities;
            cases++;
            if ([threshold, mid, sustained].some(value =>
              Math.abs(fresh[6] - value[6]) > 1e-12)) wicketChanges++;
            if (Math.abs(expectedRuns(threshold) - expectedRuns(fresh)) > 1e-12 ||
              expectedRuns(mid) <= expectedRuns(fresh) ||
              expectedRuns(sustained) <= expectedRuns(mid)) runReversals++;
            if (expectedRuns(sustained) <= expectedRuns(attacking)) belowAttacking++;
            initialRuns += expectedRuns(fresh);
            midRuns += expectedRuns(mid);
            sustainedRuns += expectedRuns(sustained);
            attackingRuns += expectedRuns(attacking);
          }
        }
      }
    }
  }
}
const result = {
  cases, wicketChanges, runReversals, belowAttacking,
  expectedRunsPer120: {
    freshDefensive: Math.round(initialRuns / cases * 1200) / 10,
    after18DefensiveBalls: Math.round(midRuns / cases * 1200) / 10,
    sustainedDefensive: Math.round(sustainedRuns / cases * 1200) / 10,
    attacking: Math.round(attackingRuns / cases * 1200) / 10,
  },
  resetAfterOtherField:
    nextDefensiveFieldBalls(nextDefensiveFieldBalls(24, "Balanced"), "Defensive") === 1,
};
console.log(JSON.stringify(result, null, 2));
if (wicketChanges || runReversals || belowAttacking || !result.resetAfterOtherField)
  process.exitCode = 1;
