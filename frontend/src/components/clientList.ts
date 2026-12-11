/** Types and titles shared by the clients and matters list (CaseList, ClientListItem, MatterCard). */

export interface CaseListItem {
  case_id: string;
  case_name: string;
  worker_name: string | null;
  defendant_name: string | null;
  last_modified: string;
  created_at: string;
  has_results: boolean;
}

export interface Matter {
  id: string;
  name: string;
  client_ids: string[];
  created_at: string;
}

/** Title of a client in the list: its name, or the parties when it has none */
export function caseTitle(item: { case_name?: string | null; worker_name?: string | null; defendant_name?: string | null }): string {
  if (item.case_name) return item.case_name;
  if (item.worker_name) return item.defendant_name ? `${item.worker_name} נ' ${item.defendant_name}` : item.worker_name;
  return 'לקוח ללא שם';
}

export const matterTitle = (m: Matter) => m.name || 'תיק ללא שם';
