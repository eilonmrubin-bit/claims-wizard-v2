/** Reminder bar: the half-yearly review of the legal text against Nevo AI is due (January, July). */
import { useState } from 'react';
import { Button } from 'antd';
import { BankOutlined } from '@ant-design/icons';
import { legalReviewHelp } from '../helpTexts';
import { readSnooze, reviewDue, saveSnooze, snoozeUntil } from '../legal/legalReview';
import { HelpTip } from './Help';

export default function LegalReviewBanner() {
  const [due, setDue] = useState(() => reviewDue(new Date(), readSnooze()));
  if (!due) return null;

  const later = () => {
    saveSnooze(snoozeUntil(new Date()));
    setDue(false);
  };

  return (
    <div className="update-banner" role="status">
      <BankOutlined className="update-banner-icon" />
      <span className="update-banner-text">
        הגיע מועד הבדיקה החצי-שנתית של הטקסט המשפטי מול נבו
        <HelpTip help={legalReviewHelp} />
      </span>
      <Button size="small" onClick={later}>הזכר לי בעוד שבוע</Button>
    </div>
  );
}
