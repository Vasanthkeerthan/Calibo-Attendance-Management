import React, { useEffect, useState } from "react";
import { IconDownload, IconEdit, IconUpload } from "@tabler/icons-react";
import { apiRequest, downloadFile } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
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
  const [markDate, setMarkDate] = useState(new Date().toISOString().slice(0, 10));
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
    apiRequest<Batch[]>("/api/batches").then((bs) => {
      setBatches(bs);
      if (bs[0]) setMarkBatchId(String(bs[0].id));
    });
  }, []);

  const loadHistory = async () => {
    const params = new URLSearchParams();
    if (batchId) params.set("batch_id", batchId);
    if (filterDate) params.set("attendance_date", filterDate);
    if (filterMonth) {
      params.set("month", filterMonth);
      params.set("year", filterYear);
    }
    if (filterStatus) params.set("status", filterStatus);
    const res = await apiRequest<any[]>(`/api/attendance/history?${params.toString()}`);
    setHistory(res);
  };

  const loadAudit = async () => {
    const params = batchId ? `?batch_id=${batchId}` : "";
    const res = await apiRequest<any[]>(`/api/attendance/audit-logs${params}`);
    setAuditLogs(res);
  };

  useEffect(() => {
    if (tab === "records") loadHistory();
    if (tab === "audit") loadAudit();
  }, [tab, batchId, filterDate, filterMonth, filterYear, filterStatus]);

  const loadSheet = async () => {
    if (!markBatchId || !markDate) return;
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest(`/api/attendance/sheet?batch_id=${markBatchId}&attendance_date=${markDate}`);
      setSheet(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    if (tab === "mark" && markBatchId) loadSheet();
  }, [tab, markBatchId, markDate]);

  const submitMark = async () => {
    if (!sheet) return;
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
      setMsg(res.message);
      loadSheet();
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
      setCorrReason("");
      loadHistory();
    } catch (e: any) {
      alert(e.message);
    }
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;
    const fd = new FormData();
    fd.append("file", importFile);
    const res = await apiRequest("/api/attendance/import", { method: "POST", body: fd });
    setImportResult(res);
    loadHistory();
  };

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
            <select className="form-select w-auto" value={batchId} onChange={(e) => setBatchId(e.target.value)}>
              <option value="">All Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>{b.batch_name}</option>
              ))}
            </select>
            <input
              type="date"
              className="form-control w-auto"
              value={filterDate}
              onChange={(e) => setFilterDate(e.target.value)}
            />
            <select className="form-select w-auto" value={filterMonth} onChange={(e) => setFilterMonth(e.target.value)}>
              <option value="">Any Month</option>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={m}>Month {m}</option>
              ))}
            </select>
            <select className="form-select w-auto" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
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
                setFilterStatus("");
              }}
            >
              Reset
            </button>
          </div>
          <div className="table-responsive">
            <table className="table table-vcenter card-table">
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
                {history.map((r) => (
                  <tr key={r.id}>
                    <td>{r.attendance_date}</td>
                    <td>
                      <div className="fw-semibold">{r.learner_name}</div>
                      <div className="text-muted small">{r.learner_code}</div>
                    </td>
                    <td>{r.batch_name}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td className="text-muted small">{r.remarks || "-"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => {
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
              className="form-select w-auto"
              value={markBatchId}
              onChange={(e) => setMarkBatchId(e.target.value)}
            >
              {batches.map((b) => (
                <option key={b.id} value={b.id}>{b.batch_name}</option>
              ))}
            </select>
            <input
              type="date"
              className="form-control w-auto"
              value={markDate}
              onChange={(e) => setMarkDate(e.target.value)}
            />
            <button type="button" className="btn btn-primary ms-auto" onClick={submitMark}>
              Save Attendance
            </button>
          </div>
          <div className="card-body">
            {msg && <div className="alert alert-success">{msg}</div>}
            {err && <div className="alert alert-danger">{err}</div>}
            {sheet?.is_non_working_day && (
              <div className="alert alert-warning">
                Note: {sheet.non_working_reason}. Admin manual override is permitted if required.
              </div>
            )}
            <div className="table-responsive">
              <table className="table table-vcenter">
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
                      <td>{l.learner_code}</td>
                      <td className="fw-semibold">{l.full_name}</td>
                      <td>
                        <select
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
                      <td>
                        <input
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
          <div className="table-responsive">
            <table className="table table-vcenter card-table">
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
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="small text-muted">{log.changed_at.slice(0, 16).replace("T", " ")}</td>
                    <td>{log.attendance_date}</td>
                    <td>{log.learner_name} ({log.learner_code})</td>
                    <td>{log.batch_name}</td>
                    <td>
                      <StatusBadge status={log.old_status || "-"} /> → <StatusBadge status={log.new_status} />
                    </td>
                    <td className="small">{log.reason}</td>
                    <td>{log.changed_by}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {corrTarget && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Correct Attendance — {corrTarget.learner_name}</h3>
              <button type="button" className="btn-close" onClick={() => setCorrTarget(null)} />
            </div>
            <form onSubmit={submitCorrection}>
              <div className="card-body">
                <div className="mb-3">
                  <label className="form-label">New Status</label>
                  <select className="form-select" value={corrStatus} onChange={(e) => setCorrStatus(e.target.value)}>
                    <option value="Present">Present</option>
                    <option value="Late">Late</option>
                    <option value="Absent">Absent</option>
                    <option value="On Leave">On Leave</option>
                  </select>
                </div>
                <div className="mb-3">
                  <label className="form-label">Correction Reason (Logged in Audit Trail)</label>
                  <textarea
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
                <button type="button" className="btn btn-secondary" onClick={() => setCorrTarget(null)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Save Correction</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {importOpen && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Import Attendance Sheet</h3>
              <button type="button" className="btn-close" onClick={() => setImportOpen(false)} />
            </div>
            <form onSubmit={handleImport}>
              <div className="card-body">
                <p className="text-muted small">
                  Upload an existing attendance <code>.xlsx</code> or <code>.csv</code> sheet with columns:
                  <code> learner_code, batch_name, attendance_date, status, remarks</code>.
                </p>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-primary mb-3"
                  onClick={() => downloadFile("/api/attendance/import-template", "attendance_import_template.xlsx")}
                >
                  <IconDownload size={15} className="me-1" /> Download Template (.xlsx)
                </button>
                <input
                  type="file"
                  accept=".xlsx,.csv"
                  className="form-control"
                  onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                  required
                />
                {importResult && (
                  <div className="alert alert-info mt-3 mb-0">
                    <div>Imported: <strong>{importResult.imported}</strong> record(s)</div>
                    {importResult.errors?.length > 0 && (
                      <ul className="mb-0 mt-1 small">
                        {importResult.errors.map((e: string, i: number) => <li key={i}>{e}</li>)}
                      </ul>
                    )}
                  </div>
                )}
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setImportOpen(false)}>Close</button>
                <button type="submit" className="btn btn-primary">Upload & Import</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
