const dateTime = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const date = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const dayMonth = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const number = new Intl.NumberFormat("en-GB");

export const formatNumber = (value: number) => number.format(value);
export const formatDate = (value: string | null | undefined) => (value ? date.format(new Date(value)) : "–");
export const formatDateTime = (value: string | null | undefined) => (value ? dateTime.format(new Date(value)) : "–");
export const formatDay = (value: string) => dayMonth.format(new Date(`${value}T00:00:00Z`));

/** "3 min", "2 h 5 min", "4 days": how long something took or has been waiting. */
export function formatDuration(from: string, to: string | null | undefined = undefined): string {
  const seconds = Math.max(0, ((to ? new Date(to) : new Date()).getTime() - new Date(from).getTime()) / 1000);
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  return `${Math.round(hours / 24)} days`;
}
