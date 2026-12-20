import {
  IconAlertTriangle,
  IconCalendarStats,
  IconChartBar,
  IconClock,
  IconExternalLink,
  IconInfoCircle,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { AttendanceHeatmap } from "../../components/AttendanceHeatmap";
import { AttendanceRate } from "../../components/AttendanceRate";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading } from "../../components/Workspace";
import { useAuth } from "../../context/AuthContext";
import type { Batch } from "../../types";

type TabKey = "risk" | "batches" | "punctuality" | "heatmap";

export function IntelligencePage() {
  const { user } = useAuth();
  const base = user?.role === "admin" ? "/admin" : "/trainer";
  const [tab, setTab] = useState<TabKey>("risk");
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [days, setDays] = useState(60);
  const [riskData, setRiskData] = useState<any>(null);
  const [batchData, setBatchData] = useState<any>(null);
  const [punctData, setPunctData] = useState<any>(null);
  const [heatmapData, setHeatmapData] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches").then(setBatches).catch(() => undefined);
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const q = batchId ? `&batch_id=${batchId}` : "";
    const load = async () => {
      try {
        if (tab === "risk") {
          const res = await apiRequest(`/api/intelligence/risk-review?${q.replace(/^&/, "")}`);
          if (active) setRiskData(res);
        } else if (tab === "batches") {
          const res = await apiRequest(`/api/intelligence/batch-comparison`);
          if (active) setBatchData(res);
        } else if (tab === "punctuality") {
          const res = await apiRequest(`/api/intelligence/punctuality?${q.replace(/^&/, "")}`);
          if (active) setPunctData(res);
        } else {
          const res = await apiRequest(`/api/intelligence/heatmap?days=${days}${q}`);
          if (active) setHeatmapData(res);
        }
      } catch (e: any) {
        if (active) setError(e.message);
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [tab, batchId, days]);

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">Attendance Intelligence 2.0</div>
            <h1 className="page-title">Academy Insights & Review</h1>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            {tab !== "batches" && (
              <select
                aria-label="Filter by batch"
                className="form-select w-auto"
                value={batchId}
                onChange={(e) => setBatchId(e.target.value)}
              >
                <option value="">All Authorized Batches</option>
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.batch_name}
                  </option>
                ))}
              </select>
            )}
            {tab === "heatmap" && (
              <select
                aria-label="Heatmap range"
                className="form-select w-auto"
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
              >
                <option value={30}>Last 30 days</option>
                <option value={60}>Last 60 days</option>
                <option value={90}>Last 90 days</option>
              </select>
            )}
          </div>
        </div>
      </div>

      <ul className="nav nav-tabs mb-3" role="tablist">
        {[
          { key: "risk" as TabKey, label: "Attention Review", icon: <IconAlertTriangle size={16} /> },
          { key: "batches" as TabKey, label: "Batch Comparison", icon: <IconChartBar size={16} /> },
          { key: "punctuality" as TabKey, label: "Punctuality Insights", icon: <IconClock size={16} /> },
          { key: "heatmap" as TabKey, label: "Attendance Heatmap", icon: <IconCalendarStats size={16} /> },
        ].map((item) => (
          <li className="nav-item" key={item.key} role="presentation">
            <button
              type="button"
              role="tab"
              aria-selected={tab === item.key}
              className={`nav-link d-flex align-items-center gap-1 ${tab === item.key ? "active" : ""}`}
              onClick={() => setTab(item.key)}
            >
              {item.icon}
              {item.label}
            </button>
          </li>
        ))}
      </ul>

      {error ? (
        <Failure message={error} />
      ) : loading ? (
        <Loading />
      ) : tab === "risk" && riskData ? (
        <>
          <div className="alert alert-info d-flex align-items-start gap-2 mb-3">
            <IconInfoCircle size={18} className="flex-shrink-0 mt-1" />
            <span className="small">{riskData.policy_notice}</span>
          </div>

          <div className="row row-cards mb-3">
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Learners Evaluated</div>
                  <div className="h2 m-0">{riskData.overview.total_learners_evaluated}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Flagged for Review</div>
                  <div className="h2 m-0 text-yellow">{riskData.overview.flagged_count}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Higher Priority Signals</div>
                  <div className="h2 m-0 text-red">{riskData.overview.high_priority_count}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Data Completeness</div>
                  <div className="h2 m-0 text-primary">
                    {riskData.overview.data_completeness_percentage == null
                      ? "N/A"
                      : `${riskData.overview.data_completeness_percentage}%`}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Learners Requiring Attendance Review</h2>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Learner</th>
                    <th>Batch</th>
                    <th>Priority</th>
                    <th>Rate</th>
                    <th>Counts (P/L/A/OL)</th>
                    <th>Why Flagged (Explainable Rule)</th>
                    <th className="w-1">360°</th>
                  </tr>
                </thead>
                <tbody>
                  {riskData.learners.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="text-center text-muted py-4">
                        No learners match the current advisory review indicators in this period.
                      </td>
                    </tr>
                  ) : (
                    riskData.learners.map((r: any) => (
                      <tr key={`${r.learner_id}-${r.batch_id}`}>
                        <td data-label="Learner">
                          <div className="fw-semibold">{r.full_name}</div>
                          <div className="text-muted small font-monospace">{r.learner_code}</div>
                        </td>
                        <td data-label="Batch">{r.batch_name}</td>
                        <td data-label="Priority">
                          <span
                            className={`badge ${
                              r.severity === "high"
                                ? "bg-red-lt text-red"
                                : r.severity === "medium"
                                  ? "bg-yellow-lt text-yellow"
                                  : "bg-secondary-lt text-secondary"
                            }`}
                          >
                            {r.severity}
                          </span>
                        </td>
                        <td data-label="Rate">
                          <AttendanceRate value={{ ...r, period: riskData.period, unresolved_days: r.missing_days, pending_days: 0, half_days: 0, review_days: 0 }} />
                        </td>
                        <td data-label="Counts" className="small">
                          {r.present_days} / {r.late_days} / {r.absent_days} / {r.approved_leave_days}
                        </td>
                        <td data-label="Why Flagged">
                          <ul className="mb-0 ps-3 small">
                            {r.reasons.map((reason: string, i: number) => (
                              <li key={i}>{reason}</li>
                            ))}
                          </ul>
                        </td>
                        <td data-label="360°">
                          <Link
                            to={`${base}/learners/${r.learner_id}`}
                            className="btn btn-sm btn-outline-primary"
                            aria-label={`Open Learner 360 profile for ${r.full_name}`}
                          >
                            <IconExternalLink size={15} />
                          </Link>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : tab === "batches" && batchData ? (
        <>
          <div className="alert alert-info d-flex align-items-start gap-2 mb-3">
            <IconInfoCircle size={18} className="flex-shrink-0 mt-1" />
            <span className="small">{batchData.policy_notice}</span>
          </div>
          <div className="row row-cards mb-3">
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header">
                  <h2 className="card-title">Batch Attendance Rate vs Completeness</h2>
                </div>
                <div className="card-body">
                  <ApexChart
                    type="bar"
                    height={Math.max(260, batchData.batches.length * 52 + 60)}
                    options={{
                      xaxis: { categories: batchData.batches.map((b: any) => b.batch_name), max: 100 },
                      colors: ["#4f46e5", "#06b6d4"],
                      plotOptions: { bar: { horizontal: false, borderRadius: 6, columnWidth: "48%" } },
                      dataLabels: { enabled: false },
                    }}
                    series={[
                      { name: "Attendance % (Provisional)", data: batchData.batches.map((b: any) => b.attendance_percentage) },
                      { name: "Recording Completeness %", data: batchData.batches.map((b: any) => b.completeness_percentage) },
                    ]}
                  />
                </div>
              </div>
            </div>
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header">
                  <h2 className="card-title">Batch Outcome Distribution</h2>
                </div>
                <div className="card-body">
                  <ApexChart
                    type="bar"
                    height={Math.max(260, batchData.batches.length * 52 + 60)}
                    options={{
                      chart: { stacked: true },
                      xaxis: { categories: batchData.batches.map((b: any) => b.batch_name) },
                      colors: ["#10b981", "#f59e0b", "#ef4444", "#3b82f6"],
                      dataLabels: { enabled: false },
                    }}
                    series={[
                      { name: "Present", data: batchData.batches.map((b: any) => b.present_days) },
                      { name: "Late", data: batchData.batches.map((b: any) => b.late_days) },
                      { name: "Absent", data: batchData.batches.map((b: any) => b.absent_days) },
                      { name: "Approved Leave", data: batchData.batches.map((b: any) => b.approved_leave_days) },
                    ]}
                  />
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Consistent-Period Batch Summary ({batchData.period.start} to {batchData.period.elapsed_through || batchData.period.end})</h2>
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Learners</th>
                    <th>Attendance %</th>
                    <th>Completeness</th>
                    <th>P / L / A / OL</th>
                    <th>Attention Count</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batchData.batches.map((b: any) => (
                    <tr key={b.batch_id}>
                      <td data-label="Batch">
                        <div className="fw-semibold">{b.batch_name}</div>
                        <div className="text-muted small">{b.course_name}</div>
                      </td>
                      <td data-label="Learners">{b.learner_count}</td>
                      <td data-label="Attendance %"><AttendanceRate value={b} /></td>
                      <td data-label="Completeness">
                        {b.completeness_percentage == null ? "N/A" : `${b.completeness_percentage}%`}
                      </td>
                      <td data-label="P/L/A/OL" className="small">
                        {b.present_days} / {b.late_days} / {b.absent_days} / {b.approved_leave_days}
                      </td>
                      <td data-label="Attention">
                        <span className={b.learners_needing_attention ? "badge bg-yellow-lt text-yellow" : "text-muted small"}>
                          {b.learners_needing_attention}
                        </span>
                      </td>
                      <td data-label="Status"><StatusBadge status={b.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : tab === "punctuality" && punctData ? (
        <>
          <div className="alert alert-info d-flex align-items-start gap-2 mb-3">
            <IconInfoCircle size={18} className="flex-shrink-0 mt-1" />
            <span className="small">{punctData.policy_notice}</span>
          </div>
          <div className="row row-cards mb-3">
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">On-Time (Present)</div>
                  <div className="h2 m-0 text-green">{punctData.overview.total_present}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Late Arrivals</div>
                  <div className="h2 m-0 text-yellow">{punctData.overview.total_late}</div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">On-Time Rate</div>
                  <div className="h2 m-0 text-primary">
                    {punctData.overview.on_time_rate == null ? "N/A" : `${punctData.overview.on_time_rate}%`}
                  </div>
                </div>
              </div>
            </div>
            <div className="col-6 col-lg-3">
              <div className="card card-sm">
                <div className="card-body">
                  <div className="text-muted small">Period Change</div>
                  <div className={`h2 m-0 ${(punctData.overview.improvement_pp ?? 0) >= 0 ? "text-green" : "text-red"}`}>
                    {punctData.overview.improvement_pp == null
                      ? "N/A"
                      : `${punctData.overview.improvement_pp >= 0 ? "+" : ""}${punctData.overview.improvement_pp} pp`}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="row row-cards">
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header">
                  <h2 className="card-title">Monthly Punctuality Trend</h2>
                </div>
                <div className="card-body">
                  <ApexChart
                    type="line"
                    height={260}
                    options={{
                      xaxis: { categories: punctData.monthly_trends.map((m: any) => m.label) },
                      yaxis: { min: 0, max: 100 },
                      colors: ["#10b981"],
                      stroke: { width: 3, curve: "smooth" },
                    }}
                    series={[{ name: "On-Time Rate %", data: punctData.monthly_trends.map((m: any) => m.on_time_rate) }]}
                  />
                </div>
              </div>
            </div>
            <div className="col-lg-6">
              <div className="card h-100">
                <div className="card-header">
                  <h2 className="card-title">Repeated Late Indicators (Advisory)</h2>
                </div>
                <div className="table-responsive">
                  <table className="table adaptive table-vcenter card-table">
                    <thead>
                      <tr>
                        <th>Learner</th>
                        <th>Batch</th>
                        <th>Late</th>
                        <th>On-Time %</th>
                        <th className="w-1">360°</th>
                      </tr>
                    </thead>
                    <tbody>
                      {punctData.repeated_late.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="text-center text-muted py-4">
                            No repeated late arrivals recorded in this period.
                          </td>
                        </tr>
                      ) : (
                        punctData.repeated_late.slice(0, 20).map((r: any) => (
                          <tr key={`${r.learner_id}-${r.batch_id}`}>
                            <td data-label="Learner">
                              <div className="fw-semibold">{r.full_name}</div>
                              <div className="text-muted small font-monospace">{r.learner_code}</div>
                            </td>
                            <td data-label="Batch">{r.batch_name}</td>
                            <td data-label="Late"><span className="badge bg-yellow-lt text-yellow">{r.late_days}</span></td>
                            <td data-label="On-Time %">{r.on_time_rate == null ? "N/A" : `${r.on_time_rate}%`}</td>
                            <td data-label="360°">
                              <Link aria-label={`Open Learner 360 profile for ${r.full_name}`} to={`${base}/learners/${r.learner_id}`} className="btn btn-sm btn-outline-primary">
                                <IconExternalLink size={15} />
                              </Link>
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
      ) : tab === "heatmap" && heatmapData ? (
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              Interactive Attendance Heatmap · {heatmapData.scope === "batch" ? "Selected Batch" : "Academy"}
            </h2>
          </div>
          <div className="card-body">
            <AttendanceHeatmap
              days={heatmapData.days}
              legend={heatmapData.legend}
              title={`Heatmap (${heatmapData.period.start} to ${heatmapData.period.end})`}
            />
          </div>
        </div>
      ) : null}
    </>
  );
}

