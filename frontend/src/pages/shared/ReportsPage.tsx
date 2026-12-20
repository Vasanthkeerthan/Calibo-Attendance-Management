import { AttendanceRate, CalculationNote } from "../../components/AttendanceRate";
import { IconDownload, IconPrinter } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { apiRequest, downloadFile } from "../../api/client";
import { flushSync } from "react-dom";
import { CaliboLogo } from "../../components/CaliboLogo";
import { ApexChart } from "../../components/ApexChart";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Failure, Loading, localDate, reportError } from "../../components/Workspace";
import type { Batch, Learner } from "../../types";

export function ReportsPage() {
  const [reportType, setReportType] = useState<"daily" | "weekly" | "monthly" | "batch" | "individual">(
    "monthly",
  );
  const [batches, setBatches] = useState<Batch[]>([]);
  const [learners, setLearners] = useState<Learner[]>([]);

  const today = new Date();
  const [batchId, setBatchId] = useState("");
  const [reportDate, setReportDate] = useState(localDate(today));
  const [weekStart, setWeekStart] = useState(
    localDate(new Date(today.getFullYear(), today.getMonth(), today.getDate() - 6)),
  );
  const [month, setMonth] = useState(String(today.getMonth() + 1));
  const [year, setYear] = useState(String(today.getFullYear()));
  const [learnerId, setLearnerId] = useState("");

  const [reportData, setReportData] = useState<any>(null);

  const [error, fail] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    apiRequest<Batch[]>("/api/batches")
      .then((bs) => {
        if (active) {
          setBatches(bs);
          if (bs.length) setBatchId((id) => id || String(bs[0].id));
        }
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [attempt]);
  useEffect(() => {
    if (reportType !== "individual" || learners.length) return;
    let active = true;
    apiRequest<Learner[]>("/api/learners")
      .then((ls) => {
        if (active) {
          setLearners(ls);
          if (ls.length) setLearnerId(String(ls[0].id));
        }
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [reportType, attempt, learners.length]);
  useEffect(() => {
    let active = true;
    setReportData(null);
    fail("");
    setBusy(true);
    const loadReport = async () => {
      if (reportType === "daily" && batchId) {
        const res = await apiRequest(`/api/reports/daily?batch_id=${batchId}&report_date=${reportDate}`);
        if (active) setReportData(res);
      } else if (reportType === "weekly") {
        const q = new URLSearchParams({ start_date: weekStart });
        if (batchId) q.set("batch_id", batchId);
        const res = await apiRequest(`/api/reports/weekly?${q.toString()}`);
        if (active) setReportData(res);
      } else if (reportType === "monthly" && batchId) {
        const res = await apiRequest(`/api/reports/monthly?batch_id=${batchId}&month=${month}&year=${year}`);
        if (active) setReportData(res);
      } else if (reportType === "batch") {
        const res = await apiRequest(`/api/reports/batch-summary?month=${month}&year=${year}`);
        if (active) setReportData(res);
      } else if (reportType === "individual" && learnerId) {
        const res = await apiRequest(
          `/api/reports/individual?learner_id=${learnerId}&month=${month}&year=${year}`,
        );
        if (active) setReportData(res);
      }
    };
    loadReport()
      .catch((e) => {
        if (active) fail(e.message);
      })
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, [attempt, reportType, batchId, reportDate, weekStart, month, year, learnerId]);

  const list = useRecords<any>(reportData?.rows ?? [], "report rows", (r) =>
    [r.learner_name, r.full_name, r.learner_code, r.batch_name, r.batch_code, r.status].join(" "),
  );
  // Browser print must include all filtered rows, even from a later page.
  const [printing, setPrinting] = useState(false);
  useEffect(() => {
    const start = () => flushSync(() => setPrinting(true));
    const end = () => setPrinting(false);
    window.addEventListener("beforeprint", start);
    window.addEventListener("afterprint", end);
    return () => {
      window.removeEventListener("beforeprint", start);
      window.removeEventListener("afterprint", end);
    };
  }, []);
  const rows = printing ? list.matches : list.rows;
  const exportUrl = (fmt: "xlsx" | "csv") => {
    const q = new URLSearchParams({ report_type: reportType, format: fmt });
    if (batchId && ["daily", "monthly", "weekly"].includes(reportType)) q.set("batch_id", batchId);
    if (list.query && reportType !== "individual") q.set("search", list.query);
    if (reportDate) q.set("report_date", reportDate);
    if (weekStart) q.set("start_date", weekStart);
    if (month) q.set("month", month);
    if (year) q.set("year", year);
    if (learnerId) q.set("learner_id", learnerId);
    downloadFile(`/api/reports/export?${q.toString()}`, `calibo_${reportType}_report.${fmt}`).catch(
      reportError,
    );
  };

  return (
    <>
      <header className="report-brand">
        <CaliboLogo variant="print" size={48} />
        <h1>
          {
            {
              daily: "Daily attendance",
              weekly: "Weekly attendance",
              monthly: "Monthly attendance",
              batch: "Batch summary",
              individual: "Individual attendance",
            }[reportType]
          }
        </h1>
        <p>
          {reportType === "daily" ? reportDate : reportType === "weekly" ? `Week starting ${weekStart}` : `${year}-${month.padStart(2, "0")}`}
          {["daily", "weekly", "monthly"].includes(reportType) && batchId && ` · ${batches.find(b => String(b.id) === batchId)?.batch_name ?? ""}`}
        </p>
        {reportType !== "individual" && list.query && <p>Filtered by “{list.query}”</p>}
      </header>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Reports & Analytics</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <button
              type="button"
              className="btn btn-outline-secondary"
              disabled={!reportData}
              onClick={() => window.print()}
            >
              <IconPrinter size={16} className="me-1" /> Print / Save PDF
            </button>
            <button
              type="button"
              className="btn btn-outline-success"
              disabled={!reportData}
              onClick={() => exportUrl("xlsx")}
            >
              <IconDownload size={16} className="me-1" /> Export Excel (.xlsx)
            </button>
            <button
              type="button"
              className="btn btn-outline-primary"
              disabled={!reportData}
              onClick={() => exportUrl("csv")}
            >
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
                if (reportType === t.key) return;
                if (!batchId && batches[0]) setBatchId(String(batches[0].id));
                setReportType(t.key as any);
              }}
            >
              {t.label}
            </button>
          </li>
        ))}
      </ul>

      {/* Filters */}
      <div className="card mb-3 report-filters">
        <div className="card-body d-flex flex-wrap gap-3 align-items-end">
          {(reportType === "daily" || reportType === "weekly" || reportType === "monthly") && (
            <div>
              <label htmlFor="ReportsPage-0" className="form-label small mb-1">
                Batch
              </label>
              <select
                id="ReportsPage-0"
                className="form-select"
                value={batchId}
                onChange={(e) => setBatchId(e.target.value)}
              >
                {reportType === "weekly" && <option value="">All Accessible Batches</option>}
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.batch_name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {reportType === "daily" && (
            <div>
              <label htmlFor="ReportsPage-1" className="form-label small mb-1">
                Date
              </label>
              <input
                id="ReportsPage-1"
                type="date"
                className="form-control"
                value={reportDate}
                onChange={(e) => setReportDate(e.target.value)}
              />
            </div>
          )}

          {reportType === "weekly" && (
            <div>
              <label htmlFor="ReportsPage-2" className="form-label small mb-1">
                Week Start Date
              </label>
              <input
                id="ReportsPage-2"
                type="date"
                className="form-control"
                value={weekStart}
                onChange={(e) => setWeekStart(e.target.value)}
              />
            </div>
          )}

          {(reportType === "monthly" || reportType === "batch" || reportType === "individual") && (
            <>
              <div>
                <label htmlFor="ReportsPage-3" className="form-label small mb-1">
                  Month
                </label>
                <select
                  id="ReportsPage-3"
                  className="form-select"
                  value={month}
                  onChange={(e) => setMonth(e.target.value)}
                >
                  {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                    <option key={m} value={m}>
                      Month {m}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="ReportsPage-4" className="form-label small mb-1">
                  Year
                </label>
                <input
                  id="ReportsPage-4"
                  type="number"
                  className="form-control"
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                />
              </div>
            </>
          )}

          {reportType === "individual" && (
            <div>
              <label htmlFor="ReportsPage-5" className="form-label small mb-1">
                Learner
              </label>
              <select
                id="ReportsPage-5"
                className="form-select"
                value={learnerId}
                onChange={(e) => setLearnerId(e.target.value)}
              >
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
      {error && <Failure message={error} retry={() => retry(attempt + 1)} />}
      {busy && <Loading />}
      {reportData?.rows && (
        <div className="card mb-3">
          {list.controls}
          <small className="px-3 pb-2 text-muted">
            Search applies to this view. Downloads include the full selected report.
          </small>
        </div>
      )}
      {reportData?.summary && (
        <p className="text-muted">
          <CalculationNote value={reportData.summary} />
          {reportType !== "individual" && " · Full selection, weighted by countable learner-days."}
        </p>
      )}
      {reportType === "daily" && reportData && (
        <div className="card">
          <div className="card-header d-flex justify-content-between">
            <h3 className="card-title m-0">
              {reportData.batch_name} — {reportData.report_date}
            </h3>
            <div className="d-flex gap-2">
              <span className="badge bg-green-lt text-green">Present: {reportData.counts?.Present || 0}</span>
              <span className="badge bg-yellow-lt text-yellow">Late: {reportData.counts?.Late || 0}</span>
              <span className="badge bg-red-lt text-red">Absent: {reportData.counts?.Absent || 0}</span>
              <span className="badge bg-blue-lt text-blue">
                On Leave: {reportData.counts?.["On Leave"] || 0}
              </span>
            </div>
          </div>
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Learner ID</th>
                  <th>Name</th>
                  <th>Status</th>
                  <th>Remarks</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r: any) => (
                  <tr key={r.learner_id + "/" + r.batch_id}>
                    <td data-label="Learner ID">{r.learner_code}</td>
                    <td data-label="Name" className="fw-semibold">
                      {r.full_name}
                    </td>
                    <td data-label="Status">
                      <StatusBadge status={r.status} />
                    </td>
                    <td data-label="Remarks" className="small text-muted">
                      {r.remarks || "-"}
                    </td>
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
                <h3 className="card-title">
                  Weekly Trend ({reportData.start_date} to {reportData.end_date})
                </h3>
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
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Learner</th>
                    <th>Batch</th>
                    <th>Present</th>
                    <th>Late</th>
                    <th>Absent</th>
                    <th>Leave</th>
                    <th>Attendance %</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: any) => (
                    <tr key={r.learner_id + "/" + r.batch_id}>
                      <td data-label="ID">{r.learner_code}</td>
                      <td data-label="Learner" className="fw-semibold">
                        {r.full_name}
                      </td>
                      <td data-label="Batch">{r.batch_name}</td>
                      <td data-label="Present">{r.present_days}</td>
                      <td data-label="Late">{r.late_days}</td>
                      <td data-label="Absent">{r.absent_days}</td>
                      <td data-label="Leave">{r.approved_leave_days}</td>
                      <td data-label="Attendance %" className="fw-bold">
                        <AttendanceRate value={r} />
                      </td>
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
            <h3 className="card-title">
              {reportData.batch_name} — Month {reportData.month}/{reportData.year}
            </h3>
          </div>
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Learner ID</th>
                  <th>Name</th>
                  <th>Working Days</th>
                  <th>Countable</th>
                  <th>Present</th>
                  <th>Late</th>
                  <th>Absent</th>
                  <th>Approved Leave</th>
                  <th>Attendance %</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r: any) => (
                  <tr key={r.learner_id + "/" + r.batch_id}>
                    <td data-label="Learner ID">{r.learner_code}</td>
                    <td data-label="Name" className="fw-semibold">
                      {r.full_name}
                    </td>
                    <td data-label="Working Days">{r.total_working_days}</td>
                    <td data-label="Countable">{r.countable_working_days ?? "N/A"}</td>
                    <td data-label="Present">{r.present_days}</td>
                    <td data-label="Late">{r.late_days}</td>
                    <td data-label="Absent">{r.absent_days}</td>
                    <td data-label="Approved Leave">{r.approved_leave_days}</td>
                    <td data-label="Attendance %">
                      <span
                        className="fw-bold"
                      >
                        <AttendanceRate value={r} />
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
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Batch Code</th>
                  <th>Batch Name</th>
                  <th>Course</th>
                  <th>Learners</th>
                  <th>Present/Late</th>
                  <th>Absent</th>
                  <th>On Leave</th>
                  <th>Weighted attendance %</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r: any) => (
                  <tr key={r.batch_id}>
                    <td data-label="Batch Code">{r.batch_code}</td>
                    <td data-label="Batch Name" className="fw-semibold">
                      {r.batch_name}
                    </td>
                    <td data-label="Course">{r.course_name}</td>
                    <td data-label="Learners">{r.total_learners}</td>
                    <td data-label="Present/Late">{r.total_present}</td>
                    <td data-label="Absent">{r.total_absent}</td>
                    <td data-label="On Leave">{r.total_on_leave}</td>
                    <td data-label="Weighted attendance %" className="fw-bold">
                      <AttendanceRate value={r} />
                    </td>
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
              <div className="card-header">
                <h3 className="card-title">{reportData.learner.full_name}</h3>
              </div>
              <div className="card-body">
                <div className="mb-2">
                  <strong>ID:</strong> {reportData.learner.learner_code}
                </div>
                <div className="mb-2">
                  <strong>Current batch:</strong> {reportData.learner.batch_name}
                </div>
                <div className="mb-2">
                  <strong>Course:</strong> {reportData.learner.course_name}
                </div>
                <hr />
                <div className="h1 text-primary mb-1"><AttendanceRate value={reportData.summary} /></div>
                <div className="text-muted small">
                  Present: {reportData.summary.present_days} • Late: {reportData.summary.late_days} • Absent:{" "}
                  {reportData.summary.absent_days} • Leave: {reportData.summary.approved_leave_days}
                </div>
              </div>
            </div>
          </div>
          <div className="col-md-8">
            <div className="card mb-3">
              <div className="card-header">
                <h3 className="card-title">Attendance History</h3>
              </div>
              <div className="table-responsive" style={{ maxHeight: 280 }}>
                <table className="table adaptive table-vcenter card-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Status</th>
                      <th>Remarks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reportData.attendance_history.map((h: any, i: number) => (
                      <tr key={i}>
                        <td data-label="Date">{h.date} · {h.batch_name}</td>
                        <td data-label="Status">
                          <StatusBadge status={h.status} />
                        </td>
                        <td data-label="Remarks" className="small text-muted">
                          {h.remarks || "-"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Leave Application History</h3>
              </div>
              <div className="table-responsive">
                <table className="table adaptive table-vcenter card-table">
                  <thead>
                    <tr>
                      <th>Dates</th>
                      <th>Type</th>
                      <th>Reason</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reportData.leave_history.map((lv: any) => (
                      <tr key={lv.id}>
                        <td data-label="Dates" className="small">
                          {lv.from_date} → {lv.to_date}
                        </td>
                        <td data-label="Type">{lv.leave_type}</td>
                        <td data-label="Reason" className="small">
                          {lv.reason}
                        </td>
                        <td data-label="Status">
                          <StatusBadge status={lv.status} />
                        </td>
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
