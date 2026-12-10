/**
 * Opening the guide and moving inside it.
 * - openGuide(): from anywhere (a "?" help tip): App listens and opens the guide page at a topic.
 * - GuideNavContext: links inside the guide (chapter, topic, glossary term, base data) go through it,
 *   because only the chapter in view is shown.
 */
import { createContext, useContext } from 'react';

export interface GuideRequest {
  /** Element id inside the guide to open at (guideAnchor / termAnchor / refAnchor). */
  target?: string;
  /** The "?" that opened the guide: focus and a short highlight go back to it on return. */
  returnTo?: HTMLElement | null;
}

type Listener = (req: GuideRequest) => void;
let listener: Listener | null = null;

/** App registers here once; returns the unsubscribe. */
export function onGuideRequest(l: Listener) {
  listener = l;
  return () => { if (listener === l) listener = null; };
}

/** Open the guide page at a topic. */
export function openGuide(req: GuideRequest) {
  listener?.(req);
}

/** Go to an element id inside the open guide (switches chapter when needed). */
export const GuideNavContext = createContext<(id: string) => void>(() => {});
export const useGuideNav = () => useContext(GuideNavContext);

/** True inside the guide page: help tips there do not link to the guide again. */
export const InGuideContext = createContext(false);
