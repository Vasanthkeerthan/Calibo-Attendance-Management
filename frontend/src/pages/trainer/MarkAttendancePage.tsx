import { useEffect, useState } from "react";
import { IconCheck, IconLock } from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import type { Batch } from "../../types";

export function MarkAttendancePage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [attDate, setAttDate] = useState(new Date().toISOString().slice(0, 10));
  const [sheet, setSheet] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches").then((bs) => {
      setBatches(bs);
      if (bs[0]) setBatchId(String(bs[0].id));
    });
  }, []);

  const loadSheet = async () => {
    if (!batchId || !attDate) return;
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest(`/api/attendance/sheet?batch_id=${batchId}&attendance_date=${attDate}`);
      setSheet(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    loadSheet();
  }, [batchId, attDate]);

  const setLearnerStatus = (idx: number, status: string) => {
    if (!sheet) return;
    const updated = [...sheet.learners];
    if (updated[idx].locked_by_leave) return;
    updated[idx].status = status;
    setSheet({ ...sheet, learners: updated });
  };

  const markAllPresent = () => {
    if (!sheet) return;
    const updated = sheet.learners.map((l: any) =>
      l.locked_by_leave ? l : { ...l, status: "Present" }
    );
    setSheet({ ...sheet, learners: updated });
  };

  const submit = async () => {
    if (!sheet) return;
    setSaving(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest<{ message: string }>("/api/attendance/mark", {
        method: "POST",
        body: JSON.stringify({
          batch_id: Number(batchId),
          attendance_date: attDate,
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
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Mark Daily Attendance</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <select
              className="form-select w-auto"
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            >
              {batches.map((b) => (
                <option key={b.id} value={b.id}>{b.batch_name}</option>
              ))}
            </select>
            <input
              type="date"
              className="form-control w-auto"
              value={attDate}
              onChange={(e) => setAttDate(e.target.value)}
            />
          </div>
        </div>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-danger">{err}</div>}
      {sheet?.is_non_working_day && (
        <div className="alert alert-warning">
          {sheet.non_working_reason}. Attendance cannot be marked by trainers on holidays/Sundays.
        </div>
      )}

      <div className="card">
        <div className="card-header d-flex justify-content-between align-items-center">
          <div>
            <h3 className="card-title m-0">{sheet?.batch_name || "Batch Roster"}</h3>
            <div className="text-muted small">
              Correction window: {sheet?.correction_window_days ?? 3} day(s) • Approved leaves are locked automatically.
            </div>
          </div>
          <div className="d-flex gap-2">
            <button type="button" className="btn btn-outline-secondary" onClick={markAllPresent}>
              Mark All Present
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={saving || sheet?.is_non_working_day}
              onClick={submit}
            >
              <IconCheck size={16} className="me-1" />
              {saving ? "Submitting..." : "Submit Attendance"}
            </button>
          </div>
        </div>

        <div className="table-responsive">
          <table className="table table-vcenter card-table">
            <thead>
              <tr>
                <th>Learner ID</th>
                <th>Learner Name</th>
                <th>Attendance Status</th>
                <th>Remarks</th>
              </tr>
            </thead>
            <tbody>
              {(sheet?.learners || []).map((l: any, idx: number) => (
                <tr key={l.learner_id}>
                  <td className="text-muted">{l.learner_code}</td>
                  <td className="fw-semibold">{l.full_name}</td>
                  <td>
                    {l.locked_by_leave ? (
                      <span className="badge bg-blue-lt text-blue p-2">
                        <IconLock size={14} className="me-1" /> On Leave (Approved)
                      </span>
                    ) : (
                      <div className="btn-group" role="group">
                        {[
                          { label: "Present", cls: "btn-outline-success", activeCls: "btn-success" },
                          { label: "Late", cls: "btn-outline-warning", activeCls: "btn-warning" },
                          { label: "Absent", cls: "btn-outline-danger", activeCls: "btn-danger" },
                        ].map((opt) => (
                          <button
                            type="button"
                            key={opt.label}
                            onClick={() => setLearnerStatus(idx, opt.label)}
                            className={`btn btn-sm ${
                              l.status === opt.label ? opt.activeCls : opt.cls
                            }`}
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    )}
                  </td>
                  <td>
                    <input
                      type="text"
                      className="form-control form-control-sm"
                      placeholder="Optional note..."
                      disabled={l.locked_by_leave}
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
    </>
  );
}
