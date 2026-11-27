/**
 * Reproducible synthetic delivery audit of the live match engine.
 * Run: npm exec --yes --package=tsx@4.23.15 -- tsx scripts/ml/audit_match_simulation.ts
 * Each player is sampled for 100 deliveries in every tactical combination.
 * These independent deliveries test model behavior; they are not historical accuracy estimates.
 */
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { SHEET_PLAYERS } from "../../src/lib/ai/sheet-data";
import { liveDeliveryProbabilities, simulateT20Match } from "../../src/lib/ai/match-simulator";
import { selectLineup } from "../../src/lib/ai/lineup";
import { getTeamRoster } from "../../src/lib/ai/sheet-data";
import { seededUnit } from "../../src/lib/ai/math";
import type { AiPlayer, PitchType } from "../../src/lib/ai/types";
import model from "../../data/ai/match-outcome-model.json";

const pitches: PitchType[] = ["Flat", "Slow", "Dry", "Green", "Bouncy"];
const battingApproaches = ["Defend", "Rotate", "Attack"] as const;
const bowlingApproaches = ["Attack", "Balanced", "Contain"] as const;
const fields = ["Attacking", "Balanced", "Defensive"] as const;
const ballsPerCell = 100;
const runsByOutcome = [0, 1, 2, 3, 4, 6, 0];

type Totals = {
  balls: number; runs: number; wickets: number; fours: number; sixes: number;
  dots: number; expectedRuns: number; expectedWickets: number; expectedSixes: number;
};
const empty = (): Totals => ({ balls: 0, runs: 0, wickets: 0, fours: 0, sixes: 0,
  dots: 0, expectedRuns: 0, expectedWickets: 0, expectedSixes: 0 });
const groups = new Map<string, Totals>();
const get = (key: string) => {
  let totals = groups.get(key);
  if (!totals) { totals = empty(); groups.set(key, totals); }
  return totals;
};
const round = (value: number) => Math.round(value * 1000) / 1000;
const rate = (totals: Totals) => ({
  balls: totals.balls,
  runsPer120: round(totals.runs * 120 / totals.balls),
  wicketsPer120: round(totals.wickets * 120 / totals.balls),
  fourPct: round(totals.fours * 100 / totals.balls),
  sixPct: round(totals.sixes * 100 / totals.balls),
  dotPct: round(totals.dots * 100 / totals.balls),
  expectedRunsPer120: round(totals.expectedRuns * 120 / totals.balls),
  expectedWicketsPer120: round(totals.expectedWickets * 120 / totals.balls),
  expectedSixPct: round(totals.expectedSixes * 100 / totals.balls),
});

function representatives(players: AiPlayer[], rating: (player: AiPlayer) => number) {
  const sorted = [...players].sort((a, b) => rating(a) - rating(b));
  return [0.15, 0.5, 0.85].map(quantile =>
    sorted[Math.floor(quantile * (sorted.length - 1))]);
}
const bowlingOpponents = ["PACE", "SPIN", "AR"].flatMap(role =>
  representatives(SHEET_PLAYERS.filter(player => player.role === role), player => player.bowling));
const battingOpponents = ["BAT", "WK", "AR"].flatMap(role =>
  representatives(SHEET_PLAYERS.filter(player => player.role === role), player => player.batting));
const bowlingPlayers = SHEET_PLAYERS.filter(player =>
  player.role === "PACE" || player.role === "SPIN" || player.role === "AR");
const teams = ["CHE", "MUM", "BLR", "KOL", "DEL", "HYD", "PUN", "RAJ", "LKN", "GUJ"];

