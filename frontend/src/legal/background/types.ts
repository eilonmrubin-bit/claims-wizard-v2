import type { ReactNode } from 'react';

/** One part of a topic's normative background: a heading and its text (a <Topic> in the guide). */
export interface BackgroundSection {
  /** Stable id inside the topic: the anchor is guideAnchor(`bg-<topic>-<id>`) */
  id: string;
  title: string;
  /** The holding in one sentence, shown bold before the details (user, 21.12.2026) */
  gist?: string;
  body: ReactNode;
}
