import { Input, Button, Dropdown } from 'antd';
import type { EditorSectionProps } from '../types';

export type JsonTabProps = Pick<
  EditorSectionProps,
  | 'jsonInput'
  | 'setJsonInput'
  | 'jsonError'
  | 'loading'
  | 'handleJsonCalculate'
  | 'loadExample'
  | 'loadJsonToForm'
  | 'saveJsonToFile'
>;

export default function JsonTab({
  jsonInput,
  setJsonInput,
  jsonError,
  loading,
  handleJsonCalculate,
  loadExample,
  loadJsonToForm,
  saveJsonToFile,
}: JsonTabProps) {
  return (
    <div>
      <div style={{ direction: 'ltr', textAlign: 'left' }}>
        <Input.TextArea
          value={jsonInput}
          onChange={(e) => setJsonInput(e.target.value)}
          rows={22}
          style={{ fontFamily: 'monospace', fontSize: 13 }}
          placeholder='הדבק כאן SSOT input בפורמט JSON...'
        />
      </div>
      {jsonError && (
        <div style={{ color: 'var(--c-danger)', marginTop: 8 }}>{jsonError}</div>
      )}
      <div style={{ marginTop: 16, display: 'flex', gap: 12, justifyContent: 'center' }}>
        <Button type="primary" onClick={handleJsonCalculate} loading={loading}>
          חשב מ-JSON
        </Button>
        <Button onClick={loadJsonToForm} disabled={!jsonInput}>
          טען לטופס
        </Button>
        <Dropdown
          menu={{
            items: [
              { key: 'main', label: '8 שנים, דפוס משתנה, התיישנות' },
              { key: 'rest_window', label: 'חלון מנוחה — שישי חוצה שבת' },
              { key: 'cleaning_recreation', label: 'ניקיון — פיצויים + הבראה' },
              { key: 'general_recreation', label: 'כללי — הבראה + התיישנות' },
              { key: 'general_vacation', label: 'כללי — חופשה + התיישנות' },
              { key: 'construction_vacation', label: 'בנייה — חופשה, שבוע מעורב, גיל 55' },
              { key: 'construction_lodging_weekly', label: 'בנייה — לינה שבועית 4 לילות' },
              { key: 'construction_lodging_cyclic', label: 'בנייה — מחזור שבועיים עבודה + שבועיים בית' },
            ],
            onClick: ({ key }) => loadExample(key as 'main' | 'rest_window' | 'cleaning_recreation' | 'general_recreation' | 'general_vacation' | 'construction_vacation' | 'construction_lodging_weekly' | 'construction_lodging_cyclic'),
          }}
        >
          <Button>טען דוגמה ▾</Button>
        </Dropdown>
        <Button onClick={saveJsonToFile} disabled={!jsonInput}>
          שמור input לקובץ
        </Button>
      </div>
    </div>
  );
}