let invalidProbabilities = 0;
function sample(
  player: AiPlayer, opponent: AiPlayer, perspective: "batting" | "bowling",
  pitch: PitchType, battingApproach: typeof battingApproaches[number],
  bowlingApproach: typeof bowlingApproaches[number], field: typeof fields[number], index: number,
) {
  const batter = perspective === "batting" ? player : opponent;
  const bowler = perspective === "bowling" ? player : opponent;
  const over = (index * 7) % 20;
  const ballsFaced = (index * 13) % 43;
  const wickets = over < 6 ? index % 3 : over < 16 ? 2 + index % 4 : 4 + index % 4;
  const runsScored = Math.round(ballsFaced * batter.batting / 75);
  const result = liveDeliveryProbabilities({
    batter, bowler, pitch, over, ballsFaced, runsScored,
    fours: Math.floor(runsScored / 22), sixes: Math.floor(runsScored / 45),
    inningsSeed: `audit:${perspective}:${player.id}:${index}`,
    ballsAgainstBowler: index % 16,
    battingApproach, bowlingApproach, field,
    fieldingRating: 75, wickets,
    battingPosition: batter.battingPosition ?? (batter.role === "PACE" || batter.role === "SPIN" ? 10 : 4),
    ballsSinceWicket: index % 15,
    bowlerRuns: index % 32,
    outfieldSpeed: 70, boundaryMetres: 70,
  });
  const probabilities = result.probabilities;
  const sum = probabilities.reduce((value, probability) => value + probability, 0);
  if (probabilities.some(probability => !Number.isFinite(probability) || probability < 0) ||
      Math.abs(sum - 1) > 1e-8) invalidProbabilities++;
  let point = seededUnit(`audit:draw:${perspective}:${player.id}:${opponent.id}:${pitch}:${battingApproach}:${bowlingApproach}:${field}:${index}`);
  let outcome = probabilities.length - 1;
  for (let choice = 0; choice < probabilities.length; choice++) {
    point -= probabilities[choice];
    if (point <= 0) { outcome = choice; break; }
  }
  const expectedRuns = probabilities.reduce((value, probability, choice) =>
    value + probability * runsByOutcome[choice], 0);
  const keys = [
    `${perspective}:all`,
    `${perspective}:role:${player.role}`,
    `${perspective}:pitch:${pitch}`,
    `${perspective}:batting:${battingApproach}`,
    `${perspective}:bowling:${bowlingApproach}`,
    `${perspective}:field:${field}`,
    `${perspective}:phase:${over < 6 ? "Powerplay" : over < 16 ? "Middle" : "Death"}`,
    `${perspective}:afterWicket:${index % 15 < 3 ? "yes" : "no"}`,
    `${perspective}:player:${player.id}`,
    `${perspective}:rolePitch:${player.role}:${pitch}`,
    `${perspective}:tactics:${pitch}:${battingApproach}:${bowlingApproach}:${field}`,
  ];
  for (const key of keys) {
    const totals = get(key);
    totals.balls++;
    totals.runs += runsByOutcome[outcome];
    totals.wickets += Number(outcome === 6);
    totals.fours += Number(outcome === 4);
    totals.sixes += Number(outcome === 5);
    totals.dots += Number(outcome === 0);
    totals.expectedRuns += expectedRuns;
    totals.expectedWickets += probabilities[6];
    totals.expectedSixes += probabilities[5];
  }
}

