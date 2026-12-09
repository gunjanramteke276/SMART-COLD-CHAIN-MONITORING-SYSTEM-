export function roleLabel(role: "MEDICAL_OFFICER" | "NURSE"): string {
  return role === "MEDICAL_OFFICER" ? "Medical Officer" : "Nurse";
}
