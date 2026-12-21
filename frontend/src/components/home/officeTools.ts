/**
 * The office's Claude tools (pages and projects in the user's claude.ai account). The backend
 * holds the addresses (app/hub/office_tools.py) and opens them in the default browser.
 */
import { message } from 'antd';

export type OfficeToolId = 'affidavit-editor' | 'pleadings-generator' | 'case-analysis' | 'intake-chat';

export async function openOfficeTool(id: OfficeToolId): Promise<void> {
  try {
    const r = await fetch(`/hub/office-tools/${id}/open`, { method: 'POST' });
    if (!r.ok) throw new Error();
  } catch {
    message.error('לא ניתן היה לפתוח את הכלי.');
  }
}
