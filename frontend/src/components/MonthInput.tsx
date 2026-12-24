/** A month and a year (MM.YYYY), typed or picked, in the look of the date fields. Value: YYYY-MM. */
import { DatePicker } from 'antd';
import dayjs from 'dayjs';

interface MonthInputProps {
  value?: string;
  onChange: (value: string) => void;
  /** Set by Field: links the label to the text box */
  id?: string;
  'aria-labelledby'?: string;
}

export default function MonthInput({ value, onChange, ...link }: MonthInputProps) {
  const month = value ? dayjs(`${value}-01`) : null;
  return (
    <DatePicker
      {...link}
      picker="month"
      value={month?.isValid() ? month : null}
      onChange={(d) => onChange(d ? d.format('YYYY-MM') : '')}
      format={['MM.YYYY', 'M.YYYY', 'MMYYYY', 'MM/YYYY', 'M/YYYY']}
      placeholder="חח.שששש"
      style={{ width: '100%' }}
    />
  );
}
