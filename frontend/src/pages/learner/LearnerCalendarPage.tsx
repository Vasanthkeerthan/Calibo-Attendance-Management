import { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";

export function LearnerCalendarPage() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiRequest(`/api/attendance/my-calendar?month=${month}&year=${year}`).then(setData);
  }, [month, year]);

  const firstWeekday = data ? new Date(year, month - 1, 1).getDay() : 0; // 0=Sun

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">My Monthly Attendance Calendar</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <select className="form-select w-auto" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>
                  {new Date(2026, m - 1, 1).toLocaleString("en-US", { month: "long" })}
                </option>
              ))}
            </select>
            <input
              type="number"
              className="form-control w-auto"
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
            />
          </div>
        </div>
      </div>

      {data && (
        <>
          {/* Summary Strip */}
          <div className="row row-cards mb-3">
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Attendance %</div><div className="h2 m-0 text-primary">{data.summary.attendance_percentage}%</div></div></div>
            </div>
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Countable Days</div><div className="h2 m-0">{data.summary.countable_working_days}</div></div></div>
            </div>
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Present</div><div className="h2 m-0 text-green">{data.summary.present_days}</div></div></div>
            </div>
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Late</div><div className="h2 m-0 text-yellow">{data.summary.late_days}</div></div></div>
            </div>
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Absent</div><div className="h2 m-0 text-red">{data.summary.absent_days}</div></div></div>
            </div>
            <div className="col-sm-6 col-lg-2">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Approved Leave</div><div className="h2 m-0 text-blue">{data.summary.approved_leave_days}</div></div></div>
            </div>
          </div>

          <div className="card">
            <div className="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <h3 className="card-title m-0">
                {new Date(year, month - 1, 1).toLocaleString("en-US", { month: "long", year: "numeric" })}
              </h3>
              {/* Exact BRD §5.5 Color Legend */}
              <div className="d-flex flex-wrap gap-3 small">
                <span><span className="calendar-legend-dot bg-green me-1" /> Present</span>
                <span><span className="calendar-legend-dot bg-red me-1" /> Absent</span>
                <span><span className="calendar-legend-dot bg-yellow me-1" /> Late</span>
                <span><span className="calendar-legend-dot bg-blue me-1" /> Approved Leave</span>
                <span><span className="calendar-legend-dot bg-secondary me-1" /> Holiday / Non-working</span>
              </div>
            </div>

            <div className="card-body">
              <div className="calendar-grid mb-2 text-center fw-semibold text-muted small">
                <div>Sun</div><div>Mon</div><div>Tue</div><div>Wed</div><div>Thu</div><div>Fri</div><div>Sat</div>
              </div>
              <div className="calendar-grid">
                {Array.from({ length: firstWeekday }).map((_, idx) => (
                  <div key={`empty-${idx}`} className="calendar-cell-empty" />
                ))}
                {data.days.map((d: any) => (
                  <div key={d.date} className={`calendar-cell status-${d.color}`}>
                    <div className="d-flex justify-content-between align-items-center">
                      <strong>{d.day}</strong>
                      <span className="small text-muted d-none d-md-inline">{d.weekday}</span>
                    </div>
                    <div>
                      <StatusBadge status={d.status} />
                      {d.holiday_title && d.status === "Holiday" && (
                        <div className="small text-muted text-truncate mt-1" title={d.holiday_title}>
                          {d.holiday_title}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}
