import { IconCheck, IconPaperclip, IconX } from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import { apiRequest, downloadFile } from "../../api/client";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, notify, reportError } from "../../components/Workspace";
import type { Batch, Learner, LeaveItem } from "../../types";

export function AdminLeavesPage() {
  const [leaves, setLeaves] = useState<LeaveItem[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [learners, setLearners] = useState<Learner[]>([]);
  const [statusTab, setStatusTab] = useState(
    new URLSearchParams(location.search).get("status") === "Pending" ? "Pending" : "",
  );
  const [batchId, setBatchId] = useState("");
  const [learnerId, setLearnerId] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [reviewing, setReviewing] = useState<LeaveItem | null>(null);
  const [remarks, setRemarks] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([apiRequest<Batch[]>("/api/batches"), apiRequest<Learner[]>("/api/learners")])
      .then(([bs, lrns]) => {
        setBatches(bs);
        setLearners(lrns);
      })
      .catch(reportError);
  }, []);

  const loadId = useRef(0);
  const load = async () => {
    const version = ++loadId.current;
    const params = new URLSearchParams();
    if (statusTab) params.set("status", statusTab);
    if (batchId) params.set("batch_id", batchId);
    if (learnerId) params.set("learner_id", learnerId);
    if (fromDate) params.set("from_date", fromDate);
    if (toDate) params.set("to_date", toDate);
    const lvs = await apiRequest<LeaveItem[]>(`/api/leaves?${params.toString()}`);
    if (version !== loadId.current) return;
    setLeaves(lvs);
  };

  useEffect(() => {
    load().catch(reportError);
  }, [statusTab, batchId, learnerId, fromDate, toDate]);

  const submitDecision = async (action: "Approved" | "Rejected") => {
    if (!reviewing) return;
    setError("");
    try {
      await apiRequest(`/api/leaves/${reviewing.id}/decision`, {
        method: "POST",
        body: JSON.stringify({ action, remarks }),
      });
      setReviewing(null);
      notify("Leave decision saved");
      setRemarks("");
      load().catch(reportError);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const list = useRecords(leaves, "requests", (r) =>
    [r.learner_name, r.learner_code, r.batch_name, r.reason].join(" "),
  );
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Leave Management</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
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
            <select
              aria-label="Learner"
              className="form-select w-auto"
              value={learnerId}
              onChange={(e) => setLearnerId(e.target.value)}
            >
              <option value="">All Learners</option>
              {learners.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.full_name} ({l.learner_code})
                </option>
              ))}
            </select>
            <input
              type="date"
              aria-label="From date"
              className="form-control w-auto"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
            />
            <input
              type="date"
              aria-label="To date"
              className="form-control w-auto"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
            />
            {(batchId || learnerId || fromDate || toDate) && (
              <button
                type="button"
                className="btn btn-outline-secondary"
                onClick={() => {
                  setBatchId("");
                  setLearnerId("");
                  setFromDate("");
                  setToDate("");
                }}
              >
                Reset Filters
              </button>
            )}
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
        {list.controls}
        <div className="table-responsive">
          <table className="table adaptive table-vcenter card-table">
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
                list.rows.map((lv) => (
                  <tr key={lv.id}>
                    <td data-label="Learner">
                      <div className="fw-semibold">{lv.learner_name}</div>
                      <div className="text-muted small">{lv.learner_code}</div>
                    </td>
                    <td data-label="Batch">{lv.batch_name}</td>
                    <td data-label="Type & Dates">
                      <div>{lv.leave_type}</div>
                      <div className="text-muted small">
                        {lv.from_date} → {lv.to_date}
                      </div>
                    </td>
                    <td data-label="Reason" className="small">
                      {lv.reason}
                      {lv.has_attachment && (
                        <div>
                          <button
                            type="button"
                            className="btn btn-link btn-sm p-0"
                            onClick={() =>
                              downloadFile(`/api/leaves/${lv.id}/attachment`, `leave_${lv.id}_doc`).catch(
                                reportError,
                              )
                            }
                          >
                            <IconPaperclip size={14} /> Document
                          </button>
                        </div>
                      )}
                    </td>
                    <td data-label="Status">
                      <StatusBadge status={lv.status} />
                    </td>
                    <td data-label="Remarks" className="small text-muted">
                      {lv.latest_remarks || "-"}
                    </td>
                    <td data-label="Action">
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
                        <button type="button" className="btn btn-sm" onClick={() => {
                          setError("");
                          setReviewing(lv);
                        }}>View timeline</button>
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
        <Dialog label="Review Leave" close={() => setReviewing(null)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Review Leave — {reviewing.learner_name}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setReviewing(null)}
              />
            </div>
            <div className="card-body">
              {error && (
                <div role="alert" className="alert alert-danger">
                  {error}
                </div>
              )}
              <div className="mb-3">
                <div>
                  <strong>Batch:</strong> {reviewing.batch_name}
                </div>
                <div>
                  <strong>Type:</strong> {reviewing.leave_type}
                </div>
                <div>
                  <strong>Dates:</strong> {reviewing.from_date} to {reviewing.to_date}
                </div>
                <div className="mt-2">
                  <strong>Reason:</strong> {reviewing.reason}
                </div>
              </div>
              <p>Submitted {reviewing.submitted_at.slice(0, 16).replace("T", " ")} · {reviewing.status}</p>
              {reviewing.status === "Pending" && <div className="mb-3">
                <label htmlFor="AdminLeavesPage-0" className="form-label">
                  Admin Remarks
                </label>
                <textarea
                  id="AdminLeavesPage-0"
                  className="form-control"
                  rows={3}
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  placeholder="Optional remarks for learner..."
                />
                <small className="text-muted d-block mt-1">
                  Note: Leave entitlement balances are not enforced automatically; decisions follow academy review policy.
                </small>
              </div>}
              {reviewing.approval_history?.length > 0 && (
                <div className="mt-3">
                  <div className="small fw-semibold mb-1">Decision Timeline</div>
                  <ul className="list-unstyled small mb-0">
                    {reviewing.approval_history.map((h) => (
                      <li key={h.id} className="text-muted">
                        <strong>{h.action}</strong> by {h.acted_by} on {h.acted_at.slice(0, 16).replace("T", " ")}
                        {h.remarks ? ` — ${h.remarks}` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-secondary" onClick={() => setReviewing(null)}>
                Close
              </button>
              {reviewing.status === "Pending" && <>
              <button type="button" className="btn btn-danger" onClick={() => submitDecision("Rejected")}>
                <IconX size={16} className="me-1" /> Reject
              </button>
              <button type="button" className="btn btn-success" onClick={() => submitDecision("Approved")}>
                <IconCheck size={16} className="me-1" /> Approve
              </button>
              </>}
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}
