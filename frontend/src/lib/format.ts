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

export function formatTempRange(min?: number | null, max?: number | null): string {
  if (min == null || max == null) return "—";
  const fmt = (n: number) => (n > 0 ? `+${n}°C` : `${n}°C`);
  return `${fmt(min)} to ${fmt(max)}`;
}
