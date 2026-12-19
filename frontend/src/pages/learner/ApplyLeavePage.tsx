import { IconSend } from "@tabler/icons-react";
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { localDate } from "../../components/Workspace";

export function ApplyLeavePage() {
  const navigate = useNavigate();
  const todayStr = localDate();
  const [leaveType, setLeaveType] = useState<"Full Day" | "Half Day">("Full Day");
  const [fromDate, setFromDate] = useState(todayStr);
  const [toDate, setToDate] = useState(todayStr);
  const [reason, setReason] = useState("");
  const [attachment, setAttachment] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (attachment && attachment.size > 5 * 1024 * 1024) {
      setError("Choose a document up to 5 MB.");
      return;
    }
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("leave_type", leaveType);
      fd.append("from_date", fromDate);
      fd.append("to_date", toDate);
      fd.append("reason", reason);
      if (attachment) {
        fd.append("attachment", attachment);
      }
      await apiRequest("/api/leaves", { method: "POST", body: fd });
      navigate("/learner/leaves");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="row justify-content-center">
      <div className="col-lg-7">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Apply for Leave</h3>
          </div>
          <form onSubmit={handleSubmit}>
            <div className="card-body">
              {error && (
                <div role="alert" className="alert alert-danger">
                  {error}
                </div>
              )}

              <div className="mb-3">
                <div id="leave-type" className="form-label">
                  Leave Type
                </div>
                <div role="radiogroup" aria-labelledby="leave-type" className="form-selectgroup">
                  {(["Full Day", "Half Day"] as const).map((t) => (
                    <label className="form-selectgroup-item" key={t}>
                      <input
                        type="radio"
                        name="leave_type"
                        className="form-selectgroup-input"
                        checked={leaveType === t}
                        onChange={() => setLeaveType(t)}
                      />
                      <span className="form-selectgroup-label">{t}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="row">
                <div className="col-md-6 mb-3">
                  <label htmlFor="ApplyLeavePage-0" className="form-label">
                    From Date
                  </label>
                  <input
                    id="ApplyLeavePage-0"
                    type="date"
                    className="form-control"
                    value={fromDate}
                    onChange={(e) => {
                      setFromDate(e.target.value);
                      if (e.target.value > toDate) setToDate(e.target.value);
                    }}
                    required
                  />
                </div>
                <div className="col-md-6 mb-3">
                  <label htmlFor="ApplyLeavePage-1" className="form-label">
                    To Date
                  </label>
                  <input
                    id="ApplyLeavePage-1"
                    type="date"
                    className="form-control"
                    value={toDate}
                    min={fromDate}
                    onChange={(e) => setToDate(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="mb-3">
                <label htmlFor="ApplyLeavePage-2" className="form-label">
                  Reason for Leave
                </label>
                <textarea
                  id="ApplyLeavePage-2"
                  className="form-control"
                  rows={4}
                  placeholder="Provide a clear reason for your leave request..."
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  minLength={3}
                  required
                />
              </div>

              <div className="mb-3">
                <label htmlFor="ApplyLeavePage-3" className="form-label">
                  Supporting Document (Optional, max 5 MB)
                </label>
                <input
                  id="ApplyLeavePage-3"
                  type="file"
                  className="form-control"
                  onChange={(e) => setAttachment(e.target.files?.[0] || null)}
                />
              </div>
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-secondary" onClick={() => navigate("/learner/leaves")}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                <IconSend size={16} className="me-1" />
                {submitting ? "Submitting..." : "Submit Leave Application"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
