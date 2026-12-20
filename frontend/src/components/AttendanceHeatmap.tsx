import { useState } from "react";

export interface HeatmapDay {
  date: string;
  weekday: string;
  status: string;
  tone: string;
  remarks?: string | null;
  holiday_title?: string | null;
  counts?: {
    present: number;
    late: number;
    absent: number;
    on_leave: number;
    unmarked: number;
    pending: number;
  } | null;
  attendance_percentage?: number | null;
}

export interface HeatmapLegendItem {
  status: string;
  tone: string;
  code: string;
  label: string;
}

const DEFAULT_CODES: Record<string, string> = {
  Present: "P",
  Late: "L",
  Absent: "A",
  "On Leave": "OL",
  Holiday: "H",
  Unmarked: "–",
  "Pending Leave": "PL",
  "Half Day": "HD",
  Review: "!",
  Future: "",
  Ineligible: "",
};

function describeDay(d: HeatmapDay): string {
  const parts = [`${d.date} (${d.weekday})`, d.status];
  if (d.attendance_percentage != null) parts.push(`${d.attendance_percentage}%`);
  if (d.counts) {
    parts.push(
      `P:${d.counts.present} L:${d.counts.late} A:${d.counts.absent} OL:${d.counts.on_leave} U:${d.counts.unmarked}`,
    );
  }
  if (d.holiday_title && d.status === "Holiday") parts.push(d.holiday_title);
  if (d.remarks && d.status !== "Holiday") parts.push(d.remarks);
  return parts.join(" · ");
}

export function AttendanceHeatmap({
  days,
  legend,
  title = "Attendance Heatmap",
}: {
  days: HeatmapDay[];
  legend?: HeatmapLegendItem[];
  title?: string;
}) {
  const [selected, setSelected] = useState("");
  const active = days.find(day => day.date === selected);

  if (!days.length) {
    return <p className="text-muted mb-0">No calendar dates available for this selection.</p>;
  }

  return (
    <div className="heatmap-wrap">
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <span className="small text-muted">{title} · {days.length} day(s)</span>
        <div className="heatmap-legend" role="list" aria-label="Heatmap status legend">
          {(legend || []).filter((item) => !["Pending Leave", "Half Day", "Review"].includes(item.status) || days.some((d) => d.status === item.status)).map((item) => (
            <span key={item.status} className="heatmap-legend-item" role="listitem">
              <i className={`hm-swatch tone-${item.tone}`} aria-hidden="true" />
              {item.label}
            </span>
          ))}
        </div>
      </div>

      <div className="heatmap-grid" role="group" aria-label={title}>
        {days.map((d) => {
          const label = describeDay(d);
          const code = DEFAULT_CODES[d.status] ?? "";
          const isSelected = active?.date === d.date;
          return (
            <button
              type="button"
              key={d.date}
              className={`hm-cell tone-${d.tone} ${isSelected ? "selected" : ""}`}
              aria-label={`${d.date.slice(8)}${code} · ${label}`}
              aria-pressed={isSelected}
              title={label}
              onClick={() => setSelected(d.date)}
              onFocus={() => setSelected(d.date)}
            >
              <span className="hm-daynum">{d.date.slice(8)}</span>
              <span className="hm-code">{code}</span>
            </button>
          );
        })}
      </div>

      <div className="heatmap-inspector mt-3" role="status" aria-live="polite">
        {active ? (
          <div className="d-flex flex-wrap align-items-center gap-3">
            <strong>{active.date} · {active.weekday}</strong>
            <span className={`hm-pill tone-${active.tone}`}>{active.status}</span>
            {active.attendance_percentage != null && (
              <span><strong>{active.attendance_percentage}%</strong> pooled rate</span>
            )}
            {active.counts && (
              <span className="text-muted small">
                Present: {active.counts.present} · Late: {active.counts.late} · Absent: {active.counts.absent} ·
                Approved Leave: {active.counts.on_leave} · Unrecorded: {active.counts.unmarked}
              </span>
            )}
            {active.holiday_title && active.status === "Holiday" && (
              <span className="text-muted small">{active.holiday_title}</span>
            )}
            {active.remarks && active.status !== "Holiday" && (
              <span className="text-muted small">{active.remarks}</span>
            )}
          </div>
        ) : (
          <span className="text-muted small">Select or focus any date cell to inspect attendance details.</span>
        )}
      </div>
    </div>
  );
}

