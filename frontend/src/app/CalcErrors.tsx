/**
 * Calculation errors: the full list, most critical first and marked, each with a jump to the
 * form section where it is fixed. Shown in a dialog (from the error toast) and under the form.
 */
import { useEffect, useState } from 'react';
import { Modal } from 'antd';
import { ExclamationGlyph } from '../components/StatusGlyph';
import { FORM_SECTIONS } from './constants';
import { onCalcErrors, rankErrors, sectionOf } from './calcErrors';
import type { CalcError } from './calcErrors';

const sectionTitle = (key: string) => FORM_SECTIONS.find((s) => s.key === key)?.title ?? '';

export function CalcErrorList({ errors, onGo }: { errors: CalcError[]; onGo: (section: string) => void }) {
  const ranked = rankErrors(errors);
  return (
    <ol className="calc-errors">
      {ranked.map((e, i) => {
        const section = sectionOf(e);
        return (
          <li key={i} className={i === 0 ? 'calc-error is-first' : 'calc-error'}>
            <span className="calc-error-mark"><ExclamationGlyph /></span>
            <span className="calc-error-text">
              {i === 0 && ranked.length > 1 && <span className="calc-error-badge">לתיקון ראשון</span>}
              <span>{e.message}</span>
            </span>
            {section && (
              <button type="button" className="calc-error-go" onClick={() => onGo(section)}>
                {sectionTitle(section)}
              </button>
            )}
          </li>
        );
      })}
    </ol>
  );
}

export default function CalcErrorsDialog({ onGo }: { onGo: (section: string) => void }) {
  const [errors, setErrors] = useState<CalcError[] | null>(null);
  useEffect(() => onCalcErrors(setErrors), []);
  return (
    <Modal
      open={!!errors?.length}
      onCancel={() => setErrors(null)}
      footer={null}
      width={640}
      title={errors && errors.length > 1 ? `החישוב לא בוצע: ${errors.length} בעיות` : 'החישוב לא בוצע'}
      className="calc-errors-dialog"
    >
      {errors && (
        <CalcErrorList
          errors={errors}
          onGo={(s) => { setErrors(null); onGo(s); }}
        />
      )}
    </Modal>
  );
}
