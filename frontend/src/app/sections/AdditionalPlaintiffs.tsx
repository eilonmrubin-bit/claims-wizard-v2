import { Button, Col, Form, Input, Radio, Row, Tooltip } from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import type { AdditionalPlaintiff } from '../../types';
import type { EditorSectionProps } from '../types';
import { israeliIdWarning } from '../formValidation';

type Props = Pick<EditorSectionProps, 'formData' | 'updateNestedField'>;

/** More plaintiffs in the claim document only (not in the calculation). */
export default function AdditionalPlaintiffs({ formData, updateNestedField }: Props) {
  const list: AdditionalPlaintiff[] = formData.claim_document?.additional_plaintiffs ?? [];
  const set = (next: AdditionalPlaintiff[]) => updateNestedField('claim_document', 'additional_plaintiffs', next);
  const update = (i: number, patch: Partial<AdditionalPlaintiff>) =>
    set(list.map((p, k) => (k === i ? { ...p, ...patch } : p)));

  return (
    <div>
      {list.map((p, i) => {
        const idWarning = israeliIdWarning(p.id_number);
        return (
          <Row gutter={16} key={i} className="wrap-row" align="top">
            <Col span={5}>
              <Form.Item label={`תובע ${i + 2} – שם פרטי`}>
                <Input value={p.first_name || ''} onChange={(e) => update(i, { first_name: e.target.value })}
                  placeholder="שם פרטי" className="bidi-auto" />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label="שם משפחה">
                <Input value={p.last_name || ''} onChange={(e) => update(i, { last_name: e.target.value })}
                  placeholder="שם משפחה" className="bidi-auto" />
              </Form.Item>
            </Col>
            <Col span={6}>
              <Form.Item label="תעודת זהות" validateStatus={idWarning ? 'warning' : undefined} help={idWarning}>
                <Input value={p.id_number || ''} onChange={(e) => update(i, { id_number: e.target.value })}
                  placeholder="מספר ת״ז" />
              </Form.Item>
            </Col>
            <Col span={6}>
              <Form.Item label="בכתב התביעה">
                <Radio.Group
                  value={p.gender === 'female' ? 'female' : 'male'}
                  onChange={(e) => update(i, { gender: e.target.value })}
                  optionType="button"
                  options={[{ value: 'male', label: 'תובע' }, { value: 'female', label: 'תובעת' }]}
                />
              </Form.Item>
            </Col>
            <Col span={2} style={{ paddingTop: 30 }}>
              <Tooltip title="מחיקת התובע">
                <Button danger type="text" icon={<DeleteOutlined />} aria-label="מחיקת התובע"
                  onClick={() => set(list.filter((_, k) => k !== i))} />
              </Tooltip>
            </Col>
          </Row>
        );
      })}
      <Button type="dashed" icon={<PlusOutlined />} onClick={() => set([...list, { gender: 'male' }])}>
        הוסף תובע
      </Button>
    </div>
  );
}
