/** Opening the search from anywhere (the toolbar button); AppSearch registers the listener. */
type Listener = () => void;
let listener: Listener | null = null;

export function onSearchRequest(l: Listener) {
  listener = l;
  return () => { if (listener === l) listener = null; };
}

export function openSearch() {
  listener?.();
}
