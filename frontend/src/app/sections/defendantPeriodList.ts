import type { DefendantPeriod } from '../../types';

/** Positions after removing defendant `gone` (0 = the first defendant): later ones move up. */
export function withoutDefendant(periods: DefendantPeriod[], gone: number): DefendantPeriod[] {
  return periods.map((p) => ({
    ...p,
    defendants: p.defendants.filter((d) => d !== gone).map((d) => (d > gone ? d - 1 : d)),
  }));
}
