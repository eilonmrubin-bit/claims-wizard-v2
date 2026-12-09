/**
 * Keyboard shortcuts as a table: action | keys (key caps). One source for Settings and the guide.
 * Keys are matched on the physical key in the code, so they work with a Hebrew keyboard layout too.
 */
import { Fragment } from 'react';

import { SHORTCUT_GROUPS } from './shortcuts';
import type { Combo, ShortcutGroup } from './shortcuts';

function Keys({ combos }: { combos: Combo[] }) {
  return (
    <span className="sc-keys">
      {combos.map((combo, i) => (
        <span key={i} className="sc-alt">
          {i > 0 && <span className="sc-or">או</span>}
          <span className="sc-combo" dir="ltr">
            {combo.map((k, j) => (
              <Fragment key={j}>
                {j > 0 && <span className="sc-plus">+</span>}
                <kbd className="sc-key">{k}</kbd>
              </Fragment>
            ))}
          </span>
        </span>
      ))}
    </span>
  );
}

export default function ShortcutTable({ groups = SHORTCUT_GROUPS }: { groups?: ShortcutGroup[] }) {
  return (
    <div className="sc-groups">
      {groups.map((g) => (
        <table key={g.key} className="sc-table">
          <caption>{g.title}</caption>
          <tbody>
            {g.items.map((s) => (
              <tr key={s.action}>
                <th scope="row">{s.action}</th>
                <td><Keys combos={s.combos} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      ))}
    </div>
  );
}
