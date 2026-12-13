import React, { useEffect, useState } from "react";
import { IconEdit } from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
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
    apiRequest<Batch[]>("/api/batches").then(setBatches);
  }, []);

  const load = async () => {
    const q = batchId ? `?batch_id=${batchId}` : "";
    const res = await apiRequest<any[]>(`/api/attendance/history${q}`);
    setHistory(res);
  };

  useEffect(() => {
    load();
  }, [batchId]);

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
      setCorrReason("");
      load();
    } catch (error: any) {
      setErr(error.message);
    }
  };

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <h2 className="page-title">Attendance History & Corrections</h2>
          </div>
          <div className="col-auto ms-auto">
            <select className="form-select" value={batchId} onChange={(e) => setBatchId(e.target.value)}>
              <option value="">All Assigned Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>{b.batch_name}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="card">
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
                  <td className="small text-muted">{r.remarks || "-"}</td>
                  <td>
                    {!r.locked_by_leave && (
                      <button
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
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Correct Attendance — {corrTarget.learner_name}</h3>
              <button type="button" className="btn-close" onClick={() => setCorrTarget(null)} />
            </div>
            <form onSubmit={submitCorrection}>
              <div className="card-body">
                {err && <div className="alert alert-danger">{err}</div>}
                <div className="mb-3">
                  <label className="form-label">Status</label>
                  <select className="form-select" value={corrStatus} onChange={(e) => setCorrStatus(e.target.value)}>
                    <option value="Present">Present</option>
                    <option value="Late">Late</option>
                    <option value="Absent">Absent</option>
                  </select>
                </div>
                <div className="mb-3">
                  <label className="form-label">Correction Reason</label>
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
    </>
  );
}
