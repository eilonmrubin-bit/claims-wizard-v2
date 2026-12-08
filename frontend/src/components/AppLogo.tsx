import logoUrl from '../assets/app-logo.png';

/**
 * App mark: pixel-art wizard hat with a quill over a law book (48x48 art, stored at 4x).
 * Large sizes (multiples of 48) render with crisp pixels; small sizes are smoothly reduced.
 */
export default function AppLogo({ size = 20 }: { size?: number }) {
  const crisp = size % 48 === 0;
  return (
    <img
      src={logoUrl}
      width={size}
      height={size}
      alt=""
      aria-hidden="true"
      draggable={false}
      className="app-logo"
      style={{ imageRendering: crisp ? 'pixelated' : 'auto' }}
    />
  );
}
