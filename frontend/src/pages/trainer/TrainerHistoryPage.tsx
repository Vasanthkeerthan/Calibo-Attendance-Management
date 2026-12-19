import { IconEdit } from "@tabler/icons-react";
import React, { useEffect, useRef, useState } from "react";
import { apiRequest } from "../../api/client";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, notify, reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function TrainerHistoryPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [history, setHistory] = useState<any[]>([]);
  const [corrTarget, setCorrTarget] = useState<any>(null);
  const [corrStatus, setCorrStatus] = useState("Present");
  const [corrReason, setCorrReason] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches").then(setBatches).catch(reportError);
  }, []);

  const [date, setDate] = useState("");
  const loadId = useRef(0);
  const load = async () => {
    const version = ++loadId.current;
    const q =
      "?" +
      new URLSearchParams({ ...(batchId && { batch_id: batchId }), ...(date && { attendance_date: date }) });
    const res = await apiRequest<any[]>(`/api/attendance/history${q}`);
    if (version !== loadId.current) return;
    setHistory(res);
  };

  useEffect(() => {
    load().catch(reportError);
  }, [batchId, date]);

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
      load().catch(reportError);
    } catch (error: any) {
      setErr(error.message);
    }
  };

  const list = useRecords(
    history,
    "records",
    (r) => [r.learner_name, r.learner_code, r.status, r.batch_name, r.attendance_date].join(" "),
    500,
  );
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <h2 className="page-title">Attendance History & Corrections</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <input
              type="date"
              className="form-control"
              aria-label="Attendance date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
            <select
              aria-label="Batch"
              className="form-select"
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
              ))}
            </tbody>
          </table>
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
