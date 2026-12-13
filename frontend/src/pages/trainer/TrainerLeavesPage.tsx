import { useEffect, useState } from "react";
import { IconCheck, IconPaperclip, IconX } from "@tabler/icons-react";
import { apiRequest, downloadFile } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import type { LeaveItem } from "../../types";

export function TrainerLeavesPage() {
  const [leaves, setLeaves] = useState<LeaveItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("Pending");
  const [reviewing, setReviewing] = useState<LeaveItem | null>(null);
  const [remarks, setRemarks] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    const q = statusFilter ? `?status=${statusFilter}` : "";
    const res = await apiRequest<LeaveItem[]>(`/api/leaves${q}`);
    setLeaves(res);
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const decide = async (action: "Approved" | "Rejected") => {
    if (!reviewing) return;
    setError("");
    try {
      await apiRequest(`/api/leaves/${reviewing.id}/decision`, {
        method: "POST",
        body: JSON.stringify({ action, remarks }),
      });
      setReviewing(null);
      setRemarks("");
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <>
      <div className="page-header mb-3">
        <h2 className="page-title">Assigned Batch Leave Requests</h2>
      </div>

      <ul className="nav nav-tabs mb-3">
        {["Pending", "Approved", "Rejected", ""].map((st) => (
          <li className="nav-item" key={st || "all"}>
            <button
              type="button"
              className={`nav-link ${statusFilter === st ? "active" : ""}`}
              onClick={() => setStatusFilter(st)}
            >
              {st || "All Requests"}
            </button>
          </li>
        ))}
      </ul>

      <div className="card">
        <div className="table-responsive">
          <table className="table table-vcenter card-table">
            <thead>
              <tr>
                <th>Learner</th>
                <th>Batch</th>
                <th>Leave Dates</th>
                <th>Reason</th>
                <th>Status</th>
                <th>Remarks</th>
                <th className="w-1">Action</th>
              </tr>
            </thead>
            <tbody>
              {leaves.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center text-muted py-4">
                    No leave applications in this view
                  </td>
                </tr>
              ) : (
                leaves.map((lv) => (
                  <tr key={lv.id}>
                    <td>
                      <div className="fw-semibold">{lv.learner_name}</div>
                      <div className="text-muted small">{lv.learner_code}</div>
                    </td>
                    <td>{lv.batch_name}</td>
                    <td>
                      <div>{lv.leave_type}</div>
                      <div className="text-muted small">{lv.from_date} → {lv.to_date}</div>
                    </td>
                    <td className="small">
                      {lv.reason}
                      {lv.has_attachment && (
                        <div>
                          <button
                            type="button"
                            className="btn btn-link btn-sm p-0"
                            onClick={() => downloadFile(`/api/leaves/${lv.id}/attachment`, `leave_${lv.id}_doc`)}
                          >
                            <IconPaperclip size={14} /> Attachment
                          </button>
                        </div>
                      )}
                    </td>
                    <td><StatusBadge status={lv.status} /></td>
                    <td className="small text-muted">{lv.latest_remarks || "-"}</td>
                    <td>
                      {lv.status === "Pending" && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => {
                            setReviewing(lv);
                            setRemarks("");
                            setError("");
                          }}
                        >
                          Review
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {reviewing && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Leave Review — {reviewing.learner_name}</h3>
              <button type="button" className="btn-close" onClick={() => setReviewing(null)} />
            </div>
            <div className="card-body">
              {error && <div className="alert alert-danger">{error}</div>}
              <div className="mb-2"><strong>Batch:</strong> {reviewing.batch_name}</div>
              <div className="mb-2"><strong>Dates:</strong> {reviewing.from_date} → {reviewing.to_date} ({reviewing.leave_type})</div>
              <div className="mb-3"><strong>Reason:</strong> {reviewing.reason}</div>
              <label className="form-label">Trainer Remarks</label>
              <textarea
                className="form-control"
                rows={3}
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                placeholder="Enter approval/rejection remarks..."
              />
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-secondary" onClick={() => setReviewing(null)}>Close</button>
              <button type="button" className="btn btn-danger" onClick={() => decide("Rejected")}>
                <IconX size={16} className="me-1" /> Reject
              </button>
              <button type="button" className="btn btn-success" onClick={() => decide("Approved")}>
                <IconCheck size={16} className="me-1" /> Approve
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
