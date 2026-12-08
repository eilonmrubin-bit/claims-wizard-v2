/** App mark: a folded document page with a balance scale, in graphite and gold tones. */
export default function AppLogo({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M5 2.5h10l4.5 4.5v14.5H5z" fill="#FFFFFF" />
      <path d="M15 2.5V7h4.5" fill="#F1E6C8" />
      <path d="M12.25 9v9M9 18h6.5M8 11h8.5" stroke="#B08D3C" strokeWidth="1.3" strokeLinecap="round" fill="none" />
      <path d="M8 11l-1.6 3.4h3.2zM16.5 11l-1.6 3.4h3.2z" stroke="#B08D3C" strokeWidth="1" strokeLinejoin="round" fill="#F1E6C8" />
    </svg>
  );
}
