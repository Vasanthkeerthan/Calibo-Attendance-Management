import { CalculationNote } from "../../components/AttendanceRate";
import {
  IconCalendarEvent,
  IconChalkboard,
  IconCheck,
  IconUserCheck,
  IconUserOff,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { useDashboard } from "../../api/dashboard";
import { ApexChart } from "../../components/ApexChart";
import { BatchChart, Hero, Tile } from "../../components/Overview";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, usePreference } from "../../components/Workspace";
import { useAuth } from "../../context/AuthContext";

export function AdminDashboardPage() {
  const { user } = useAuth();
  const [presenting, present] = useState(false);
  const [hidden, toggleWidgets] = usePreference(`academy_widgets_hidden_${user?.id}`);
  const { data, error } = useDashboard("admin");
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

  const { kpis, batch_stats, trend, recent_pending_leaves } = data;

  const days = trend;
  const last = days.at(-1),
    previous = days.at(-2);
  const change = last && previous ? last.present + last.late - previous.present - previous.late : null;
  const active = batch_stats.filter((b) => b.status === "Active");
  return (
    <>
      <div className="page-header dashboard-heading">
        <h1 className="page-title">{presenting ? "Academy overview" : `Welcome back, ${user?.full_name}`}</h1>
        <button type="button" className="btn btn-outline-secondary" onClick={() => present(!presenting)}>
          {presenting ? "Exit presentation" : "Present overview"}
        </button>
        {!presenting && <><button type="button" className="btn btn-outline-secondary" aria-pressed={!hidden} onClick={toggleWidgets}>
              {hidden ? "Show" : "Hide"} operations widgets
            </button>
        <Link to="/admin/intelligence" className="btn btn-outline-primary">
          Intelligence
        </Link>
        <Link to="/admin/operations" className="btn btn-outline-primary">
          Submission Tracker
        </Link>
        <Link to="/admin/batches" className="btn btn-outline-primary">
          Manage Batches
        </Link>
        <Link to="/admin/reports" className="btn btn-primary">
          View Reports
        </Link></>}
      </div>
      <div className="bento">
        <Hero title="Academy attendance" rate={kpis.overall_attendance_percentage}>
          <p>Pooled learner-days · <CalculationNote value={data.summary} /></p>
          <Link to="/admin/learners">
            <IconUsers /> Total learners <b>{kpis.total_learners}</b>
          </Link>
          <Link to="/admin/trainers">
            <IconChalkboard /> Total trainers <b>{kpis.total_trainers}</b>
          </Link>
          <Link to="/admin/batches">
            <IconUsersGroup /> Active batches <b>{kpis.active_batches}</b>
          </Link>
        </Hero>
        <Tile
          label="Present today · incl. late"
          value={kpis.present_today}
          tone="green"
          icon={<IconUserCheck />}
          history={days.map((t) => t.present + t.late)}
        />
        <Tile
          label="Absent today"
          value={kpis.absent_today}
          tone="red"
          icon={<IconUserOff />}
          history={days.map((t) => t.absent)}
        />
        <Tile
          label="On approved leave today"
          value={kpis.on_leave_today}
          tone="blue"
          icon={<IconCalendarEvent />}
          history={days.map((t) => t.on_leave)}
        />
        <Tile
          label="Pending leave requests"
          value={kpis.pending_leaves}
          tone="amber"
          icon={<IconCheck />}
          to="/admin/leaves?status=Pending"
        />
      </div>
      <p className="text-muted mt-2">
        {kpis.present_today + kpis.absent_today + kpis.on_leave_today === 0
          ? "No attendance recorded today."
          : "Today's totals include recorded entries only."}{" "}
        {data.today.missing} unmarked today. Batch rates pool learner-days and are provisional.
      </p>
      <div className="row row-cards mb-4">
        <div className="col-xl-6">
          <section className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Batch attendance · 30 days ago through today</h2>
            </div>
            <div className="card-body">
              <BatchChart rows={batch_stats} />
            </div>
          </section>
        </div>
        <div className="col-xl-6">
          <section className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Daily attendance · recorded dates</h2>
            </div>
            <div className="card-body">
              <ApexChart
                type="area"
                height={280}
                options={{
                  xaxis: { categories: trend.map((t) => t.date) },
                  colors: ["#2fb344", "#f59f00", "#d63939", "#206bc4"],
                  stroke: { curve: "straight", width: 2 },
                  dataLabels: { enabled: false },
                }}
                series={[
                  { name: "Present", data: trend.map((t) => t.present) },
                  { name: "Late", data: trend.map((t) => t.late) },
                  { name: "Absent", data: trend.map((t) => t.absent) },
                  { name: "On Leave", data: trend.map((t) => t.on_leave) },
                ]}
              />
              {change !== null && (
                <p className="mb-0 mt-2 text-muted">
                  Present + late · {change > 0 ? "+" : ""}
                  {change} on {last?.date} vs {previous?.date}
                </p>
              )}
            </div>
          </section>
        </div>
      </div>

      {!presenting && <>
      <div className="row row-cards">
        <div className="col-lg-7">
          <div className="card">
            <div className="card-header d-flex justify-content-between align-items-center">
              <h3 className="card-title m-0">Pending Leave Applications</h3>
              <Link to="/admin/leaves" className="btn btn-sm btn-outline-primary">
                Review All
              </Link>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Learner</th>
                    <th>Batch</th>
                    <th>Dates</th>
                    <th>Type</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_pending_leaves.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="text-center text-muted py-4">
                        No pending leave requests
                      </td>
                    </tr>
                  ) : (
                    recent_pending_leaves.map((lv) => (
                      <tr key={lv.id}>
                        <td data-label="Learner">
                          <div className="fw-semibold">{lv.learner_name}</div>
                          <div className="text-muted small">{lv.learner_code}</div>
                        </td>
                        <td data-label="Batch">{lv.batch_name}</td>
                        <td data-label="Dates" className="small">
                          {lv.from_date} to {lv.to_date}
                        </td>
                        <td data-label="Type">
                          <span className="badge bg-yellow-lt text-yellow">{lv.leave_type}</span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title m-0">Active Batches</h3>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Learners</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {active.length === 0 && (
                    <tr>
                      <td colSpan={3}>No active batches</td>
                    </tr>
                  )}
                  {active.map((b) => (
                    <tr key={b.batch_id}>
                      <td data-label="Batch">
                        <div className="fw-semibold">{b.batch_name}</div>
                        <div className="text-muted small">{b.course_name}</div>
                      </td>
                      <td data-label="Learners">{b.learner_count}</td>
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
                  <h3 className="card-title m-0">Today&apos;s Submission Completeness</h3>
                  <Link to="/admin/operations" className="btn btn-sm btn-outline-primary">Open Tracker</Link>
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
                  <h3 className="card-title m-0">Learners Requiring Review ({risk.overview.flagged_count})</h3>
                  <Link to="/admin/intelligence" className="btn btn-sm btn-outline-primary">Intelligence Hub</Link>
                </div>
                <div className="card-body">
                  {risk.learners.length === 0 ? (
                    <p className="text-muted mb-0">No learners flagged under current advisory rules.</p>
                  ) : (
                    <ul className="list-unstyled mb-0">
                      {risk.learners.slice(0, 4).map((l: any) => (
                        <li key={`${l.learner_id}-${l.batch_id}`} className="d-flex justify-content-between align-items-center py-1 border-bottom">
                          <div>
                            <Link to={`/admin/learners/${l.learner_id}`} className="fw-semibold">{l.full_name}</Link>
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
      </>}
    </>
  );
}
