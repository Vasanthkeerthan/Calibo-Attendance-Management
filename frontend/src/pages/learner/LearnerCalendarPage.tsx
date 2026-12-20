import { AttendanceRate, CalculationNote } from "../../components/AttendanceRate";
import { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, usePreference } from "../../components/Workspace";
const keys: Record<string, string> = {
  Future: "F",
  Ineligible: "N/A",
  "Half Day": "HD",
  Review: "!",
  Present: "P",
  Absent: "A",
  Late: "L",
  "On Leave": "O",
  Holiday: "H",
  "Pending Leave": "PL",
  Unmarked: "–",
};

export function LearnerCalendarPage() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [data, setData] = useState<any>(null);

  const [agenda, toggle] = usePreference("academy_agenda");
  const [error, fail] = useState("");
  useEffect(() => {
    let active = true;
    setData(null);
    fail("");
    if (year < 1000 || year > 9999) {
      fail("Enter a four-digit year");
      return;
    }

    apiRequest(`/api/attendance/my-calendar?month=${month}&year=${year}`)
      .then((value) => {
        if (active) setData(value);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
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
            <select
              aria-label="Month"
              className="form-select w-auto"
              value={month}
              onChange={(e) => setMonth(Number(e.target.value))}
            >
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>
                  {new Date(year, m - 1, 1).toLocaleString("en-US", { month: "long" })}
                </option>
              ))}
            </select>
            <input
              aria-label="Year"
              type="number"
              className="form-control w-auto"
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
            />
          </div>
        </div>
      </div>

      {error ? (
        <Failure message={error} />
      ) : !data ? (
        <Loading />
      ) : (
        <>
          <p><CalculationNote value={data.summary} /></p>
          {!data.days.some((day: { status: string }) =>
            ["Present", "Absent", "Late", "On Leave"].includes(day.status),
          ) && <p role="status">No attendance recorded this month.</p>}
          <div className="row row-cards mb-3">
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Attendance %</div>
                  <div className="h2 m-0 text-primary"><AttendanceRate value={data.summary} /></div>
                </div>
              </div>
            </div>
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Countable Days</div>
                  <div className="h2 m-0">{data.summary.countable_working_days ?? "N/A"}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Present</div>
                  <div className="h2 m-0 text-green">{data.summary.present_days}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Late</div>
                  <div className="h2 m-0 text-yellow">{data.summary.late_days}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Absent</div>
                  <div className="h2 m-0 text-red">{data.summary.absent_days}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Approved Leave</div>
                  <div className="h2 m-0 text-blue">{data.summary.approved_leave_days}</div>
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <h3 className="card-title m-0">
                {new Date(year, month - 1, 1).toLocaleString("en-US", { month: "long", year: "numeric" })}
              </h3>
              <div className="btn-group">
                {["Month", "Agenda"].map((v, i) => (
                  <button
                    key={v}
                    className={"btn " + (!!i === agenda ? "btn-primary" : "")}
                    aria-pressed={!!i === agenda}
                    onClick={() => {
                      if (!!i !== agenda) toggle();
                    }}
                  >
                    {v}
                  </button>
                ))}
              </div>
              <div className="d-flex flex-wrap gap-2 w-100">
                {Object.entries(keys).map(([name, code]) => (
                  <span key={name}>
                    {code} <StatusBadge status={name} />
                  </span>
                ))}
              </div>
            </div>
            <div className="card-body">
              {agenda ? (
                <ul className="list-group list-group-flush">
                  {data.days.map((day: any) => (
                    <li key={day.date} className="list-group-item d-flex flex-wrap gap-3">
                      <time>
                        {day.date} · {day.weekday}
                      </time>
                      <StatusBadge status={day.status} />
                      {day.holiday_title} {day.remarks}
                    </li>
                  ))}
                </ul>
              ) : (
                <>
                  <div className="calendar-grid mb-2 text-center fw-semibold text-muted small">
                    <div>Sun</div>
                    <div>Mon</div>
                    <div>Tue</div>
                    <div>Wed</div>
                    <div>Thu</div>
                    <div>Fri</div>
                    <div>Sat</div>
                  </div>
                  <div className="calendar-grid">
                    {Array.from({ length: firstWeekday }).map((_, idx) => (
                      <div key={`empty-${idx}`} className="calendar-cell-empty" />
                    ))}
                    {data.days.map((d: any) => (
                      <div
                        role="img"
                        aria-label={[d.date, d.status, d.holiday_title].join(" ")}
                        key={d.date}
                        className={`calendar-cell status-${d.color}`}
                      >
                        <div className="d-flex justify-content-between align-items-center">
                          <strong>{d.day}</strong>
                          <span className="small text-muted d-none d-md-inline">{d.weekday}</span>
                        </div>
                        <div>
                          <span className="short-day">{keys[d.status]}</span>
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
                </>
              )}
            </div>
          </div>
        </>
      )}
    </>
  );
}
