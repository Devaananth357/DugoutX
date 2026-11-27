/** Consecutive legal balls with a defensive field before the next delivery. */
export function defensiveFieldPressure(balls: number) {
  const progress = Math.max(0, Math.min(1, (Math.max(0, balls) - 12) / 12));
  return {
    progress,
    dot: 1 - progress * 0.32,
    single: 1 + progress * 0.28,
    double: 1 + progress * 0.2,
    boundary: 1 + progress * 0.85,
  };
}

export function nextDefensiveFieldBalls(
  balls: number,
  field: "Attacking" | "Balanced" | "Defensive",
) {
  return field === "Defensive" ? Math.max(0, balls) + 1 : 0;
}
