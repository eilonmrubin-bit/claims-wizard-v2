import { describe, expect, it } from 'vitest';
import { proposalFor } from './defendantSuggestions';
import type { DefendantSuggestion } from '../../hub/api';

// Invented details
const found: DefendantSuggestion = {
  name: 'אבני הגליל בע"מ', id_number: '512345678', address: "רח' התעשייה 5, כרמיאל",
  other_names: [], other_addresses: [], count: 2, clients: 1, claims: 1, last_date: '2024-03-01', sources: [],
};

describe('proposalFor', () => {
  it('a partial name gets the full name, id and address', () => {
    expect(proposalFor({ name: 'גליל' }, found)).toEqual({
      name: 'אבני הגליל בע"מ', id_number: '512345678', address: "רח' התעשייה 5, כרמיאל",
    });
  });

  it('never replaces an id or address the user typed', () => {
    expect(proposalFor({ name: 'גליל', id_number: '599999999', address: 'חיפה' }, found)).toEqual({ name: 'אבני הגליל בע"מ' });
  });

  it('nothing to propose when the form already holds the same details', () => {
    expect(proposalFor({ name: 'אבני הגליל בעמ', id_number: '1', address: 'x' }, found)).toEqual({});
    expect(proposalFor({ name: 'גליל' }, undefined)).toEqual({});
  });
});
