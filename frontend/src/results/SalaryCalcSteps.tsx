import { Collapse, Space } from 'antd';
import { CalculatorOutlined } from '@ant-design/icons';
import type { PeriodMonthRecord } from './types';
import { salaryCalcSteps } from './salaryCalc';

/** "איך חושב השכר": a closed drawer under a salary row (user, 10.12.2026). */

/** The steps as a numbered list (also the salary table's expanded row). */
export const SalaryCalcList: React.FC<{ record: PeriodMonthRecord }> = ({ record }) => (
  <ol style={{ margin: 0, paddingInlineStart: 20, lineHeight: 1.9 }}>
    {salaryCalcSteps(record).map((s) => <li key={s}>{s}</li>)}
  </ol>
);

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
