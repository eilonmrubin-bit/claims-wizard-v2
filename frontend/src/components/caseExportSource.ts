/**
 * Results of a saved case for the export buttons in the saved-cases list.
 *
 * The saved results are used when they are current (same program version, same input).
 * Otherwise the case is recalculated here, exactly as opening it would (the file is not changed).
 */
import { message } from 'antd';
import { buildCalculateRequest } from '../app/calcRequest';
import { normalizeInput } from '../app/helpers';
import type { SSOTInput } from '../types';

export interface CaseExportSource {
  ssot: { input?: object } & object;
  input: SSOTInput;
}

const FAIL = 'לא ניתן היה להכין את הקובץ. יש לפתוח את הלקוח ולחשב אותו מחדש.';

export async function loadCaseForExport(caseId: string): Promise<CaseExportSource | null> {
  try {
    const res = await fetch('/cases/load', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case_id: caseId }),
    }).then(r => r.json());
    if (!res?.success || !res.input) {
      message.error(res?.error || FAIL);
      return null;
    }
    const input = normalizeInput(res.input);
    if (res.cache?.ssot) return { ssot: res.cache.ssot, input };

    const r = await fetch('/calculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(buildCalculateRequest(input)),
    });
    const data = await r.json().catch(() => null);
    if (!r.ok || !data?.ssot) {
      message.error(FAIL);
      return null;
    }
    return { ssot: data.ssot, input };
  } catch {
    message.error(FAIL);
    return null;
  }
}
