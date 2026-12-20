import { useAuth } from "../../context/AuthContext";
import { AttendanceRate, CalculationNote } from "../../components/AttendanceRate";
import {
  IconCalendarEvent,
  IconChecklist,
  IconUserCheck,
  IconUserOff,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { useDashboard } from "../../api/dashboard";
import { BatchChart, Hero, Tile } from "../../components/Overview";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, usePreference } from "../../components/Workspace";

export function TrainerDashboardPage() {
  const { user } = useAuth();
  const [hidden, toggleWidgets] = usePreference(`academy_widgets_hidden_${user?.id}`);
  const { data, error } = useDashboard("trainer");
  const [tracker, setTracker] = useState<any>(null);
  const [risk, setRisk] = useState<any>(null);

  useEffect(() => {
    Promise.all([
      apiRequest("/api/operations/submission-tracker").catch(() => null),
      apiRequest("/api/intelligence/risk-review").catch(() => null),
    ]).then(([t, r]) => {
      setTracker(t);
      setRisk(r);
    });
  }, []);

  if (error) return <Failure message={error} />;
  if (!data) return <Loading />;

  const { kpis, batch_stats } = data;
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <div className="page-pretitle">Trainer Portal</div>
            <h2 className="page-title">Trainer Dashboard</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <button type="button" className="btn btn-outline-secondary" aria-pressed={!hidden} onClick={toggleWidgets}>
              {hidden ? "Show" : "Hide"} operations widgets
            </button>
            <Link to="/trainer/intelligence" className="btn btn-outline-primary">
              Intelligence
            </Link>
            <Link to="/trainer/mark-attendance" className="btn btn-primary">
              Mark Today&apos;s Attendance
            </Link>
            <Link to="/trainer/leaves" className="btn btn-outline-primary">
              {data.can_approve_leave ? "Review Leaves" : "View Leaves"}
            </Link>
          </div>
        </div>
      </div>

      <div className="bento mb-4">
        <Hero title="Assigned cohorts" rate={data.summary.attendance_percentage}>
          <Link to="/trainer/batches">
            <IconUsersGroup /> Assigned batches <b>{kpis.assigned_batches}</b>
          </Link>
          <Link to="/trainer/batches">
            <IconUsers /> Total learners <b>{kpis.total_learners}</b>
          </Link>
          <p className="mt-3">
            {kpis.present_today + kpis.absent_today + kpis.approved_leaves_today === 0
              ? "No attendance recorded today."
              : "Today’s counts include recorded entries only."}{" "}
            {data.today.missing} unmarked today. Pooled learner-days · <CalculationNote value={data.summary} />
          </p>
        </Hero>
        <Tile
          label="Present today · incl. late"
          value={kpis.present_today}
          tone="green"
          icon={<IconUserCheck />}
        />
        <Tile label="Absent today" value={kpis.absent_today} tone="red" icon={<IconUserOff />} />
        <Tile
          label="Approved leaves today"
          value={kpis.approved_leaves_today}
          tone="blue"
          icon={<IconCalendarEvent />}
        />
        <Tile
          label="Pending leave requests"
          value={kpis.pending_leaves}
          tone="amber"
          icon={<IconChecklist />}
          to="/trainer/leaves"
        />
      </div>
      <div className="row row-cards">
        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Batch attendance · 30 days ago through today</h3>
            </div>
            <div className="card-body">
              <BatchChart rows={batch_stats} />
            </div>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">My Assigned Batches</h3>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Learners</th>
                    <th>Attendance %</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batch_stats.map((b) => (
                    <tr key={b.batch_id}>
                      <td data-label="Batch">
                        <div className="fw-semibold">{b.batch_name}</div>
                        <div className="text-muted small">{b.course_name}</div>
                      </td>
                      <td data-label="Learners">{b.learner_count}</td>
                      <td data-label="Attendance %" className="fw-bold">
                        <AttendanceRate value={b} />
                      </td>
                      <td data-label="Status">
                        <StatusBadge status={b.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {!hidden && (tracker || risk) && (
        <div className="row row-cards mt-3">
          {tracker && (
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header d-flex justify-content-between align-items-center">
                  <h3 className="card-title m-0">Today&apos;s Submission Status</h3>
                  <Link to="/trainer/operations" className="btn btn-sm btn-outline-primary">Tracker</Link>
                </div>
                <div className="card-body">
                  <div className="d-flex flex-wrap gap-3 mb-2">
                    <span><strong className="text-green">{tracker.summary.completed}</strong> Completed</span>
                    <span><strong className="text-yellow">{tracker.summary.incomplete}</strong> Incomplete</span>
                    <span><strong className="text-red">{tracker.summary.pending}</strong> Pending</span>
                  </div>
                  <p className="text-muted small mb-0">{tracker.policy_notice}</p>
                </div>
              </div>
            </div>
          )}
          {risk && (
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header d-flex justify-content-between align-items-center">
                  <h3 className="card-title m-0">Learners Needing Attention ({risk.overview.flagged_count})</h3>
                  <Link to="/trainer/intelligence" className="btn btn-sm btn-outline-primary">Review</Link>
                </div>
                <div className="card-body">
                  {risk.learners.length === 0 ? (
                    <p className="text-muted mb-0">No learners flagged in your assigned batches.</p>
                  ) : (
                    <ul className="list-unstyled mb-0">
                      {risk.learners.slice(0, 4).map((l: any) => (
                        <li key={`${l.learner_id}-${l.batch_id}`} className="d-flex justify-content-between align-items-center py-1 border-bottom">
                          <div>
                            <Link to={`/trainer/learners/${l.learner_id}`} className="fw-semibold">{l.full_name}</Link>
                            <div className="text-muted small">{l.reasons[0]}</div>
                          </div>
                          <span className="badge bg-yellow-lt text-yellow">{l.severity}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}
