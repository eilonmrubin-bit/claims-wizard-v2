/** "הוסף הפסקה בתקופת העבודה": the break's dates, and what it changes in the form (app/workBreak.ts). */
import { useState } from 'react';
import { Button, Col, Modal, Row } from 'antd';
import { PauseCircleOutlined } from '@ant-design/icons';
import DateInput from '../../components/DateInput';
import Field from '../../components/Field';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { isIsoDate } from '../formValidation';
import { planWorkBreak } from '../workBreak';
import type { WorkBreakPlan } from '../workBreak';
import type { SSOTInput } from '../../types';

const TITLE = 'הוסף הפסקה בתקופת העבודה';

export function WorkBreakDialog({ formData, onApply, onClose }: {
  formData: SSOTInput;
  onApply: (plan: WorkBreakPlan) => void;
  onClose: () => void;
}) {
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  // Empty dates are reported only after a click on "הוסף"
  const [tried, setTried] = useState(false);
  const plan = planWorkBreak(formData, from, to);
  const filled = isIsoDate(from) && isIsoDate(to);

  const ok = () => {
    if ('error' in plan) { setTried(true); return; }
    onApply(plan);
    onClose();
  };

  return (
    <Modal
      open
      title={<HelpLabel text={TITLE} help={fieldHelp.workBreak} />}
      okText="הוסף"
      cancelText="ביטול"
      onOk={ok}
      onCancel={onClose}
    >
      <Row gutter={16}>
        <Col span={12}>
          <Field label="היום הראשון של ההפסקה" required>
            <DateInput value={from} onChange={setFrom} style={{ width: '100%' }} />
          </Field>
        </Col>
        <Col span={12}>
          <Field label="היום האחרון של ההפסקה" required>
            <DateInput value={to} onChange={setTo} style={{ width: '100%' }} />
          </Field>
        </Col>
      </Row>
      <div aria-live="polite">
        {'error' in plan
          ? (filled || tried) && <div className="date-input-error" role="alert">{plan.error}</div>
          : <ul className="work-break-lines">{plan.lines.map((line) => <li key={line}>{line}</li>)}</ul>}
      </div>
    </Modal>
  );
}

export function WorkBreakButton({ onClick }: { onClick: () => void }) {
  return (
    <Button type="dashed" onClick={onClick} icon={<PauseCircleOutlined />}>
      {TITLE}
    </Button>
  );
}
