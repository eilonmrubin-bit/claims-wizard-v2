import type { ReactNode } from 'react';

/** One card on the home screen's tool shelf: icon, title, its buttons (no description lines, user 16.12.2026). */
export default function ShelfTool({ icon, title, children, wide }: { icon: ReactNode; title: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className={`shelf-tool${wide ? ' shelf-tool-wide' : ''}`} aria-label={title}>
      <header className="shelf-tool-head">
        <span className="shelf-tool-icon" aria-hidden>{icon}</span>
        <h2 className="shelf-tool-title">{title}</h2>
      </header>
      <div className="shelf-tool-body">{children}</div>
    </section>
  );
}
