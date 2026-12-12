/**
 * Severity pill for an inspection finding (MRPL Phase 4).
 *
 * Maps the backend Severity enum (LOW/MEDIUM/HIGH/CRITICAL) to a themed,
 * icon+text badge so severity is understandable at a glance and never
 * color-only (accessibility). Uses the existing design-system CSS variables.
 */

import { Circle } from "lucide-react";
import { SEVERITY_META } from "./severityMeta.js";

export default function SeverityBadge({ severity }) {
  const key = String(severity || "").toUpperCase();
  const m = SEVERITY_META[key] || { color: "var(--neutral)", Icon: Circle, filled: false };

  const style = m.filled
    ? { background: m.color, color: "#fff", borderColor: m.color }
    : {
        background: `color-mix(in srgb, ${m.color} 14%, transparent)`,
        color: m.color,
        borderColor: `color-mix(in srgb, ${m.color} 35%, transparent)`,
      };

  return (
    <span className="badge" style={style}>
      <m.Icon size={12} aria-hidden="true" />
      {key || "UNKNOWN"}
    </span>
  );
}
