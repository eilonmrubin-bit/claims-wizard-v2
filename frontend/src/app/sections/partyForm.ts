/** Wording of a party in the claim document: gender × singular/plural. */
export type PartyForm = 'm' | 'f' | 'mp' | 'fp';

export const PARTY_FORMS: Record<PartyForm, { female: boolean; plural: boolean }> = {
  m: { female: false, plural: false },
  f: { female: true, plural: false },
  mp: { female: false, plural: true },
  fp: { female: true, plural: true },
};

export function partyForm(female: boolean, plural: boolean): PartyForm {
  return ((female ? 'f' : 'm') + (plural ? 'p' : '')) as PartyForm;
}
