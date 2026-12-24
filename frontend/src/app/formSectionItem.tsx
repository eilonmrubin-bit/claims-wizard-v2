import type { ReactNode } from 'react';
import { HelpLabel } from '../components/Help';
import { SectionStatusChip } from '../components/FormNavigator';
import { computeSectionStatus } from '../components/formSections';
import type { ProgressItem } from '../hooks/useFormProgress';
import { sectionHelp } from '../helpTexts';
import type { SSOTInput } from '../types';
import { FORM_SECTIONS } from './constants';
import SectionNote from './SectionNote';
import { sectionNote, withSectionNote } from './sectionNotes';
import type { UpdateNestedField } from './types';

/** One numbered section of the form: title, "?", status and notes in the header, and the section itself */
export function formSectionItem(key: string, children: ReactNode, { items, formData, updateNestedField, count }: {
  items: ProgressItem[];
  formData: SSOTInput;
  updateNestedField: UpdateNestedField;
  /** How many the section lists, shown beside its title */
  count?: number;
}) {
  const title = FORM_SECTIONS.find((s) => s.key === key)?.title ?? '';
  return {
    key,
    className: `form-section form-section-${key}`,
    label: (
      <span className="section-label">
        <HelpLabel text={count === undefined ? title : `${title} (${count})`} help={sectionHelp[key]} />
        <SectionStatusChip status={computeSectionStatus(key, items)} />
      </span>
    ),
    // The first section has the client's own notes field inside it
    extra: key === 'case' ? undefined : (
      <SectionNote
        title={title}
        text={sectionNote(formData, key)}
        onText={(text) => updateNestedField('case_metadata', 'section_notes', withSectionNote(formData.case_metadata.section_notes, key, text))}
      />
    ),
    children,
  };
}
