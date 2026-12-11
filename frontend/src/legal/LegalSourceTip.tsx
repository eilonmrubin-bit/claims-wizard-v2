import { useContext } from 'react';
import { HelpTip } from '../components/Help';
import { LegalIndustryContext, legalSourceHelp } from './legalHelp';
import type { LegalTopicId } from './sources';

/** "?" next to a results section's title: the legal source of every rule the section applies. */
export function LegalSourceTip({ topic }: { topic: LegalTopicId }) {
  const help = legalSourceHelp(topic, useContext(LegalIndustryContext));
  return help ? <HelpTip help={help} wide /> : null;
}
