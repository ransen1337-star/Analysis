export type Preferences = {
  motion: boolean;
  editor_snap: boolean;
  editor_bounds: boolean;
  editor_snap_threshold: number;
};
export const preferenceDefaults: Preferences = {
  motion: true,
  editor_snap: true,
  editor_bounds: true,
  editor_snap_threshold: 6,
};
export function stored<T>(key: string, fallback: T): T {
  try {
    const value = localStorage.getItem(key);
    return value === null ? fallback : JSON.parse(value);
  } catch {
    return fallback;
  }
}
export function persist(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* Storage may be unavailable. */
  }
}