async function main() {
  for (const perspective of ["batting", "bowling"] as const) {
    const players = perspective === "batting" ? SHEET_PLAYERS : bowlingPlayers;
    const opponents = perspective === "batting" ? bowlingOpponents : battingOpponents;
    for (const player of players) {
      for (const pitch of pitches) for (const battingApproach of battingApproaches)
        for (const bowlingApproach of bowlingApproaches) for (const field of fields)
          for (let index = 0; index < ballsPerCell; index++)
            sample(player, opponents[index % opponents.length], perspective,
              pitch, battingApproach, bowlingApproach, field, index);
    }
    console.log(`${perspective}: ${players.length} players × 135 cells × ${ballsPerCell} balls`);
  }
  const matchesPerPitch = 100;
  const matchAudit = {} as Record<PitchType, {
    matches: number; innings: number; averageRuns: number; averageWickets: number;
    allOutBeforeTenOvers: number; under100: number; over220: number;
    invalidWicketTotals: number; bowlersOverFourOvers: number; specialistBowlersInTopFour: number;
  }>;
  for (const pitch of pitches) {
    let inningsCount = 0, runs = 0, wickets = 0, earlyAllOut = 0;
    let under100 = 0, over220 = 0, invalidWickets = 0, overBowled = 0, bowlerTopFour = 0;
    for (let index = 0; index < matchesPerPitch; index++) {
      const home = teams[index % teams.length];
      const away = teams[(index + 1 + Math.floor(index / teams.length) % 8) % teams.length];
      const homeSquad = getTeamRoster(home), awaySquad = getTeamRoster(away);
      const result = simulateT20Match({
        code: `AUDIT-${pitch}-${index}`, fixtureId: index + 1,
        home, away, homeSquad, awaySquad, difficulty: "Expert", pitch,
      });
      for (const innings of [result.first, result.second]) {
        inningsCount++;
        runs += innings.runs;
        wickets += innings.wickets;
        under100 += Number(innings.runs < 100);
        over220 += Number(innings.runs > 220);
        invalidWickets += Number(innings.wickets > 10 || innings.wickets < 0);
        const completedOvers = Number(innings.overs.split(".")[0]);
        earlyAllOut += Number(innings.wickets === 10 && completedOvers < 10);
        overBowled += innings.bowling.filter(bowler => bowler.balls > 24).length;
        const roster = innings.team === home ? homeSquad : awaySquad;
        const openingFour = selectLineup(roster, pitch, "Expert").battingOrder.slice(0, 4);
        bowlerTopFour += Number(openingFour.some(id => {
          const role = roster.find(player => player.id === id)?.role;
          return role === "PACE" || role === "SPIN";
        }));
      }
    }
    matchAudit[pitch] = {
      matches: matchesPerPitch, innings: inningsCount,
      averageRuns: round(runs / inningsCount), averageWickets: round(wickets / inningsCount),
      allOutBeforeTenOvers: earlyAllOut, under100, over220,
      invalidWicketTotals: invalidWickets, bowlersOverFourOvers: overBowled,
      specialistBowlersInTopFour: bowlerTopFour,
    };
  }

  const summary = Object.fromEntries([...groups].map(([key, totals]) => [key, rate(totals)]));
  const report = {
    method: "Independent synthetic deliveries and full matches; these test consistency, not historical accuracy",
    sourceModel: {
      trainMatches: model.trainMatches, trainDeliveries: model.trainDeliveries,
      holdoutMatches: model.holdoutMatches, holdoutDeliveries: model.holdoutDeliveries,
      holdoutLogLoss: model.modelLogLoss, phaseBaselineLogLoss: model.phaseBaselineLogLoss,
    },
    coverage: {
      players: SHEET_PLAYERS.length,
      bowlingPlayers: bowlingPlayers.length,
      pitches, battingApproaches, bowlingApproaches, fields,
      ballsPerPlayerPerCell: ballsPerCell,
      cellsPerPlayer: pitches.length * battingApproaches.length * bowlingApproaches.length * fields.length,
      matchesPerPitch,
      invalidProbabilities,
    },
    opponents: {
      bowlers: bowlingOpponents.map(player => ({ id: player.id, name: player.name, role: player.role, rating: player.bowling })),
      batters: battingOpponents.map(player => ({ id: player.id, name: player.name, role: player.role, rating: player.batting })),
    },
    summary,
    matchAudit,
    playerNames: Object.fromEntries(SHEET_PLAYERS.map(player => [player.id, player.name])),
  };
  const output = join(process.cwd(), "reports", "match-simulation-audit.json");
  await mkdir(join(process.cwd(), "reports"), { recursive: true });
  await writeFile(output, JSON.stringify(report, null, 2) + "\n");
  console.log(`Report written: ${output}`);
  console.log(JSON.stringify({ coverage: report.coverage,
    batting: summary["batting:all"], bowling: summary["bowling:all"], matchAudit }, null, 2));
  const failures = Object.values(matchAudit).reduce((count, pitch) =>
    count + pitch.invalidWicketTotals + pitch.bowlersOverFourOvers + pitch.specialistBowlersInTopFour, invalidProbabilities);
  if (failures) throw new Error(`${failures} simulation invariants failed; see ${output}`);
}

void main().catch(error => { console.error(error); process.exitCode = 1; });
