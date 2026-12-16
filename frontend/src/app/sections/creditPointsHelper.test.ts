import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { STATUS_POINTS } from './creditPoints';

// The helper table shows the same points the backend uses (credit_points_by_status.csv)
describe('credit points helper table', () => {
  it('matches backend/data/credit_points_by_status.csv', () => {
    const csv = readFileSync(resolve(__dirname, '../../../../backend/data/credit_points_by_status.csv'), 'utf-8');
    const rows = csv.trim().split(/\r?\n/).slice(1).map((l) => l.split(','));
    expect(rows.length).toBe(STATUS_POINTS.length);
    rows.forEach(([status, , , male, female], i) => {
      expect(STATUS_POINTS[i].status).toBe(status);
      expect(STATUS_POINTS[i].male).toBe(Number(male));
      expect(STATUS_POINTS[i].female).toBe(Number(female));
    });
  });
});
