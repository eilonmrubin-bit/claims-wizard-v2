/** The bars above the screens: a new version, and the half-yearly legal review when it is due. */
import LegalReviewBanner from './LegalReviewBanner';
import UpdateBanner from './UpdateBanner';

export default function TopBanners() {
  return (
    <>
      <UpdateBanner />
      <LegalReviewBanner />
    </>
  );
}
