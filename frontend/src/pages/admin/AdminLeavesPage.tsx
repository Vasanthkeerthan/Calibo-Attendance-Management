import React, { useEffect, useState } from "react";
import { IconCheck, IconPaperclip, IconX } from "@tabler/icons-react";
import { apiRequest, downloadFile } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import type { Batch, LeaveItem } from "../../types";

export function AdminLeavesPage() {
  const [leaves, setLeaves] = useState<LeaveItem[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [statusTab, setStatusTab] = useState("");
  const [batchId, setBatchId] = useState("");
  const [reviewing, setReviewing] = useState<LeaveItem | null>(null);
  const [remarks, setRemarks] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    const params = new URLSearchParams();
    if (statusTab) params.set("status", statusTab);
    if (batchId) params.set("batch_id", batchId);
    const [lvs, bs] = await Promise.all([
      apiRequest<LeaveItem[]>(`/api/leaves?${params.toString()}`),
      apiRequest<Batch[]>("/api/batches"),
    ]);
    setLeaves(lvs);
    setBatches(bs);
  };

  useEffect(() => {
    load();
  }, [statusTab, batchId]);

  const submitDecision = async (action: "Approved" | "Rejected") => {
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
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Leave Management</h2>
          </div>
          <div className="col-auto ms-auto">
            <select
              className="form-select w-auto"
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            >
              <option value="">All Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>{b.batch_name}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <ul className="nav nav-tabs mb-3">
        {[
          { label: "All", val: "" },
          { label: "Pending", val: "Pending" },
          { label: "Approved", val: "Approved" },
          { label: "Rejected", val: "Rejected" },
          { label: "Cancelled", val: "Cancelled" },
        ].map((t) => (
          <li className="nav-item" key={t.label}>
            <button
              type="button"
              className={`nav-link ${statusTab === t.val ? "active" : ""}`}
              onClick={() => setStatusTab(t.val)}
            >
              {t.label}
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
                <th>Type & Dates</th>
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
                    No leave applications found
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
                      <div className="text-muted small">
                        {lv.from_date} → {lv.to_date}
                      </div>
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
                            <IconPaperclip size={14} /> Document
                          </button>
                        </div>
                      )}
                    </td>
                    <td><StatusBadge status={lv.status} /></td>
                    <td className="small text-muted">{lv.latest_remarks || "-"}</td>
                    <td>
                      {lv.status === "Pending" ? (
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
                      ) : (
                        <span className="text-muted small">{lv.acted_by || "-"}</span>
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
              <h3 className="card-title">Review Leave — {reviewing.learner_name}</h3>
              <button type="button" className="btn-close" onClick={() => setReviewing(null)} />
            </div>
            <div className="card-body">
              {error && <div className="alert alert-danger">{error}</div>}
              <div className="mb-3">
                <div><strong>Batch:</strong> {reviewing.batch_name}</div>
                <div><strong>Type:</strong> {reviewing.leave_type}</div>
                <div><strong>Dates:</strong> {reviewing.from_date} to {reviewing.to_date}</div>
                <div className="mt-2"><strong>Reason:</strong> {reviewing.reason}</div>
              </div>
              <div className="mb-3">
                <label className="form-label">Admin Remarks</label>
                <textarea
                  className="form-control"
                  rows={3}
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  placeholder="Optional remarks for learner..."
                />
              </div>
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-secondary" onClick={() => setReviewing(null)}>
                Close
              </button>
              <button type="button" className="btn btn-danger" onClick={() => submitDecision("Rejected")}>
                <IconX size={16} className="me-1" /> Reject
              </button>
              <button type="button" className="btn btn-success" onClick={() => submitDecision("Approved")}>
                <IconCheck size={16} className="me-1" /> Approve
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
