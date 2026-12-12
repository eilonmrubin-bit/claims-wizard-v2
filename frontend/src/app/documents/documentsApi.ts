import type { RestDay } from '../../types';
import type { AttendanceResult, PayslipResult, PayslipRowInput } from './documentTypes';

async function post<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : 'השרת לא ענה. יש לנסות שוב.');
  return data as T;
}

function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] ?? '');
    reader.onerror = () => reject(new Error('לא ניתן לקרוא את הקובץ.'));
    reader.readAsDataURL(file);
  });
}

export async function readAttendance(file: File, restDay: RestDay): Promise<AttendanceResult> {
  const content_base64 = await toBase64(file);
  return post('/documents/attendance', { file_name: file.name, content_base64, rest_day: restDay });
}

export function deriveTiers(rows: PayslipRowInput[]): Promise<PayslipResult> {
  return post('/documents/payslips', {
    months: rows.filter((r) => r.month && r.rate).map(({ month, rate_type, rate, gross_total, source }) => ({
      month, rate_type, rate, gross_total: gross_total || null, source: source ?? '',
    })),
  });
}
