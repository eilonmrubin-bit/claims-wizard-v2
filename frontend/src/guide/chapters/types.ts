import type { ReactNode } from 'react';

/** Index groups of the guide, in display order. */
export const GUIDE_GROUPS = ['תחילת עבודה', 'מילוי הטופס', 'תוצאות ומסמכים', 'התוכנה', 'רקע נורמטיבי', 'מונחים ונתוני יסוד'] as const;
export type GuideGroup = (typeof GUIDE_GROUPS)[number];

export interface GuideChapter {
  /** Stable id: the chapter's anchor is guideAnchor(id). */
  id: string;
  title: string;
  group: GuideGroup;
  body: ReactNode;
}
