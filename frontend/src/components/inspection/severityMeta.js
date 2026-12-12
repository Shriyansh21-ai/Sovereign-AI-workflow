/**
 * Shared severity metadata for inspection findings (MRPL Phase 4).
 *
 * Kept in a plain module (no component export) so that both SeverityBadge and
 * FindingCard can import the colour map / accent helper without tripping the
 * `react-refresh/only-export-components` rule (a component file must export
 * only components for Fast Refresh to work).
 */

import { AlertTriangle, AlertOctagon, Info } from "lucide-react";

export const SEVERITY_META = {
  CRITICAL: { color: "var(--danger)", Icon: AlertOctagon, filled: true },
  HIGH: { color: "var(--danger)", Icon: AlertTriangle, filled: false },
  MEDIUM: { color: "var(--warn)", Icon: AlertTriangle, filled: false },
  LOW: { color: "var(--info)", Icon: Info, filled: false },
};

/** Severity accent color (for card borders etc.). */
export function severityColor(severity) {
  return (
    SEVERITY_META[String(severity || "").toUpperCase()] || {
      color: "var(--neutral)",
    }
  ).color;
}
