import { Collapse, Space } from 'antd';
import { CalculatorOutlined } from '@ant-design/icons';
import type { PeriodMonthRecord } from './types';
import { salaryCalcSteps } from './salaryCalc';
import { usePresentation } from './presentationContext';

/** "איך חושב השכר": a closed drawer under a salary row (user, 10.12.2026). */

/** The steps as a numbered list (also the salary table's expanded row). */
export const SalaryCalcList: React.FC<{ record: PeriodMonthRecord }> = ({ record }) => {
  // the record's figures from SSOT layer 8 (presentation.facts.salary_records)
  const facts = usePresentation().facts?.salary_records?.find((f) =>
    f.effective_period_id === record.effective_period_id && f.month[0] === record.month[0] && f.month[1] === record.month[1]);
  return (
    <ol style={{ margin: 0, paddingInlineStart: 20, lineHeight: 1.9 }}>
      {salaryCalcSteps(record, facts).map((s) => <li key={s}>{s}</li>)}
    </ol>
  );
};

export const SalaryCalcSteps: React.FC<{ record: PeriodMonthRecord }> = ({ record }) => (
  <Collapse
    size="small"
    style={{ marginTop: 12 }}
    items={[{
      key: 'calc',
      label: (
        <Space>
          <CalculatorOutlined />
          <span>איך חושב השכר</span>
        </Space>
      ),
      children: <SalaryCalcList record={record} />,
    }]}
  />
);
