/** The "מסמכים" tab of the editor */
import DocumentsTab from './DocumentsTab';
import type { UpdateFieldProps } from './props';

export function documentsTabItem(props: UpdateFieldProps) {
  return { key: 'documents', label: 'מסמכים', children: <DocumentsTab {...props} /> };
}
