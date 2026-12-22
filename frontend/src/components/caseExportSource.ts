/**
 * Results of a saved case for the export buttons in the saved-cases list.
 *
 * The saved results are used when they are current (same program version, same input).
 * Otherwise the case is recalculated here, exactly as opening it would (the file is not changed).
 */
import { Modal } from 'antd';
import { rankErrors, type CalcError } from '../app/calcErrorRank';
import { buildCalculateRequest } from '../app/calcRequest';
import { normalizeInput } from '../app/helpers';
import type { SSOTInput } from '../types';
import { showError } from '../app/notify';

export interface CaseExportSource {
  ssot: { input?: object } & object;
  input: SSOTInput;
}

const FAIL = 'הקובץ לא הוכן. יש לפתוח את הלקוח ולחשב אותו מחדש.';

/** Required data is missing: what to fill in, and a button that opens the client */
function askToComplete(errors: CalcError[], openClient: () => void) {
  Modal.confirm({
    title: 'המסמך לא הופק',
    content: rankErrors(errors).map((e) => e.message).join('\n'),
    className: 'export-missing',
    okText: 'פתיחת הלקוח',
    cancelText: 'ביטול',
    onOk: openClient,
  });
}

export async function loadCaseForExport(caseId: string, openClient: () => void): Promise<CaseExportSource | null> {
  try {
    const res = await fetch('/cases/load', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case_id: caseId }),
    }).then(r => r.json());
    if (!res?.success || !res.input) {
      showError(res?.error || FAIL);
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
    const errors: CalcError[] = data?.detail?.errors ?? [];
    if (errors.some((e) => e.type === 'missing_field')) {
      askToComplete(errors, openClient);
      return null;
    }
    if (!r.ok || !data?.ssot) {
      showError(FAIL);
      return null;
    }
    return { ssot: data.ssot, input };
  } catch {
    showError(FAIL);
    return null;
  }
}
