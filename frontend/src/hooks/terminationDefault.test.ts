import { describe, expect, it } from 'vitest';
import { createEmptyInput, normalizeInput } from '../app/helpers';

describe('termination reason', () => {
  it('is filled in advance with "fired", also for a questionnaire without an answer (user, 22.12.2026)', () => {
    expect(createEmptyInput().termination_reason).toBe('fired');
    expect(normalizeInput({ termination_reason: null }).termination_reason).toBe('fired');
    expect(normalizeInput({ termination_reason: 'resigned' }).termination_reason).toBe('resigned');
  });
});
