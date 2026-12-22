import { describe, expect, it } from 'vitest';
import format from '../../../../backend/data/questionnaire_format.json';
import { FORM_SECTIONS } from '../constants';
import { questionSection } from './questionSection';

describe('question → form section', () => {
  it('every question of the format has an existing section', () => {
    const keys = new Set(FORM_SECTIONS.map((s) => s.key));
    const ids = format.sections.flatMap((s) => s.questions.map((q) => q.id));
    expect(ids.filter((id) => !keys.has(questionSection(id) ?? ''))).toEqual([]);
  });
  it('a question the wizard does not know has no link', () => {
    expect(questionSection('no_such_question')).toBeNull();
    expect(questionSection(null)).toBeNull();
  });
});
