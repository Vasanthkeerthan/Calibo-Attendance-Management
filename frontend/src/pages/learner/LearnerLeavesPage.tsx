import { IconEye, IconPaperclip, IconPlus, IconX } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest, downloadFile } from "../../api/client";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, reportError, useConfirmation } from "../../components/Workspace";
import type { LeaveItem } from "../../types";

export function LearnerLeavesPage() {
  const [leaves, setLeaves] = useState<LeaveItem[]>([]);
  const [selected, setSelected] = useState<LeaveItem | null>(null);

  const load = async () => {
    const res = await apiRequest<LeaveItem[]>("/api/leaves");
    setLeaves(res);
  };

  useEffect(() => {
    load().catch(reportError);
  }, []);

  const cancelLeave = async (id: number) => {
    const leave = leaves.find((l) => l.id === id);
    if (!leave) return;
    ask("Cancel leave from " + leave.from_date + " to " + leave.to_date + "?", async () => {
      await apiRequest(`/api/leaves/${id}/cancel`, { method: "POST" });
      setSelected(null);
      load().catch(reportError);
    });
  };

  const list = useRecords(leaves, "requests", (r) => [r.reason, r.from_date, r.status].join(" "));
  const { ask, confirmation } = useConfirmation();
  return (
    <>
      {confirmation}
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <h2 className="page-title">My Leave Applications</h2>
          </div>
          <div className="col-auto ms-auto">
            <Link to="/learner/apply-leave" className="btn btn-primary">
              <IconPlus size={16} className="me-1" /> Apply for Leave
            </Link>
          </div>
        </div>
      </div>

      <div className="card">
        {list.controls}
        <div className="table-responsive">
          <table className="table adaptive table-vcenter card-table">
            <thead>
              <tr>
                <th>Submitted</th>
                <th>Type</th>
                <th>Dates</th>
                <th>Reason</th>
                <th>Status</th>
                <th>Remarks</th>
                <th className="w-1">Actions</th>
              </tr>
            </thead>
            <tbody>
              {leaves.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center text-muted py-4">
                    You have not submitted any leave applications yet
                  </td>
                </tr>
              ) : (
                list.rows.map((lv) => (
                  <tr key={lv.id}>
                    <td data-label="Submitted" className="small text-muted">
                      {lv.submitted_at.slice(0, 10)}
                    </td>
                    <td data-label="Type">{lv.leave_type}</td>
                    <td data-label="Dates" className="small">
                      {lv.from_date} → {lv.to_date}
                    </td>
                    <td data-label="Reason" className="small">
                      {lv.reason}
                    </td>
                    <td data-label="Status">
                      <StatusBadge status={lv.status} />
                    </td>
                    <td data-label="Remarks" className="small text-muted">
                      {lv.latest_remarks || "-"}
                    </td>
                    <td data-label="Actions">
                      <div className="btn-list flex-nowrap">
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-primary"
                          onClick={() => setSelected(lv)}
                          title="View Details"
                        >
                          <IconEye size={15} />
                        </button>
                        {lv.status === "Pending" && (
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-danger"
                            onClick={() => cancelLeave(lv.id)}
                            title="Cancel Leave"
                          >
                            <IconX size={15} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <Dialog label="Leave Application Details" close={() => setSelected(null)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Leave Application Details</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setSelected(null)}
              />
            </div>
            <div className="card-body">
              <div className="mb-2">
                <strong>Status:</strong> <StatusBadge status={selected.status} />
              </div>
              <div className="mb-2">
                <strong>Batch:</strong> {selected.batch_name}
              </div>
              <div className="mb-2">
                <strong>Leave Type:</strong> {selected.leave_type}
              </div>
              <div className="mb-2">
                <strong>Dates:</strong> {selected.from_date} → {selected.to_date}
              </div>
              <div className="mb-2">
                <strong>Submitted On:</strong> {selected.submitted_at.slice(0, 16).replace("T", " ")}
              </div>
              <div className="mb-3">
                <strong>Reason:</strong> {selected.reason}
              </div>
              {selected.has_attachment && (
                <button
                  type="button"
                  className="btn btn-sm btn-outline-primary mb-3"
                  onClick={() =>
                    downloadFile(`/api/leaves/${selected.id}/attachment`, `leave_${selected.id}_doc`).catch(
                      reportError,
                    )
                  }
                >
                  <IconPaperclip size={14} className="me-1" /> Download Supporting Document
                </button>
              )}

              {selected.approval_history.length > 0 && (
                <>
                  <h4>Approval / Action History</h4>
                  <ul className="list-group">
                    {selected.approval_history.map((h) => (
                      <li className="list-group-item" key={h.id}>
                        <div className="d-flex justify-content-between">
                          <strong>{h.action}</strong>
                          <span className="text-muted small">
                            {h.acted_at.slice(0, 16).replace("T", " ")}
                          </span>
                        </div>
                        <div className="small text-muted">By: {h.acted_by}</div>
                        {h.remarks && <div className="small mt-1">{h.remarks}</div>}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              {selected.status === "Pending" && (
                <button type="button" className="btn btn-danger" onClick={() => cancelLeave(selected.id)}>
                  Cancel Request
                </button>
              )}
              <button type="button" className="btn btn-secondary" onClick={() => setSelected(null)}>
                Close
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}
