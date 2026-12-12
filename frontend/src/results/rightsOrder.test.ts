import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { RIGHTS_ORDER, sortByRightsOrder } from './rightsOrder';

describe('rights order', () => {
  it('matches the backend (claim order)', () => {
    const py = readFileSync(resolve(__dirname, '../../../backend/app/rights_order.py'), 'utf8');
    const list = py.slice(py.indexOf('RIGHTS_ORDER'));
    const ids = [...list.slice(0, list.indexOf(']')).matchAll(/"([a-z_0-9]+)"/g)].map(m => m[1]);
    expect(ids).toEqual([...RIGHTS_ORDER]);
  });

  it('sorts by the claim order, unknown last', () => {
    const rows = ['holidays', 'x', 'vacation', 'overtime', 'severance'].map(right_id => ({ right_id }));
    expect(sortByRightsOrder(rows, r => r.right_id).map(r => r.right_id))
      .toEqual(['overtime', 'severance', 'vacation', 'holidays', 'x']);
  });
});
