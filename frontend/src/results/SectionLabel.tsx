import { useEffect, useState } from 'react';

/** Toolbar height plus a margin: a section counts as "current" once its top passes this line */
const READ_LINE = 200;
const BANNER_HEIGHT = 48;

/**
 * Floating label at the side of the results page: the name of the section being read.
 * Sections mark themselves with data-nav-label; the last one whose top passed the
 * read line is the current one (the first one before any has). None at the top of the page.
 */
export const SectionLabel: React.FC = () => {
  const [label, setLabel] = useState('');

  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      const sections = document.querySelectorAll<HTMLElement>('.results-view [data-nav-label]');
      let current = sections[0]?.dataset.navLabel ?? '';
      for (const el of sections) {
        if (el.getBoundingClientRect().top <= READ_LINE) current = el.dataset.navLabel ?? current;
        else break;
      }
      // At the top of the page the first section's own title is in view, and the update banner is
      // where the label floats
      setLabel(window.scrollY < BANNER_HEIGHT ? '' : current);
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    // Sections appear after results load or a recalculation: follow DOM changes too
    const root = document.querySelector('.results-view');
    const observer = root ? new MutationObserver(schedule) : null;
    observer?.observe(root as Node, { childList: true, subtree: true });
    return () => {
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      observer?.disconnect();
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  if (!label) return null;
  return (
    <div className="results-section-label" aria-live="polite">
      {label}
    </div>
  );
};
