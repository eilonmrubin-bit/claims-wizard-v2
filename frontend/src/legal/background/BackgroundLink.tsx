import { BankOutlined } from '@ant-design/icons';
import { openGuide } from '../../guide/navigation';
import type { LegalTopicId } from '../sources';
import { backgroundAnchor } from './topics';

/**
 * A visible link to a topic's normative background (user, 15.12.2026: direct access from the
 * form and the results). Opens the guide at the topic; "חזרה" returns to this spot.
 */
export function BackgroundLink({ topic, label = 'מקור נורמטיבי' }: { topic: LegalTopicId; label?: string }) {
  return (
    <button
      type="button"
      className="bg-link"
      onClick={(e) => openGuide({ target: backgroundAnchor(topic), returnTo: e.currentTarget })}
    >
      <BankOutlined /><span>{label}</span>
    </button>
  );
}
