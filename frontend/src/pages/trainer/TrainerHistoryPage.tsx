import { IconEdit } from "@tabler/icons-react";
import React, { useEffect, useRef, useState } from "react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, notify, reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function TrainerHistoryPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [history, setHistory] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const pageSize = 25;
  const [corrTarget, setCorrTarget] = useState<any>(null);
  const [corrStatus, setCorrStatus] = useState("Present");
  const [corrReason, setCorrReason] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches").then(setBatches).catch(reportError);
  }, []);

  const [date, setDate] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const loadId = useRef(0);
  const load = async (targetPage = page) => {
    const version = ++loadId.current;
    const params = new URLSearchParams({
      paginated: "true",
      limit: String(pageSize),
      offset: String(targetPage * pageSize),
    });
    if (batchId) params.set("batch_id", batchId);
    if (date) params.set("attendance_date", date);
    if (searchTerm.trim()) params.set("search", searchTerm.trim());
    const res = await apiRequest<{ items: any[]; total: number; offset: number; has_more: boolean }>(
      `/api/attendance/history?${params.toString()}`,
    );
    if (version !== loadId.current) return;
    setHistory(res.items);
    setTotal(res.total);
  };

  useEffect(() => {
    setPage(0);
  }, [batchId, date, searchTerm]);

  useEffect(() => {
    load(page).catch(reportError);
  }, [batchId, date, searchTerm, page]);

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!corrTarget) return;
    setErr("");
    try {
      await apiRequest(`/api/attendance/${corrTarget.id}`, {
        method: "PUT",
        body: JSON.stringify({ status: corrStatus, reason: corrReason }),
      });
      setCorrTarget(null);
      notify("Attendance corrected");
      setCorrReason("");
      load(page).catch(reportError);
    } catch (error: any) {
      setErr(error.message);
    }
  };

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Attendance History & Corrections</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <input
              type="search"
              className="form-control w-auto"
              aria-label="Search records"
              placeholder="Search learner or ID…"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
            <input
              type="date"
              className="form-control w-auto"
              aria-label="Attendance date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
            <select
              aria-label="Batch"
              className="form-select w-auto"
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            >
              <option value="">All Assigned Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="card">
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
              {history.length === 0 ? (
                <tr>
                  <td colSpan={6} className="text-center text-muted py-4">
                    No matching attendance records
                  </td>
                </tr>
              ) : (
                history.map((r) => (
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
                  <td data-label="Remarks" className="small text-muted">
                    {r.remarks || "-"}
                  </td>
                  <td data-label="Correct">
                    {!r.locked_by_leave && (
                      <button
                        aria-label={"Correct " + r.learner_name + " on " + r.attendance_date}
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => {
                          setCorrTarget(r);
                          setCorrStatus(r.status);
                          setCorrReason("");
                          setErr("");
                        }}
                      >
                        <IconEdit size={15} />
                      </button>
                    )}
                  </td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
        <div className="card-footer d-flex flex-wrap align-items-center justify-content-between gap-2">
          <span className="text-muted small">
            Page {page + 1} of {Math.max(1, Math.ceil(total / pageSize))} · {total} total record(s)
          </span>
          <div className="d-flex gap-2">
            <button
              type="button"
              className="btn btn-sm btn-outline-secondary"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              Prev Page
            </button>
            <button
              type="button"
              className="btn btn-sm btn-outline-secondary"
              disabled={(page + 1) * pageSize >= total}
              onClick={() => setPage((p) => p + 1)}
            >
              Next Page
            </button>
          </div>
        </div>
      </div>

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
              <div className="card-body">
                {err && (
                  <div role="alert" className="alert alert-danger">
                    {err}
                  </div>
                )}
                <div className="mb-3">
                  <label htmlFor="TrainerHistoryPage-0" className="form-label">
                    Status
                  </label>
                  <select
                    id="TrainerHistoryPage-0"
                    className="form-select"
                    value={corrStatus}
                    onChange={(e) => setCorrStatus(e.target.value)}
                  >
                    <option value="Present">Present</option>
                    <option value="Late">Late</option>
                    <option value="Absent">Absent</option>
                  </select>
                </div>
                <div className="mb-3">
                  <label htmlFor="TrainerHistoryPage-1" className="form-label">
                    Correction Reason
                  </label>
                  <textarea
                    id="TrainerHistoryPage-1"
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
    </>
  );
}
