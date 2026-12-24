import { describe, expect, it } from 'vitest';
import { hasQuestionnaire, openRedFlags, openYellowFlags, readIntake, redFlagCount, topicLabel, withFlagHandled } from './intake';
import { openFlagsText, openQuestionnaireFlags } from '../../results/openQuestionnaire';
import type { SSOTInput, WorkPattern } from '../../types';

// The example from the intake bot's request
const SAMPLE = {
  source: 'whatsapp_bot',
  collected_at: '2026-12-11T13:00:00',
  evidence: [
    { topic: 'salary', description: 'תלוש שכר מרץ 2022', file_name: 'payslip_2022_03.pdf', covers_from: '2022-03-01', covers_to: '2022-03-31' },
  ],
  unproven_claims: [{ topic: 'work_hours', claim: 'עבד 06:00-17:00 בשנת 2023', reason: 'אין דוח נוכחות' }],
  flags: [
    { severity: 'yellow', type: 'salary_change_no_date', text: 'שינוי שכר ללא תאריך מדויק' },
    { severity: 'red', type: 'employer_unidentified', text: 'אין ח.פ./ת"ז למעסיק' },
  ],
  transcript_he_url: null,
};

describe('readIntake', () => {
  it('reads the bot example, red flags first', () => {
    const r = readIntake(SAMPLE)!;
    expect(r.evidence).toHaveLength(1);
    expect(r.unproven_claims[0].reason).toBe('אין דוח נוכחות');
    expect(r.flags.map((f) => f.severity)).toEqual(['red', 'yellow']);
    expect(redFlagCount(SAMPLE)).toBe(1);
  });

  it('no intake, or an empty one, shows nothing', () => {
    expect(readIntake(undefined)).toBeNull();
    expect(readIntake(null)).toBeNull();
    expect(readIntake('x')).toBeNull();
    expect(readIntake({ evidence: [], flags: [] })).toBeNull();
    expect(redFlagCount(undefined)).toBe(0);
  });

  it('ignores malformed entries instead of failing', () => {
    const r = readIntake({ evidence: 'bad', flags: [null, 5, { severity: 'red', text: 7 }] })!;
    expect(r.evidence).toEqual([]);
    expect(r.flags).toEqual([{ severity: 'red', type: undefined, text: undefined }]);
  });

  it('topic labels are Hebrew; unknown topics stay as they are', () => {
    expect(topicLabel('work_hours')).toBe('שעות עבודה');
    expect(topicLabel('other')).toBe('other');
    expect(topicLabel(undefined)).toBe('');
  });
});

describe('questionnaire client', () => {
  const intake = { questionnaire: { data: {} }, flags: [{ severity: 'red', type: 'employer_id', text: 'x' }, { severity: 'yellow', text: 'y' }] };
  it('is told apart from other intake tools', () => {
    expect(hasQuestionnaire(intake)).toBe(true);
    expect(hasQuestionnaire({ source: 'whatsapp_bot' })).toBe(false);
  });
  it('a blocking flag stops counting once the form has the detail', () => {
    expect(openRedFlags({ intake })).toBe(1);
    expect(openRedFlags({ intake, defendant_details: { id_number: '510000000' } })).toBe(0);
  });
});

describe('flags of the questionnaire (user, 24.12.2026)', () => {
  const intake = {
    questionnaire: { data: {} },
    flags: [{ severity: 'red', type: 'hours_periods', text: 'h' }, { severity: 'yellow', type: 'q', text: 'a' }, { severity: 'yellow', type: 'q', text: 'b' }],
  };
  it('a yellow flag is open until it is marked as handled, and can be opened again', () => {
    expect(openYellowFlags(intake)).toBe(2);
    const done = withFlagHandled(intake, { type: 'q', text: 'a' }, true);
    expect(openYellowFlags(done)).toBe(1);
    expect(withFlagHandled(done, { type: 'q', text: 'a' }, false)).toEqual(intake);
    expect(openYellowFlags({ ...intake, questionnaire: undefined })).toBe(0);
  });
  it('the blocked hours are settled once every pattern has work days', () => {
    const wp = (work_days: number[]) => [{ id: 'wp1', start: '', end: '', pattern_type: 'weekly_simple', work_days }] as unknown as WorkPattern[];
    expect(openRedFlags({ intake, work_patterns: wp([]) })).toBe(1);
    expect(openRedFlags({ intake, work_patterns: wp([0, 1]) })).toBe(0);
  });
  it('the warning before a document counts what is open', () => {
    expect(openQuestionnaireFlags({ intake } as unknown as SSOTInput)).toBe(3);
    expect(openQuestionnaireFlags(undefined)).toBe(0);
    expect(openFlagsText(1)).toContain('אזהרה אחת');
  });
});
