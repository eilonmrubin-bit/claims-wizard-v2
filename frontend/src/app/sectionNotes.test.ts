import { describe, expect, it } from 'vitest';
import { createEmptyInput, normalizeInput } from './helpers';
import { sectionNote, withSectionNote } from './sectionNotes';

describe('section notes', () => {
  it('keeps each note under its own section and removes an emptied one', () => {
    const notes = withSectionNote(withSectionNote(undefined, 'salary', 'א'), 'patterns', 'ב');
    expect(notes).toEqual({ salary: 'א', patterns: 'ב' });
    expect(withSectionNote(notes, 'salary', '')).toEqual({ patterns: 'ב' });
  });

  it('a client saved before the notes existed opens without them, and saved notes survive opening', () => {
    expect(sectionNote(normalizeInput(createEmptyInput()), 'salary')).toBe('');
    const saved = { case_metadata: { case_name: 'א', notes: '', section_notes: { salary: 'הערה' } } };
    expect(sectionNote(normalizeInput(saved), 'salary')).toBe('הערה');
  });
});
