import { describe, expect, it } from 'vitest';
import { hasQuestionnaire, openRedFlags, readIntake, redFlagCount, topicLabel } from './intake';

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
