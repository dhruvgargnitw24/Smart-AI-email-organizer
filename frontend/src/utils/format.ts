export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Not specified";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Invalid date";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function toDatetimeLocalValue(isoString: string | null | undefined): string {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

export function fromDatetimeLocalValue(localValue: string): string | null {
  if (!localValue.trim()) return null;
  const date = new Date(localValue);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

export function formatConfidence(conf: number | null | undefined): string {
  if (conf === null || conf === undefined) return "";
  return `${Math.round(conf * 100)}%`;
}

export function urgencyBadgeClass(urgency: string | null | undefined): string {
  switch ((urgency ?? "").toLowerCase()) {
    case "high":
      return "bg-rose-100 text-rose-800 border-rose-200";
    case "medium":
      return "bg-amber-100 text-amber-800 border-amber-200";
    case "low":
      return "bg-emerald-100 text-emerald-800 border-emerald-200";
    default:
      return "bg-slate-100 text-slate-600 border-slate-200";
  }
}

export function statusBadgeClass(status: string): string {
  switch (status.toLowerCase()) {
    case "completed":
    case "confirmed":
      return "bg-emerald-100 text-emerald-800";
    case "in_progress":
    case "rescheduled":
      return "bg-blue-100 text-blue-800";
    case "postponed":
    case "tentative":
      return "bg-amber-100 text-amber-800";
    case "cancelled":
      return "bg-slate-200 text-slate-600 line-through";
    default:
      return "bg-indigo-50 text-indigo-700";
  }
}
