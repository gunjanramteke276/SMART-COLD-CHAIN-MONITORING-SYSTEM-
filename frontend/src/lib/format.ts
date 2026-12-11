export function roleLabel(role: "MEDICAL_OFFICER" | "NURSE"): string {
  return role === "MEDICAL_OFFICER" ? "Medical Officer" : "Nurse";
}

export function containerTypeLabel(type: string): string {
  switch (type) {
    case "ILR":
      return "Ice-Lined Refrigerator";
    case "DEEP_FREEZER":
      return "Deep Freezer";
    case "COLD_BOX":
      return "Cold Box";
    case "VACCINE_CARRIER":
      return "Vaccine Carrier";
    default:
      return type;
  }
}

// The API sends UTC timestamps without a zone marker. Add "Z" so the browser
// shows the time of the user's own clock, not UTC.
export function parseServerTime(value?: string | null): Date | null {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatServerTime(value?: string | null): string {
  const date = parseServerTime(value);
  return date ? date.toLocaleString() : "—";
}

export function formatServerClock(value?: string | null): string {
  const date = parseServerTime(value);
  return date
    ? date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : "—";
}

export function formatTempRange(min?: number | null, max?: number | null): string {
  if (min == null || max == null) return "—";
  const fmt = (n: number) => (n > 0 ? `+${n}°C` : `${n}°C`);
  return `${fmt(min)} to ${fmt(max)}`;
}
