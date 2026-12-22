import { TableOutlined } from '@ant-design/icons';
import { InputNumber, Popover, Select, Space, Table, Typography } from 'antd';
import type { WorkerStatus } from '../../types';
import { STATUS_POINTS, WORKER_STATUS_LABELS, WORKER_STATUS_SHORT } from './creditPoints';

const { Paragraph } = Typography;
const MANUAL = 'manual';

/** Small reference table of the basic points by worker type and tax year (user, 16.12.2026: "תנסה להקטין") */
function PointsTable() {
  const rows = STATUS_POINTS.map((r, i) => ({
    ...r,
    key: i,
    span: i > 0 && STATUS_POINTS[i - 1].status === r.status ? 0 : STATUS_POINTS.filter((x) => x.status === r.status).length,
  }));
  return (
    <div style={{ width: 330 }}>
      <Table
        dataSource={rows}
        pagination={false}
        size="small"
        bordered
        className="credit-points-table"
        columns={[
          { title: 'סוג העובד', dataIndex: 'status', onCell: (r) => ({ rowSpan: r.span }), render: (s: WorkerStatus) => WORKER_STATUS_SHORT[s] },
          { title: 'שנים', dataIndex: 'years', render: (y: string) => (/^\d/.test(y) ? <span dir="ltr">{y}</span> : y) },
          { title: 'גבר', dataIndex: 'male', align: 'center' },
          { title: 'אישה', dataIndex: 'female', align: 'center' },
        ]}
      />
      <Paragraph type="secondary" style={{ fontSize: 12, marginTop: 6, marginBottom: 0 }}>
        תקנות מס הכנסה (זיכויים לעובד זר), התשע"ה-2014; צו מס הכנסה (זיכויים לתושבי האזור), התשנ"ה-1995.
        תושב ישראל: ללא נקודות ילדים.
      </Paragraph>
    </div>
  );
}

interface Props {
  status: WorkerStatus | null | undefined;
  points: number | null | undefined;
  onStatus: (s: WorkerStatus | null) => void;
  onPoints: (p: number) => void;
  /** Set by Field: links the label to the choice */
  id?: string;
  'aria-labelledby'?: string;
}

/** Credit points: a worker type (points per tax year from the table) or a number entered by hand */
export default function CreditPointsField({ status, points, onStatus, onPoints, id, 'aria-labelledby': labelledBy }: Props) {
  return (
    <Space.Compact style={{ width: '100%' }}>
        <Select
          id={id}
          aria-labelledby={labelledBy}
          value={status ?? MANUAL}
          onChange={(v) => onStatus(v === MANUAL ? null : (v as WorkerStatus))}
          popupMatchSelectWidth={false}
          style={{ flex: 1, minWidth: 0 }}
          options={[
            { value: MANUAL, label: 'הזנה ידנית' },
            ...(Object.keys(WORKER_STATUS_LABELS) as WorkerStatus[]).map((s) => ({ value: s, label: WORKER_STATUS_LABELS[s] })),
          ]}
        />
        {!status && (
          <InputNumber
            aria-labelledby={labelledBy}
            value={points ?? 0}
            onChange={(v) => onPoints(typeof v === 'number' ? v : 0)}
            min={0}
            max={20}
            step={0.25}
            precision={2}
            style={{ width: 80 }}
          />
        )}
    </Space.Compact>
  );
}

/** Table icon beside the field's "?" (user, 16.12.2026: no links under the input row) */
export function PointsTableButton() {
  return (
    <Popover content={<PointsTable />} title="נקודות זיכוי לפי סוג העובד" trigger="click" placement="bottom">
      <button type="button" className="help-tool" aria-label="טבלת נקודות זיכוי" title="טבלת נקודות זיכוי">
        <TableOutlined />
      </button>
    </Popover>
  );
}
