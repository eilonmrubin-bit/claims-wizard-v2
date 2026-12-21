import type { ReactNode } from 'react';

/** Index groups of the guide, in display order. */
export const GUIDE_GROUPS = ['תחילת עבודה', 'מילוי הטופס', 'תוצאות ומסמכים', 'התוכנה', 'מקור נורמטיבי', 'מונחים ונתוני יסוד'] as const;
export type GuideGroup = (typeof GUIDE_GROUPS)[number];

export interface GuideChapter {
  /** Stable id: the chapter's anchor is guideAnchor(id). */
  id: string;
  title: string;
  group: GuideGroup;
  /** A heading inside the group's index (the normative background library's sections). */
  section?: string;
  /** Marked in the index: the topic has a case-law summary (normative background). */
  caseLaw?: boolean;
  body: ReactNode;
}
