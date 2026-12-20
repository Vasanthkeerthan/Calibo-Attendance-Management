import { IconChecklist, IconHistory, IconRefresh } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, localDate, notify, reportError } from "../../components/Workspace";
import { useAuth } from "../../context/AuthContext";

export function OperationsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [tab, setTab] = useState<"tracker" | "activity">("tracker");
  const [targetDate, setTargetDate] = useState(localDate());
  const [tracker, setTracker] = useState<any>(null);
  const [activity, setActivity] = useState<any>(null);
  const [eventType, setEventType] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const pageSize = 30;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    if (tab === "tracker") {
      apiRequest(`/api/operations/submission-tracker?target_date=${targetDate || localDate()}`)
        .then((res) => {
          if (active) setTracker(res);
        })
        .catch((e: any) => {
          if (active) setError(e.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else if (isAdmin) {
      const params = new URLSearchParams({
        limit: String(pageSize),
        offset: String(page * pageSize),
      });
      if (eventType) params.set("event_type", eventType);
      if (search.trim()) params.set("search", search.trim());
      apiRequest(`/api/operations/activity-centre?${params.toString()}`)
        .then((res) => {
          if (active) setActivity(res);
        })
        .catch((e: any) => {
          if (active) setError(e.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }
    return () => {
      active = false;
    };
  }, [tab, targetDate, eventType, search, page, isAdmin]);

  const syncAlerts = async () => {
    try {
      const res = await apiRequest<{ created: number }>("/api/notifications/sync-alerts", { method: "POST" });
      window.dispatchEvent(new Event("academy-notifications"));
      notify(res.created ? `Created ${res.created} submission alert(s)` : "All submission alerts are already up to date");
    } catch (e) {
      reportError(e);
    }
  };

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">Academy Operations</div>
            <h1 className="page-title">Submission Tracker & Activity</h1>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            {tab === "tracker" && (
              <>
                <input
                  type="date"
                  aria-label="Target date"
                  className="form-control w-auto"
                  max={localDate()}
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                />
                <button type="button" className="btn btn-outline-primary" onClick={syncAlerts}>
                  <IconRefresh size={16} className="me-1" /> Sync today's alerts
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      <ul className="nav nav-tabs mb-3" role="tablist">
        <li className="nav-item" role="presentation">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "tracker"}
            className={`nav-link d-flex align-items-center gap-1 ${tab === "tracker" ? "active" : ""}`}
            onClick={() => setTab("tracker")}
          >
            <IconChecklist size={16} /> Submission Tracker
          </button>
        </li>
        {isAdmin && (
          <li className="nav-item" role="presentation">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "activity"}
              className={`nav-link d-flex align-items-center gap-1 ${tab === "activity" ? "active" : ""}`}
              onClick={() => setTab("activity")}
            >
              <IconHistory size={16} /> Audit & Activity Centre
            </button>
          </li>
        )}
      </ul>

      {error ? (
        <Failure message={error} />
      ) : loading ? (
        <Loading />
      ) : tab === "tracker" && tracker ? (
        <>
          <div className="row row-cards mb-3">
            <div className="col-6 col-lg-3">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Active Batches</div><div className="h2 m-0">{tracker.summary.total_batches}</div></div></div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Completed</div><div className="h2 m-0 text-green">{tracker.summary.completed}</div></div></div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Incomplete</div><div className="h2 m-0 text-yellow">{tracker.summary.incomplete}</div></div></div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm"><div className="card-body"><div className="text-muted small">Pending</div><div className="h2 m-0 text-red">{tracker.summary.pending}</div></div></div>
            </div>
          </div>
          <p className="text-muted small mb-3">{tracker.policy_notice}</p>
          <div className="card">
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Status</th>
                    <th>Eligible</th>
                    <th>Recorded</th>
                    <th>Missing</th>
                    <th>Completeness</th>
                    <th className="w-1">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {tracker.batches.length === 0 ? (
                    <tr><td colSpan={7} className="text-center text-muted py-4">No active batches for {tracker.date}</td></tr>
                  ) : (
                    tracker.batches.map((b: any) => (
                      <tr key={b.batch_id}>
                        <td data-label="Batch">
                          <div className="fw-semibold">{b.batch_name}</div>
                          <div className="text-muted small font-monospace">{b.batch_code} · {b.course_name}</div>
                        </td>
                        <td data-label="Status">
                          <span className={`badge ${b.status === "Completed" ? "bg-green-lt text-green" : b.status === "Incomplete" ? "bg-yellow-lt text-yellow" : b.status === "Pending" ? "bg-red-lt text-red" : "bg-secondary-lt text-secondary"}`}>
                            {b.status}
                          </span>
                        </td>
                        <td data-label="Eligible">{b.eligible_learners}</td>
                        <td data-label="Recorded">{b.recorded_count}</td>
                        <td data-label="Missing">{b.missing_count}</td>
                        <td data-label="Completeness">{b.completion_percentage == null ? "N/A" : `${b.completion_percentage}%`}</td>
                        <td data-label="Action">
                          {b.missing_count > 0 && <Link to={`${isAdmin ? "/admin/attendance" : "/trainer/mark-attendance"}?batch_id=${b.batch_id}&date=${tracker.date}`} className="btn btn-sm btn-outline-primary">
                            Mark
                          </Link>}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : tab === "activity" && activity ? (
        <div className="card">
          <div className="card-header d-flex flex-wrap gap-2">
            <select
              aria-label="Event category"
              className="form-select w-auto"
              value={eventType}
              onChange={(e) => {
                setPage(0);
                setEventType(e.target.value);
              }}
            >
              <option value="">All Events</option>
              <option value="attendance_correction">Attendance Corrections</option>
              <option value="leave_decision">Leave Decisions</option>
            </select>
            <input
              type="search"
              aria-label="Search activity"
              className="form-control w-auto"
              placeholder="Search actor, learner, reason…"
              value={search}
              onChange={(e) => {
                setPage(0);
                setSearch(e.target.value);
              }}
            />
          </div>
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Category</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Affected Record</th>
                  <th>Reason / Remarks</th>
                </tr>
              </thead>
              <tbody>
                {activity.items.length === 0 ? (
                  <tr><td colSpan={6} className="text-center text-muted py-4">No matching activity events</td></tr>
                ) : (
                  activity.items.map((ev: any) => (
                    <tr key={ev.event_id}>
                      <td data-label="Timestamp" className="small text-muted">{ev.timestamp.slice(0, 16).replace("T", " ")}</td>
                      <td data-label="Category"><StatusBadge status={ev.category} /></td>
                      <td data-label="Actor" className="fw-semibold">{ev.actor}</td>
                      <td data-label="Action">{ev.action}</td>
                      <td data-label="Target">
                        <div>{ev.target}</div>
                        <div className="text-muted small">{ev.batch_name} · {ev.record_date}</div>
                      </td>
                      <td data-label="Reason" className="small">{ev.reason}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          <div className="card-footer d-flex justify-content-between align-items-center">
            <span className="text-muted small">Page {page + 1} of {Math.max(1, Math.ceil(activity.total / pageSize))} · {activity.total} event(s)</span>
            <div className="d-flex gap-2">
              <button type="button" className="btn btn-sm btn-outline-secondary" disabled={page === 0} onClick={() => setPage((p) => Math.max(0, p - 1))}>Prev</button>
              <button type="button" className="btn btn-sm btn-outline-secondary" disabled={!activity.has_more} onClick={() => setPage((p) => p + 1)}>Next</button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
