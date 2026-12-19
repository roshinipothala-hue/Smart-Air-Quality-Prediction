export function aqiColor(aqi: number | null | undefined): string {
  if (aqi == null) return "#64748b";
  if (aqi <= 50) return "#10b981";
  if (aqi <= 100) return "#34d399";
  if (aqi <= 200) return "#fbbf24";
  if (aqi <= 300) return "#fb923c";
  if (aqi <= 400) return "#f87171";
  return "#dc2626";
}

export function aqiBadgeClasses(aqi: number | null | undefined): string {
  if (aqi == null) return "bg-slate-800 text-slate-300 border-slate-700";
  if (aqi <= 50) return "bg-emerald-500/15 text-emerald-300 border-emerald-500/35";
  if (aqi <= 100) return "bg-green-500/15 text-green-300 border-green-500/35";
  if (aqi <= 200) return "bg-amber-500/15 text-amber-300 border-amber-500/35";
  if (aqi <= 300) return "bg-orange-500/15 text-orange-300 border-orange-500/35";
  if (aqi <= 400) return "bg-red-500/15 text-red-300 border-red-500/35";
  return "bg-rose-600/20 text-rose-200 border-rose-500/50";
}

export function pm25Color(val: number | null | undefined): string {
  if (val == null) return "#64748b";
  if (val <= 30) return "#10b981";
  if (val <= 60) return "#84cc16";
  if (val <= 90) return "#fbbf24";
  if (val <= 120) return "#fb923c";
  if (val <= 250) return "#f87171";
  return "#b91c1c";
}

export function inversionBadgeClass(cls: string): string {
  const c = (cls || "").toLowerCase();
  if (c.includes("strong")) return "bg-rose-500/20 text-rose-300 border-rose-500/40";
  if (c.includes("moderate")) return "bg-orange-500/20 text-orange-300 border-orange-500/40";
  if (c.includes("weak")) return "bg-amber-500/20 text-amber-300 border-amber-500/40";
  return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
}

export function formatTimeIST(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }) + " IST";
}

export function formatShortHourIST(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "short",
    hour: "2-digit",
    hour12: false,
  });
}

export function fmtNum(val: number | null | undefined, digits = 1): string {
  if (val == null || Number.isNaN(val)) return "—";
  return val.toFixed(digits);
}
