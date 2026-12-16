import { Button, Table, Typography } from 'antd';
import type { WorkerStatus } from '../../types';
import { STATUS_POINTS, WORKER_STATUS_LABELS } from './creditPoints';

const { Paragraph } = Typography;

interface Props {
  female: boolean;
  status: WorkerStatus | null | undefined;
  onStatus: (s: WorkerStatus) => void;
  onPoints: (p: number) => void;
}

export default function CreditPointsHelper({ female, status, onStatus, onPoints }: Props) {
  // A type spans several rows (foreign_other): its name is shown once, on its first row
  const rows = STATUS_POINTS.map((r, i) => ({
    ...r,
    key: i,
    span: i > 0 && STATUS_POINTS[i - 1].status === r.status ? 0 : STATUS_POINTS.filter((x) => x.status === r.status).length,
  }));
  const value = (p: number, own: boolean) => (
    <Button type="link" size="small" onClick={() => onPoints(p)} style={{ fontWeight: own ? 700 : 400 }}>
      {p === 0 ? '0' : p}
    </Button>
  );
  return (
    <div className="credit-points-helper">
      <Paragraph type="secondary" style={{ marginBottom: 6 }}>
        לחיצה על סוג העובד ממלאת את נקודות הזיכוי לכל שנת מס לפי הטבלה. לחיצה על מספר ממלאת אותו לכל התקופה.
      </Paragraph>
      <Table
        dataSource={rows}
        pagination={false}
        size="small"
        bordered
        columns={[
          {
            title: 'סוג העובד',
            dataIndex: 'status',
            onCell: (r) => ({ rowSpan: r.span }),
            render: (s: WorkerStatus) => (
              <Button type="link" size="small" onClick={() => onStatus(s)} style={{ fontWeight: status === s ? 700 : 400, whiteSpace: 'normal', textAlign: 'start', height: 'auto' }}>
                {WORKER_STATUS_LABELS[s]}
              </Button>
            ),
          },
          { title: 'שנות מס', dataIndex: 'years' },
          { title: 'גבר', dataIndex: 'male', render: (p: number) => value(p, !female) },
          { title: 'אישה', dataIndex: 'female', render: (p: number) => value(p, female) },
        ]}
      />
      <Paragraph type="secondary" style={{ marginTop: 6, marginBottom: 0 }}>
        מקורות: תקנות מס הכנסה (זיכויים לעובד זר), התשע"ה-2014; צו מס הכנסה (זיכויים לתושבי האזור), התשנ"ה-1995;
        סעיפים 34, 36 ו-36א לפקודת מס הכנסה. עובד ללא היתר: אין הוראה המקנה לו נקודות זיכוי.
      </Paragraph>
    </div>
  );
}
