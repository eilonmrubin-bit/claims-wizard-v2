/**
 * Keyboard shortcuts as a table: action | keys (key caps). One source for Settings and the guide.
 * Keys are matched on the physical key in the code, so they work with a Hebrew keyboard layout too.
 */
import { Fragment } from 'react';

import { SHORTCUT_GROUPS } from './shortcuts';
import { HelpTip } from './Help';
import weekHeaderImg from '../assets/help-week-header.png';
import type { Combo, ShortcutGroup } from './shortcuts';

const WEEK_HEADER_HELP = {
  title: 'העתקת שבוע שלם',
  guide: 'copy-paste',
  body: (
    <>
      <img className="help-shot" src={weekHeaderImg} alt="כותרת שבוע מסומנת בלוח של דפוס מחזורי" />
      <p>בדפוס מחזורי, בעמודה הימנית של כל שבוע: לוחצים על השם <b>שבוע 1</b> (המסגרת נצבעת בזהב), ואז Ctrl+C מעתיק את כל השבוע.</p>
      <p>לוחצים על שם שבוע אחר ו-Ctrl+V מדביק אליו. אותו דבר בכפתורים <b>העתק שבוע</b> ו<b>הדבק שבוע</b>.</p>
    </>
  ),
};

/** Key caps for one shortcut (alternatives joined by "או"); also used for inline hints. */
export function Keys({ combos }: { combos: Combo[] }) {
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
          <caption>
            {g.title}
            {g.help && <HelpTip wide help={WEEK_HEADER_HELP} />}
          </caption>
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
