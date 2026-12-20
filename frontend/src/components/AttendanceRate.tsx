export interface Calculation {
  attendance_percentage: number | null;
  calculation_status: "complete" | "provisional" | "unavailable";
  period: { start: string; end: string; as_of: string; elapsed_through: string | null };
  missing_days: number;
  pending_days: number;
  half_days: number;
  review_days: number;
  unresolved_days: number;
}

export function CalculationNote({ value }: { value: Calculation }) {
  const { period, missing_days, pending_days, half_days, review_days } = value;
  const reasons = [
    missing_days && `${missing_days} unmarked`,
    pending_days && `${pending_days} pending leave`,
    half_days && `${half_days} half-day`,
    review_days && `${review_days} needing review`,
  ].filter(Boolean).join(", ");
  return (
    <span className="small">
      {period.elapsed_through ? `${period.start} to ${period.elapsed_through}` : "No elapsed days"}
      {value.calculation_status === "unavailable"
        ? reasons ? " · Awaiting review" : " · No countable days"
        : value.calculation_status === "provisional" ? " · Provisional" : ""}
      {reasons && ` · ${reasons}`}
    </span>
  );
}

export function AttendanceRate({ value }: { value: Calculation }) {
  return (
    <span>
      {value.attendance_percentage == null ? "N/A" : `${value.attendance_percentage}%`}
      {value.calculation_status === "provisional" && " · Provisional"}
      {value.unresolved_days > 0 && (
        <small className="d-block" title="Unmarked, pending, partial or conflicting days">
          {value.unresolved_days} unresolved
        </small>
      )}
    </span>
  );
}
