import { useEffect, useState } from "react";
import { IconDownload } from "@tabler/icons-react";
import { apiRequest, downloadFile } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { StatusBadge } from "../../components/StatusBadge";
import type { Batch, Learner } from "../../types";

export function ReportsPage() {
  const [reportType, setReportType] = useState<"daily" | "weekly" | "monthly" | "batch" | "individual">("monthly");
  const [batches, setBatches] = useState<Batch[]>([]);
  const [learners, setLearners] = useState<Learner[]>([]);

  const today = new Date();
  const [batchId, setBatchId] = useState("");
  const [reportDate, setReportDate] = useState(today.toISOString().slice(0, 10));
  const [weekStart, setWeekStart] = useState(
    new Date(today.getTime() - 6 * 86400000).toISOString().slice(0, 10)
  );
  const [month, setMonth] = useState(String(today.getMonth() + 1));
  const [year, setYear] = useState(String(today.getFullYear()));
  const [learnerId, setLearnerId] = useState("");

  const [reportData, setReportData] = useState<any>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<Batch[]>("/api/batches"),
      apiRequest<Learner[]>("/api/learners"),
    ]).then(([bs, ls]) => {
      setBatches(bs);
      setLearners(ls);
      if (bs[0]) setBatchId(String(bs[0].id));
      if (ls[0]) setLearnerId(String(ls[0].id));
    });
  }, []);

  const loadReport = async () => {
    if (reportType === "daily" && batchId) {
      const res = await apiRequest(`/api/reports/daily?batch_id=${batchId}&report_date=${reportDate}`);
      setReportData(res);
    } else if (reportType === "weekly") {
      const q = new URLSearchParams({ start_date: weekStart });
      if (batchId) q.set("batch_id", batchId);
      const res = await apiRequest(`/api/reports/weekly?${q.toString()}`);
      setReportData(res);
    } else if (reportType === "monthly" && batchId) {
      const res = await apiRequest(`/api/reports/monthly?batch_id=${batchId}&month=${month}&year=${year}`);
      setReportData(res);
    } else if (reportType === "batch") {
      const res = await apiRequest(`/api/reports/batch-summary?month=${month}&year=${year}`);
      setReportData(res);
    } else if (reportType === "individual" && learnerId) {
      const res = await apiRequest(`/api/reports/individual?learner_id=${learnerId}&month=${month}&year=${year}`);
      setReportData(res);
    }
  };

  useEffect(() => {
    loadReport();
  }, [reportType, batchId, reportDate, weekStart, month, year, learnerId]);

  const exportUrl = (fmt: "xlsx" | "csv") => {
    const q = new URLSearchParams({ report_type: reportType, format: fmt });
    if (batchId) q.set("batch_id", batchId);
    if (reportDate) q.set("report_date", reportDate);
    if (weekStart) q.set("start_date", weekStart);
    if (month) q.set("month", month);
    if (year) q.set("year", year);
    if (learnerId) q.set("learner_id", learnerId);
    downloadFile(`/api/reports/export?${q.toString()}`, `calibo_${reportType}_report.${fmt}`);
  };

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Reports & Analytics</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <button type="button" className="btn btn-outline-success" onClick={() => exportUrl("xlsx")}>
              <IconDownload size={16} className="me-1" /> Export Excel (.xlsx)
            </button>
            <button type="button" className="btn btn-outline-primary" onClick={() => exportUrl("csv")}>
              <IconDownload size={16} className="me-1" /> Export CSV
            </button>
          </div>
        </div>
      </div>

      <ul className="nav nav-tabs mb-3">
        {[
          { key: "daily", label: "Daily Report" },
          { key: "weekly", label: "Weekly Report" },
          { key: "monthly", label: "Monthly Report" },
          { key: "batch", label: "Batch-wise Summary" },
          { key: "individual", label: "Individual Learner" },
        ].map((t) => (
          <li className="nav-item" key={t.key}>
            <button
              type="button"
              className={`nav-link ${reportType === t.key ? "active" : ""}`}
              onClick={() => {
                setReportData(null);
                setReportType(t.key as any);
              }}
            >
              {t.label}
            </button>
          </li>
        ))}
      </ul>

      {/* Filters */}
      <div className="card mb-3">
        <div className="card-body d-flex flex-wrap gap-3 align-items-end">
          {(reportType === "daily" || reportType === "weekly" || reportType === "monthly") && (
            <div>
              <label className="form-label small mb-1">Batch</label>
              <select className="form-select" value={batchId} onChange={(e) => setBatchId(e.target.value)}>
                {reportType === "weekly" && <option value="">All Accessible Batches</option>}
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>{b.batch_name}</option>
                ))}
              </select>
            </div>
          )}

          {reportType === "daily" && (
            <div>
              <label className="form-label small mb-1">Date</label>
              <input type="date" className="form-control" value={reportDate} onChange={(e) => setReportDate(e.target.value)} />
            </div>
          )}

          {reportType === "weekly" && (
            <div>
              <label className="form-label small mb-1">Week Start Date</label>
              <input type="date" className="form-control" value={weekStart} onChange={(e) => setWeekStart(e.target.value)} />
            </div>
          )}

          {(reportType === "monthly" || reportType === "batch" || reportType === "individual") && (
            <>
              <div>
                <label className="form-label small mb-1">Month</label>
                <select className="form-select" value={month} onChange={(e) => setMonth(e.target.value)}>
                  {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                    <option key={m} value={m}>Month {m}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="form-label small mb-1">Year</label>
                <input type="number" className="form-control" value={year} onChange={(e) => setYear(e.target.value)} />
              </div>
            </>
          )}

          {reportType === "individual" && (
            <div>
              <label className="form-label small mb-1">Learner</label>
              <select className="form-select" value={learnerId} onChange={(e) => setLearnerId(e.target.value)}>
                {learners.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.learner_code} — {l.full_name}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      </div>

      {/* Report Views */}
      {reportType === "daily" && reportData && (
        <div className="card">
          <div className="card-header d-flex justify-content-between">
            <h3 className="card-title m-0">{reportData.batch_name} — {reportData.report_date}</h3>
            <div className="d-flex gap-2">
              <span className="badge bg-green-lt text-green">Present: {reportData.counts?.Present || 0}</span>
              <span className="badge bg-yellow-lt text-yellow">Late: {reportData.counts?.Late || 0}</span>
              <span className="badge bg-red-lt text-red">Absent: {reportData.counts?.Absent || 0}</span>
              <span className="badge bg-blue-lt text-blue">On Leave: {reportData.counts?.["On Leave"] || 0}</span>
            </div>
          </div>
          <div className="table-responsive">
            <table className="table table-vcenter card-table">
              <thead>
                <tr><th>Learner ID</th><th>Name</th><th>Status</th><th>Remarks</th></tr>
              </thead>
              <tbody>
                {(reportData.rows || []).map((r: any) => (
                  <tr key={r.learner_id}>
                    <td>{r.learner_code}</td>
                    <td className="fw-semibold">{r.full_name}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td className="small text-muted">{r.remarks || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {reportType === "weekly" && reportData && (
        <>
          {reportData.daily_breakdown?.length > 0 && (
            <div className="card mb-3">
              <div className="card-header">
                <h3 className="card-title">Weekly Trend ({reportData.start_date} to {reportData.end_date})</h3>
              </div>
              <div className="card-body">
                <ApexChart
                  type="bar"
                  height={240}
                  options={{
                    chart: { stacked: true },
                    xaxis: { categories: reportData.daily_breakdown.map((d: any) => d.date) },
                    colors: ["#2fb344", "#f59f00", "#d63939", "#206bc4"],
                  }}
                  series={[
                    { name: "Present", data: reportData.daily_breakdown.map((d: any) => d.present) },
                    { name: "Late", data: reportData.daily_breakdown.map((d: any) => d.late) },
                    { name: "Absent", data: reportData.daily_breakdown.map((d: any) => d.absent) },
                    { name: "On Leave", data: reportData.daily_breakdown.map((d: any) => d.on_leave) },
                  ]}
                />
              </div>
            </div>
          )}
          <div className="card">
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
                <thead>
                  <tr>
                    <th>ID</th><th>Learner</th><th>Batch</th><th>Present</th><th>Late</th><th>Absent</th><th>Leave</th><th>Attendance %</th>
                  </tr>
                </thead>
                <tbody>
                  {(reportData.rows || []).map((r: any) => (
                    <tr key={r.learner_id}>
                      <td>{r.learner_code}</td>
                      <td className="fw-semibold">{r.full_name}</td>
                      <td>{r.batch_name}</td>
                      <td>{r.present_days}</td>
                      <td>{r.late_days}</td>
                      <td>{r.absent_days}</td>
                      <td>{r.approved_leave_days}</td>
                      <td className="fw-bold">{r.attendance_percentage}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {reportType === "monthly" && reportData && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{reportData.batch_name} — Month {reportData.month}/{reportData.year}</h3>
          </div>
          <div className="table-responsive">
            <table className="table table-vcenter card-table">
              <thead>
                <tr>
                  <th>Learner ID</th><th>Name</th><th>Working Days</th><th>Countable</th><th>Present</th><th>Late</th><th>Absent</th><th>Approved Leave</th><th>Attendance %</th>
                </tr>
              </thead>
              <tbody>
                {(reportData.rows || []).map((r: any) => (
                  <tr key={r.learner_id}>
                    <td>{r.learner_code}</td>
                    <td className="fw-semibold">{r.full_name}</td>
                    <td>{r.total_working_days}</td>
                    <td>{r.countable_working_days}</td>
                    <td>{r.present_days}</td>
                    <td>{r.late_days}</td>
                    <td>{r.absent_days}</td>
                    <td>{r.approved_leave_days}</td>
                    <td>
                      <span className={`badge ${r.attendance_percentage >= 75 ? "bg-green-lt text-green" : "bg-red-lt text-red"}`}>
                        {r.attendance_percentage}%
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {reportType === "batch" && reportData && (
        <div className="card">
          <div className="table-responsive">
            <table className="table table-vcenter card-table">
              <thead>
                <tr>
                  <th>Batch Code</th><th>Batch Name</th><th>Course</th><th>Learners</th><th>Present/Late</th><th>Absent</th><th>On Leave</th><th>Avg Attendance %</th>
                </tr>
              </thead>
              <tbody>
                {(reportData.rows || []).map((r: any) => (
                  <tr key={r.batch_id}>
                    <td>{r.batch_code}</td>
                    <td className="fw-semibold">{r.batch_name}</td>
                    <td>{r.course_name}</td>
                    <td>{r.total_learners}</td>
                    <td>{r.total_present}</td>
                    <td>{r.total_absent}</td>
                    <td>{r.total_on_leave}</td>
                    <td className="fw-bold">{r.average_attendance_percentage}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {reportType === "individual" && reportData?.learner && (
        <div className="row row-cards">
          <div className="col-md-4">
            <div className="card">
              <div className="card-header"><h3 className="card-title">{reportData.learner.full_name}</h3></div>
              <div className="card-body">
                <div className="mb-2"><strong>ID:</strong> {reportData.learner.learner_code}</div>
                <div className="mb-2"><strong>Batch:</strong> {reportData.learner.batch_name}</div>
                <div className="mb-2"><strong>Course:</strong> {reportData.learner.course_name}</div>
                <hr />
                <div className="h1 text-primary mb-1">{reportData.summary.attendance_percentage}%</div>
                <div className="text-muted small">
                  Present: {reportData.summary.present_days} • Late: {reportData.summary.late_days} • Absent: {reportData.summary.absent_days} • Leave: {reportData.summary.approved_leave_days}
                </div>
              </div>
            </div>
          </div>
          <div className="col-md-8">
            <div className="card mb-3">
              <div className="card-header"><h3 className="card-title">Attendance History</h3></div>
              <div className="table-responsive" style={{ maxHeight: 280 }}>
                <table className="table table-vcenter card-table">
                  <thead><tr><th>Date</th><th>Status</th><th>Remarks</th></tr></thead>
                  <tbody>
                    {reportData.attendance_history.map((h: any, i: number) => (
                      <tr key={i}>
                        <td>{h.date}</td>
                        <td><StatusBadge status={h.status} /></td>
                        <td className="small text-muted">{h.remarks || "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="card">
              <div className="card-header"><h3 className="card-title">Leave Application History</h3></div>
              <div className="table-responsive">
                <table className="table table-vcenter card-table">
                  <thead><tr><th>Dates</th><th>Type</th><th>Reason</th><th>Status</th></tr></thead>
                  <tbody>
                    {reportData.leave_history.map((lv: any) => (
                      <tr key={lv.id}>
                        <td className="small">{lv.from_date} → {lv.to_date}</td>
                        <td>{lv.leave_type}</td>
                        <td className="small">{lv.reason}</td>
                        <td><StatusBadge status={lv.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
