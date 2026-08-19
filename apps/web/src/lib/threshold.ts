import type { Threshold, ThresholdBand } from "@/types";

// Cermin dari app/services/threshold.py di backend, dipakai untuk live-preview band
// (Normal/Critical/Super Critical) saat teknisi mengetik nilai (PRD §4.3 & §4.5).
// Keputusan FINAL tetap dievaluasi ulang di server saat submit -- ini hanya UX preview.
export function evaluateNumeric(value: number, thresholds: Threshold[]): ThresholdBand {
  const priority: Record<ThresholdBand, number> = { super_critical: 0, critical: 1, normal: 2 };
  const sorted = [...thresholds].sort((a, b) => priority[a.band] - priority[b.band]);
  for (const t of sorted) {
    if (t.operator === "between" && t.min_value != null && t.max_value != null) {
      if (value >= t.min_value && value <= t.max_value) return t.band;
    } else if (t.operator === "gt" && t.min_value != null && value > t.min_value) {
      return t.band;
    } else if (t.operator === "gte" && t.min_value != null && value >= t.min_value) {
      return t.band;
    } else if (t.operator === "lt" && t.max_value != null && value < t.max_value) {
      return t.band;
    } else if (t.operator === "lte" && t.max_value != null && value <= t.max_value) {
      return t.band;
    } else if (t.operator === "eq" && t.min_value != null && value === t.min_value) {
      return t.band;
    }
  }
  return "normal";
}

export function evaluateBoolean(value: boolean, thresholds: Threshold[]): ThresholdBand {
  for (const t of thresholds) {
    if (t.boolean_expected_value != null) {
      return value === t.boolean_expected_value ? "normal" : t.band;
    }
  }
  return "normal";
}

export const BAND_LABEL: Record<ThresholdBand, string> = {
  normal: "Normal",
  critical: "Critical",
  super_critical: "Super Critical",
};

export const BAND_CLASS: Record<ThresholdBand, string> = {
  normal: "bg-green-100 text-green-700",
  critical: "bg-amber-100 text-amber-700",
  super_critical: "bg-red-100 text-red-700",
};
