import { IconDownload, IconEdit, IconUpload } from "@tabler/icons-react";
import React, { useEffect, useRef, useState } from "react";
import { apiRequest, downloadFile } from "../../api/client";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, localDate, notify, reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function AdminAttendancePage() {
  const [tab, setTab] = useState<"records" | "mark" | "audit">("records");
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [filterDate, setFilterDate] = useState("");
  const [filterMonth, setFilterMonth] = useState("");
  const [filterYear, setFilterYear] = useState(String(new Date().getFullYear()));
  const [filterStatus, setFilterStatus] = useState("");
  const [history, setHistory] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);

  // Manual marking state
  const [markBatchId, setMarkBatchId] = useState("");
  const [markDate, setMarkDate] = useState(localDate());
  const [sheet, setSheet] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  // Correction modal
  const [corrTarget, setCorrTarget] = useState<any>(null);
  const [corrStatus, setCorrStatus] = useState("Present");
  const [corrReason, setCorrReason] = useState("");

  // Import modal
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<any>(null);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches")
      .then((bs) => {
        setBatches(bs);
        if (bs[0]) setMarkBatchId((current) => current || String(bs[0].id));
      })
      .catch(reportError);
  }, []);

  const loadHistoryId = useRef(0);
  const loadHistory = async () => {
    const version = ++loadHistoryId.current;
    const params = new URLSearchParams();
    if (batchId) params.set("batch_id", batchId);
    if (filterDate) params.set("attendance_date", filterDate);
    if (filterMonth) {
      if (!/^\d{4}$/.test(filterYear)) return;
      params.set("month", filterMonth);
      params.set("year", filterYear);
    }
    if (filterStatus) params.set("status", filterStatus);
    const res = await apiRequest<any[]>(`/api/attendance/history?${params.toString()}`);
    if (version !== loadHistoryId.current) return;
    setHistory(res);
  };

  const loadAuditId = useRef(0);
  const loadAudit = async () => {
    const version = ++loadAuditId.current;
    const params = batchId ? `?batch_id=${batchId}` : "";
    const res = await apiRequest<any[]>(`/api/attendance/audit-logs${params}`);
    if (version !== loadAuditId.current) return;
    setAuditLogs(res);
  };

  useEffect(() => {
    if (tab === "records") loadHistory().catch(reportError);
    if (tab === "audit") loadAudit().catch(reportError);
  }, [tab, batchId, filterDate, filterMonth, filterYear, filterStatus]);

  const revision = useRef(0);
  const loadSheet = async () => {
    const id = ++revision.current;
    setSheet(null);
    if (!markBatchId || !markDate) return;
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest(
        `/api/attendance/sheet?batch_id=${markBatchId}&attendance_date=${markDate}`,
      );
      if (id === revision.current) setSheet(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    if (tab === "mark" && markBatchId) loadSheet();
  }, [tab, markBatchId, markDate]);

  const submitMark = async () => {
    if (!sheet || sheet.batch_id !== Number(markBatchId) || sheet.attendance_date !== markDate) return;
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest<{ message: string }>("/api/attendance/mark", {
        method: "POST",
        body: JSON.stringify({
          batch_id: Number(markBatchId),
          attendance_date: markDate,
          records: sheet.learners.map((l: any) => ({
            learner_id: l.learner_id,
            status: l.status,
            remarks: l.remarks,
          })),
        }),
      });
      await loadSheet();
      setMsg(res.message);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!corrTarget) return;
    try {
      await apiRequest(`/api/attendance/${corrTarget.id}`, {
        method: "PUT",
        body: JSON.stringify({ status: corrStatus, reason: corrReason }),
      });
      setCorrTarget(null);
      notify("Attendance corrected");
      setCorrReason("");
      loadHistory().catch(reportError);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;
    const fd = new FormData();
    fd.append("file", importFile);
    const res = await apiRequest("/api/attendance/import", { method: "POST", body: fd });
    setImportResult(res);
    loadHistory().catch(reportError);
  };

  const list = useRecords(
    history,
    "records",
    (r) => [r.learner_name, r.learner_code, r.status, r.batch_name, r.attendance_date].join(" "),
    500,
  );
  const audit = useRecords(
    auditLogs,
    "changes",
    (r) => [r.learner_name, r.reason, r.attendance_date].join(" "),
    200,
  );
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Attendance Management</h2>
          </div>
          <div className="col-auto ms-auto">
            <button
              type="button"
              className="btn btn-outline-primary"
              onClick={() => {
                setImportResult(null);
                setImportOpen(true);
              }}
            >
              <IconUpload size={16} className="me-1" /> Import Attendance (.xlsx/.csv)
            </button>
          </div>
        </div>
      </div>

      <ul className="nav nav-tabs mb-3">
        <li className="nav-item">
          <button
            type="button"
            className={`nav-link ${tab === "records" ? "active" : ""}`}
            onClick={() => setTab("records")}
          >
            Attendance Records
          </button>
        </li>
        <li className="nav-item">
          <button
            type="button"
            className={`nav-link ${tab === "mark" ? "active" : ""}`}
            onClick={() => setTab("mark")}
          >
            Manual Mark / Override
          </button>
        </li>
        <li className="nav-item">
          <button
            type="button"
            className={`nav-link ${tab === "audit" ? "active" : ""}`}
            onClick={() => setTab("audit")}
          >
            Correction Audit Logs
          </button>
        </li>
      </ul>

      {tab === "records" && (
        <div className="card">
          <div className="card-header d-flex flex-wrap gap-2">
            <select
              aria-label="Batch"
              className="form-select w-auto"
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            >
              <option value="">All Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_name}
                </option>
              ))}
            </select>
            <input
              aria-label="Filter date"
              type="date"
              className="form-control w-auto"
              value={filterDate}
              onChange={(e) => setFilterDate(e.target.value)}
            />
            <select
              aria-label="Filter month"
              className="form-select w-auto"
              value={filterMonth}
              onChange={(e) => setFilterMonth(e.target.value)}
            >
              <option value="">Any Month</option>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>
                  Month {m}
                </option>
              ))}
            </select>
            {filterMonth && (
              <input
                type="number"
                aria-label="Year"
                className="form-control w-auto"
                min="1000"
                max="9999"
                value={filterYear}
                onChange={(e) => setFilterYear(e.target.value)}
              />
            )}
            <select
              aria-label="Filter status"
              className="form-select w-auto"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="Present">Present</option>
              <option value="Late">Late</option>
              <option value="Absent">Absent</option>
              <option value="On Leave">On Leave</option>
            </select>
            <button
              type="button"
              className="btn btn-outline-secondary"
              onClick={() => {
                setBatchId("");
                setFilterDate("");
                setFilterMonth("");
                setFilterYear(String(new Date().getFullYear()));
                setFilterStatus("");
              }}
            >
              Reset
            </button>
          </div>
          {list.controls}
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Learner</th>
                  <th>Batch</th>
                  <th>Status</th>
                  <th>Remarks</th>
                  <th className="w-1">Correct</th>
                </tr>
              </thead>
              <tbody>
                {list.rows.map((r) => (
                  <tr key={r.id}>
                    <td data-label="Date">{r.attendance_date}</td>
                    <td data-label="Learner">
                      <div className="fw-semibold">{r.learner_name}</div>
                      <div className="text-muted small">{r.learner_code}</div>
                    </td>
                    <td data-label="Batch">{r.batch_name}</td>
                    <td data-label="Status">
                      <StatusBadge status={r.status} />
                    </td>
                    <td data-label="Remarks" className="text-muted small">
                      {r.remarks || "-"}
                    </td>
                    <td data-label="Correct">
                      <button
                        aria-label={"Correct " + r.learner_name + " on " + r.attendance_date}
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => {
                          setErr("");
                          setCorrTarget(r);
                          setCorrStatus(r.status);
                          setCorrReason("");
                        }}
                      >
                        <IconEdit size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "mark" && (
        <div className="card">
          <div className="card-header d-flex flex-wrap gap-2 align-items-center">
            <select
              aria-label="Mark batch"
              className="form-select w-auto"
              value={markBatchId}
              onChange={(e) => setMarkBatchId(e.target.value)}
            >
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_name}
                </option>
              ))}
            </select>
            <input
              aria-label="Mark date"
              type="date"
              className="form-control w-auto"
              value={markDate}
              onChange={(e) => setMarkDate(e.target.value)}
            />
            <button
              type="button"
              className="btn btn-primary ms-auto"
              disabled={!sheet?.learners.length}
              onClick={submitMark}
            >
              Save Attendance
            </button>
          </div>
          <div className="card-body">
            {msg && (
              <div role="status" className="alert alert-success">
                {msg}
              </div>
            )}
            {err && (
              <div role="alert" className="alert alert-danger">
                {err}
              </div>
            )}
            {sheet?.is_non_working_day && (
              <div className="alert alert-warning">
                Note: {sheet.non_working_reason}. Admin manual override is permitted if required.
              </div>
            )}
            <div className="table-responsive">
              <table className="table adaptive table-vcenter">
                <thead>
                  <tr>
                    <th>Learner ID</th>
                    <th>Learner Name</th>
                    <th>Status</th>
                    <th>Remarks</th>
                  </tr>
                </thead>
                <tbody>
                  {(sheet?.learners || []).map((l: any, idx: number) => (
                    <tr key={l.learner_id}>
                      <td data-label="Learner ID">{l.learner_code}</td>
                      <td data-label="Learner Name" className="fw-semibold">
                        {l.full_name}
                      </td>
                      <td data-label="Status">
                        <select
                          aria-label={"Status for " + l.full_name}
                          className="form-select form-select-sm w-auto"
                          value={l.status}
                          onChange={(e) => {
                            const updated = [...sheet.learners];
                            updated[idx].status = e.target.value;
                            setSheet({ ...sheet, learners: updated });
                          }}
                        >
                          <option value="Present">Present</option>
                          <option value="Late">Late</option>
                          <option value="Absent">Absent</option>
                          <option value="On Leave">On Leave</option>
                        </select>
                      </td>
                      <td data-label="Remarks">
                        <input
                          aria-label={"Remarks for " + l.full_name}
                          type="text"
                          className="form-control form-control-sm"
                          value={l.remarks || ""}
                          onChange={(e) => {
                            const updated = [...sheet.learners];
                            updated[idx].remarks = e.target.value;
                            setSheet({ ...sheet, learners: updated });
                          }}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "audit" && (
        <div className="card">
          {audit.controls}
          <div className="table-responsive">
            <table className="table adaptive table-vcenter card-table">
              <thead>
                <tr>
                  <th>Changed At</th>
                  <th>Date</th>
                  <th>Learner</th>
                  <th>Batch</th>
                  <th>Old → New</th>
                  <th>Reason</th>
                  <th>By</th>
                </tr>
              </thead>
              <tbody>
                {audit.rows.map((log) => (
                  <tr key={log.id}>
                    <td data-label="Changed At" className="small text-muted">
                      {log.changed_at.slice(0, 16).replace("T", " ")}
                    </td>
                    <td data-label="Date">{log.attendance_date}</td>
                    <td data-label="Learner">
                      {log.learner_name} ({log.learner_code})
                    </td>
                    <td data-label="Batch">{log.batch_name}</td>
                    <td data-label="Old → New">
                      <StatusBadge status={log.old_status || "-"} /> → <StatusBadge status={log.new_status} />
                    </td>
                    <td data-label="Reason" className="small">
                      {log.reason}
                    </td>
                    <td data-label="By">{log.changed_by}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {corrTarget && (
        <Dialog label="Correct Attendance" close={() => setCorrTarget(null)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Correct Attendance — {corrTarget.learner_name}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setCorrTarget(null)}
              />
            </div>
            <form onSubmit={submitCorrection}>
              {err && (
                <div role="alert" className="alert alert-danger">
                  {err}
                </div>
              )}
              <div className="card-body">
                <div className="mb-3">
                  <label htmlFor="AdminAttendancePage-0" className="form-label">
                    New Status
                  </label>
                  <select
                    id="AdminAttendancePage-0"
                    className="form-select"
                    value={corrStatus}
                    onChange={(e) => setCorrStatus(e.target.value)}
                  >
                    <option value="Present">Present</option>
                    <option value="Late">Late</option>
                    <option value="Absent">Absent</option>
                    <option value="On Leave">On Leave</option>
                  </select>
                </div>
                <div className="mb-3">
                  <label htmlFor="AdminAttendancePage-1" className="form-label">
                    Correction Reason (Logged in Audit Trail)
                  </label>
                  <textarea
                    id="AdminAttendancePage-1"
                    className="form-control"
                    rows={3}
                    value={corrReason}
                    onChange={(e) => setCorrReason(e.target.value)}
                    required
                    minLength={3}
                  />
                </div>
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setCorrTarget(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Correction
                </button>
              </div>
            </form>
          </div>
        </Dialog>
      )}

      {importOpen && (
        <Dialog label="Import Attendance Sheet" close={() => setImportOpen(false)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Import Attendance Sheet</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setImportOpen(false)}
              />
            </div>
            <form onSubmit={(e) => handleImport(e).catch(reportError)}>
              <div className="card-body">
                <p className="text-muted small">
                  Upload an existing attendance <code>.xlsx</code> or <code>.csv</code> sheet with columns:
                  <code> learner_code, batch_name, attendance_date, status, remarks</code>.
                </p>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-primary mb-3"
                  onClick={() =>
                    downloadFile("/api/attendance/import-template", "attendance_import_template.xlsx").catch(
                      reportError,
                    )
                  }
                >
                  <IconDownload size={15} className="me-1" /> Download Template (.xlsx)
                </button>
                <input
                  aria-label=" upload file"
                  type="file"
                  accept=".xlsx,.csv"
                  className="form-control"
                  onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                  required
                />
                {importResult && (
                  <div className="alert alert-info mt-3 mb-0">
                    <div>
                      Imported: <strong>{importResult.imported}</strong> record(s)
                    </div>
                    {importResult.errors?.length > 0 && (
                      <ul className="mb-0 mt-1 small">
                        {importResult.errors.map((e: string, i: number) => (
                          <li key={i}>{e}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setImportOpen(false)}>
                  Close
                </button>
                <button type="submit" className="btn btn-primary">
                  Upload & Import
                </button>
              </div>
            </form>
          </div>
        </Dialog>
      )}
    </>
  );
}
