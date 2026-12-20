import { useAuth } from "../../context/AuthContext";
import { CalculationNote } from "../../components/AttendanceRate";
import { IconCalendarEvent, IconCheck, IconClock, IconFlame, IconUserOff } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { useDashboard } from "../../api/dashboard";
import { ApexChart } from "../../components/ApexChart";
import { Hero, Tile } from "../../components/Overview";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, usePreference } from "../../components/Workspace";

export function LearnerDashboardPage() {
  const { user } = useAuth();
  const [hidden, toggleWidgets] = usePreference(`academy_widgets_hidden_${user?.id}`);
  const { data, error } = useDashboard("learner");
  const [commitment, setCommitment] = useState<any>(null);

  useEffect(() => {
    apiRequest("/api/intelligence/commitment").then(setCommitment).catch(() => null);
  }, []);

  if (error) return <Failure message={error} />;
  if (!data) return <Loading />;

  const { learner, summary, recent_history } = data;
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">
              {learner.learner_code} • {learner.batch_name} ({learner.course_name})
            </div>
            <h2 className="page-title">Welcome, {learner.full_name}</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <button type="button" className="btn btn-outline-secondary" aria-pressed={!hidden} onClick={toggleWidgets}>
              {hidden ? "Show" : "Hide"} commitment widgets
            </button>
            <Link to="/learner/commitment" className="btn btn-outline-primary">
              <IconFlame size={16} className="me-1" /> My Commitment
            </Link>
            <Link to="/learner/calendar" className="btn btn-outline-primary">
              Attendance Calendar
            </Link>
            <Link to="/learner/apply-leave" className="btn btn-primary">
              Apply for Leave ({summary.pending_leave_applications} Pending)
            </Link>
          </div>
        </div>
      </div>

      <div className="bento mb-4">
        <Hero title="Overall attendance" rate={summary.attendance_percentage}>
          <p><CalculationNote value={summary} /></p>
          <p>
            <b>{summary.present_days + summary.late_days}</b> attended / {summary.countable_working_days ?? "N/A"}{" "}
            countable days
          </p>
          <p>{summary.total_working_days} working days</p>
          <Link to="/learner/leaves">{summary.pending_leave_applications} pending requests</Link>
        </Hero>
        <Tile label="Present days" value={summary.present_days} tone="green" icon={<IconCheck />} />
        <Tile label="Late days" value={summary.late_days} tone="amber" icon={<IconClock />} />
        <Tile label="Absent days" value={summary.absent_days} tone="red" icon={<IconUserOff />} />
        <Tile
          label="Approved leave days"
          value={summary.approved_leave_days}
          tone="blue"
          icon={<IconCalendarEvent />}
        />
      </div>
      {!hidden && commitment && (
        <div className="alert alert-success d-flex flex-wrap align-items-center justify-content-between gap-2 mb-4">
          <div>
            <strong>
              <IconFlame size={16} className="me-1" />
              Attended Streak: {commitment.streak.current_streak} day(s)
            </strong>{" "}
            <span className="small">· {commitment.encouragement}</span>
          </div>
          <Link to="/learner/commitment" className="btn btn-sm btn-outline-success">
            View Consistency &amp; Heatmap
          </Link>
        </div>
      )}
      {!recent_history.length ? (
        <p role="status">No attendance recorded yet.</p>
      ) : (
        recent_history[0].status === "Absent" && (
          <div className="alert alert-warning">
            Your latest record shows an absence on {recent_history[0].date}. Contact your trainer if this
            needs correction.
          </div>
        )
      )}
      <div className="row row-cards">
        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Breakdown · recorded outcomes</h3>
            </div>
            <div className="card-body">
              <ApexChart
                type="donut"
                height={260}
                options={{
                  labels: ["Present", "Late", "Absent", "Approved Leave"],
                  colors: ["#2fb344", "#f59f00", "#d63939", "#206bc4"],
                  legend: { position: "bottom" },
                }}
                series={[
                  summary.present_days,
                  summary.late_days,
                  summary.absent_days,
                  summary.approved_leave_days,
                ]}
              />
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card">
            <div className="card-header d-flex justify-content-between align-items-center">
              <h3 className="card-title m-0">Recent Attendance History</h3>
              <Link to="/learner/calendar" className="btn btn-sm btn-outline-primary">
                Full Calendar
              </Link>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Remarks</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_history.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="text-center text-muted py-4">
                        No attendance records yet
                      </td>
                    </tr>
                  ) : (
                    recent_history.map((r) => (
                      <tr key={r.date}>
                        <td data-label="Date">{r.date}</td>
                        <td data-label="Status">
                          <StatusBadge status={r.status} />
                        </td>
                        <td data-label="Remarks" className="small text-muted">
                          {r.remarks || "-"}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
