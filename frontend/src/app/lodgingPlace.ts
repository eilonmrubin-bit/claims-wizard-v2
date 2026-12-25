import type { SSOTInput, WorkSite } from '../types';

export type LodgingPlace = 'home' | 'sites' | 'employer_apartment' | 'own_apartment';

/** "היכן לן העובד": the same choice on the lodging section and in the claim step. */
export const LODGING_PLACE_OPTIONS: { value: LodgingPlace; label: string }[] = [
  { value: 'home', label: 'בביתו' },
  { value: 'sites', label: 'באתרי הנתבעת' },
  { value: 'employer_apartment', label: 'בדירה שסיפקה הנתבעת' },
  { value: 'own_apartment', label: 'בדירה ששכר' },
];

/**
 * The place shown on the form. "בביתו" is the default for a client with no lodging periods;
 * a saved client that has lodging periods and no answer keeps "not stated" (user, 12.12.2026).
 */
export function effectiveLodgingPlace(formData: SSOTInput): LodgingPlace | undefined {
  const place = formData.claim_document?.lodging_place;
  if (place) return place;
  return (formData.lodging_input?.periods || []).length > 0 ? undefined : 'home';
}

/** No אש"ל: at home (no lodging) or in an apartment the worker rented himself (user, 12.12.2026). */
export const NO_MEAL_ALLOWANCE_PLACES: LodgingPlace[] = ['home', 'own_apartment'];

/** "מאיפה נסע" of a new work site: the apartment he slept in, otherwise his home. */
export const newSiteOrigin = (place: LodgingPlace | undefined): NonNullable<WorkSite['origin']> =>
  place === 'employer_apartment' || place === 'own_apartment' ? place : 'home';
