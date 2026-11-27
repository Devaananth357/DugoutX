import marketValues from "../../../data/ml/player-market-values.json";
import retentionValues from "../../../data/ml/retention-probabilities.json";
import type { AiPlayer } from "./types";

export type LearnedMarketValue = {
  name: string;
  team: string;
  minValue: number;
  marketValue: number;
  maxValue: number;
  retentionProbability: number;
  labelSource: string;
};

const learnedValues = marketValues as Record<string, LearnedMarketValue>;
const learnedRetentions = retentionValues as Record<string, number>;

export function getLearnedMarketValue(player: AiPlayer) {
  const value = learnedValues[String(player.id)];
  return value?.name === player.name ? value : undefined;
}

export function getLearnedRetentionProbability(player: AiPlayer) {
  return getLearnedMarketValue(player) ? learnedRetentions[String(player.id)] : undefined;
}
