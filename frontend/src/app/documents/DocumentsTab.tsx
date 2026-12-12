/**
 * "מסמכים" tab: data read from documents becomes form input only after the user checks it
 * and presses "החל על הטופס" (docs/skills/document-import/SKILL.md).
 */
import { Card } from 'antd';
import { HelpLabel } from '../../components/Help';
import { sectionHelp } from '../../helpTexts';
import AttendanceImport from './AttendanceImport';
import PayslipsImport from './PayslipsImport';
import type { UpdateFieldProps } from './props';

export default function DocumentsTab(props: UpdateFieldProps) {
  return (
    <div className="documents-tab" style={{ maxWidth: 1000 }}>
      <p>
        <HelpLabel
          text="כאן ממלאים את דפוסי העבודה ואת מדרגות השכר מתוך מסמכים, במקום להקליד אותם. הנתונים נכנסים לטופס רק אחרי בדיקה ולחיצה על החל על הטופס."
          help={sectionHelp.documents}
        />
      </p>
      <Card title={<HelpLabel text="דוח נוכחות" help={sectionHelp.documents_attendance} />} style={{ marginBottom: 16 }}>
        <AttendanceImport {...props} />
      </Card>
      <Card title={<HelpLabel text="תלושי שכר" help={sectionHelp.documents_payslips} />}>
        <PayslipsImport {...props} />
      </Card>
    </div>
  );
}
