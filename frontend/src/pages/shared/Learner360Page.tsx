import {
  IconArrowLeft,
  IconCalendarEvent,
  IconCheck,
  IconClock,
  IconFlame,
  IconHistory,
  IconInfoCircle,
  IconUserOff,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { AttendanceHeatmap } from "../../components/AttendanceHeatmap";
import { CalculationNote } from "../../components/AttendanceRate";
import { Hero, Tile } from "../../components/Overview";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading } from "../../components/Workspace";
import { useAuth } from "../../context/AuthContext";

export function Learner360Page() {
  const { learnerId } = useParams();
  const { user } = useAuth();
  const targetId = learnerId || String(user?.learner_id ?? "");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!targetId) return;
    let active = true;
    setData(null);
    setError("");
    apiRequest(`/api/intelligence/learner-360/${targetId}`)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((e: any) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [targetId]);

  if (error) return <Failure message={error} />;
  if (!data) return <Loading />;

  const { learner, summary, punctuality, streak, encouragement, batch_history, monthly_trends, leave_history, corrections, heatmap, attention } = data;
  const backPath =
    user?.role === "admin"
      ? "/admin/intelligence"
      : user?.role === "trainer"
        ? "/trainer/intelligence"
        : "/learner";

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">
              Learner 360° Profile · <span className="font-monospace">{learner.learner_code}</span>
            </div>
            <h1 className="page-title">{learner.full_name}</h1>
            <p className="text-muted mb-0">
              {learner.batch_name} ({learner.course_name}) · Joined {learner.joining_date} ·{" "}
              <StatusBadge status={learner.status} />
            </p>
          </div>
          <div className="col-auto ms-auto">
            <Link to={backPath} className="btn btn-outline-secondary">
              <IconArrowLeft size={16} className="me-1" /> Back
            </Link>
          </div>
        </div>
      </div>

      {attention && attention.needs_review && (
        <div className="alert alert-warning mb-3">
          <div className="fw-semibold mb-1">Advisory Attention Indicators (Not official policy violations)</div>
          <ul className="mb-1 small ps-3">
            {attention.reasons.map((r: string, i: number) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
          <small className="text-muted">{attention.notice}</small>
        </div>
      )}

      {!attention && (
        <div className="alert alert-success d-flex align-items-start gap-2 mb-3">
          <IconInfoCircle size={18} className="flex-shrink-0 mt-1" />
          <span className="small">{encouragement}</span>
        </div>
      )}

      <div className="bento mb-4">
        <Hero title="Verified attendance" rate={summary.attendance_percentage}>
          <p><CalculationNote value={summary} /></p>
          <p>
            <b>{summary.present_days + summary.late_days}</b> attended / {summary.countable_working_days ?? "N/A"} countable
          </p>
          <p>
            <IconFlame size={15} className="me-1" />
            Current attended streak: <b>{streak.current_streak}</b> day(s) (Best: {streak.longest_streak})
          </p>
          <p className="small mb-0">
            Punctuality: <b>{punctuality.on_time_rate == null ? "N/A" : `${punctuality.on_time_rate}%`}</b> on-time
          </p>
        </Hero>
        <Tile label="Present on time" value={summary.present_days} tone="green" icon={<IconCheck />} />
        <Tile label="Late arrivals" value={summary.late_days} tone="amber" icon={<IconClock />} />
        <Tile label="Recorded absences" value={summary.absent_days} tone="red" icon={<IconUserOff />} />
        <Tile label="Approved leave" value={summary.approved_leave_days} tone="blue" icon={<IconCalendarEvent />} />
      </div>

      <div className="row row-cards mb-4">
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Monthly Attendance Trend</h2>
            </div>
            <div className="card-body">
              {monthly_trends.length === 0 ? (
                <p className="text-muted mb-0">No monthly trend data available yet.</p>
              ) : (
                <ApexChart
                  type="area"
                  height={260}
                  options={{
                    xaxis: { categories: monthly_trends.map((m: any) => m.label) },
                    yaxis: { min: 0, max: 100 },
                    colors: ["#4f46e5"],
                    stroke: { curve: "smooth", width: 2 },
                    dataLabels: { enabled: false },
                  }}
                  series={[{ name: "Attendance %", data: monthly_trends.map((m: any) => m.attendance_percentage) }]}
                />
              )}
            </div>
          </div>
        </div>
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Attendance Heatmap (Recent Period)</h2>
            </div>
            <div className="card-body">
              <AttendanceHeatmap
                days={heatmap.days}
                legend={heatmap.legend}
                title={`${heatmap.start} to ${heatmap.end}`}
              />
            </div>
          </div>
        </div>
      </div>

      <div className="row row-cards mb-4">
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Authorized Batch History</h2>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Course</th>
                    <th>Dates</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batch_history.map((bh: any) => (
                    <tr key={bh.id}>
                      <td data-label="Batch">
                        <div className="fw-semibold">{bh.batch_name}</div>
                        <div className="text-muted small font-monospace">{bh.batch_code}</div>
                      </td>
                      <td data-label="Course">{bh.course_name}</td>
                      <td data-label="Dates" className="small">
                        {bh.assigned_date} → {bh.end_date || "Present"}
                      </td>
                      <td data-label="Status">
                        <StatusBadge status={bh.is_active ? "Active" : "Completed"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Leave History</h2>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Type</th>
                    <th>Dates</th>
                    <th>Reason</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {leave_history.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="text-center text-muted py-4">
                        No leave records in authorized scope
                      </td>
                    </tr>
                  ) : (
                    leave_history.map((lv: any) => (
                      <tr key={lv.id}>
                        <td data-label="Type">{lv.leave_type}</td>
                        <td data-label="Dates" className="small">{lv.from_date} → {lv.to_date}</td>
                        <td data-label="Reason" className="small">{lv.reason}</td>
                        <td data-label="Status"><StatusBadge status={lv.status} /></td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {user?.role !== "learner" && (
        <div className="card">
          <div className="card-header d-flex align-items-center gap-2">
            <IconHistory size={18} />
            <h2 className="card-title">Relevant Attendance Corrections</h2>
          </div>
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Batch</th>
                  <th>Change</th>
                  <th>Reason</th>
                  <th>By</th>
                </tr>
              </thead>
              <tbody>
                {corrections.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="text-center text-muted py-4">
                      No corrections logged for this learner in authorized scope
                    </td>
                  </tr>
                ) : (
                  corrections.map((c: any) => (
                    <tr key={c.id}>
                      <td data-label="Date">{c.attendance_date}</td>
                      <td data-label="Batch">{c.batch_name}</td>
                      <td data-label="Change">
                        <StatusBadge status={c.old_status || "-"} /> → <StatusBadge status={c.new_status} />
                      </td>
                      <td data-label="Reason" className="small">{c.reason}</td>
                      <td data-label="By">{c.changed_by}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}

