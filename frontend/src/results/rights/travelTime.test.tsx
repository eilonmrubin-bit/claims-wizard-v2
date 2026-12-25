import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import WorkSitesFields from '../../app/sections/WorkSitesFields';
import { newSiteOrigin } from '../../app/lodgingPlace';
import { createEmptyInput } from '../../app/helpers';
import type { WorkSite } from '../../types';
import type { TravelTimeResult } from '../types';
import { TravelTimeBreakdown } from './TravelTimeBreakdown';

const SITES: WorkSite[] = [
  { id: 'a', place: 'תל אביב', distance_km: 120, travel_minutes: 80, estimated: true },
  { id: 'b', place: 'עפולה' },
];
const result = (over: Partial<TravelTimeResult>): TravelTimeResult =>
  ({ entitled: false, sites: [], monthly_breakdown: [], grand_total: 0, ...over });

describe('travel time of a renovation worker', () => {
  it('says what is missing when no site was typed', () => {
    const html = renderToStaticMarkup(<TravelTimeBreakdown travelTime={result({ not_entitled_reason: 'no_sites' })} sites={[]} />);
    expect(html).toContain('לא הוזנו אתרי עבודה');
  });

  it('warns about an estimate and a site without a distance', () => {
    const travelTime = result({
      entitled: true,
      grand_total: 100,
      sites: [{ minutes_beyond: 46.666, days: 3, status: 'counted' }, { minutes_beyond: null, days: 1, status: 'missing' }],
    });
    const html = renderToStaticMarkup(<TravelTimeBreakdown travelTime={travelTime} sites={SITES} />);
    expect(html).toContain('תל אביב: המרחק וזמן הנסיעה הם אומדן');
    expect(html).toContain('עפולה: חסר מרחק או זמן נסיעה');
    expect(html).toContain('46.67');
  });

  it('offers the apartments as the place he travelled from', () => {
    const html = renderToStaticMarkup(<WorkSitesFields formData={{ ...createEmptyInput(), work_sites: SITES }} updateField={() => {}} />);
    for (const label of ['מביתו', 'מדירה שסיפקה הנתבעת', 'מדירה ששכר', 'ממקום איסוף של הנתבעת']) {
      expect(html.split(`>${label}<`)).toHaveLength(SITES.length + 1);
    }
  });

  it('a new site starts from the place the plaintiff slept in', () => {
    expect(newSiteOrigin('own_apartment')).toBe('own_apartment');
    expect(newSiteOrigin('sites')).toBe('home');
    expect(newSiteOrigin(undefined)).toBe('home');
  });

  it('marks only an estimated site in the form', () => {
    const html = renderToStaticMarkup(<WorkSitesFields formData={{ ...createEmptyInput(), work_sites: SITES }} updateField={() => {}} />);
    expect(html.split('אומדן שעוד לא נבדק')).toHaveLength(2);
  });
});
