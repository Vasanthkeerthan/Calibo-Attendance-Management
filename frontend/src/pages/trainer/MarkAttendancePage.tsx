import { IconCheck, IconLock } from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import { apiRequest } from "../../api/client";
import { localDate, reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function MarkAttendancePage() {
  const params = new URLSearchParams(location.search);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState("");
  const [attDate, setAttDate] = useState(() => {
    const day = params.get("date") || "";
    return /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : localDate();
  });
  const [sheet, setSheet] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches")
      .then((bs) => {
        setBatches(bs);
        if (bs[0]) setBatchId((current) => current || String(bs.find(b => String(b.id) === params.get("batch_id"))?.id ?? bs[0].id));
      })
      .catch(reportError);
  }, []);

  const revision = useRef(0);
  const loadSheet = async () => {
    const id = ++revision.current;
    setSheet(null);
    if (!batchId || !attDate) return;
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest(`/api/attendance/sheet?batch_id=${batchId}&attendance_date=${attDate}`);
      if (id === revision.current) setSheet(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    loadSheet();
  }, [batchId, attDate]);

  const locked = (l: any) => l.locked_by_leave || (l.already_marked && !sheet.trainer_within_window);
  const blocked =
    !sheet?.learners.length ||
    saving ||
    sheet.is_non_working_day ||
    sheet.learners.every((l: any) => l.already_marked && locked(l));
  const setLearnerStatus = (idx: number, status: string) => {
    if (!sheet || sheet.batch_id !== Number(batchId) || sheet.attendance_date !== attDate) return;
    const updated = [...sheet.learners];
    if (locked(updated[idx])) return;
    updated[idx].status = status;
    setSheet({ ...sheet, learners: updated });
  };

  const markAllPresent = () => {
    if (!sheet || sheet.batch_id !== Number(batchId) || sheet.attendance_date !== attDate) return;
    const updated = sheet.learners.map((l: any) => (locked(l) ? l : { ...l, status: "Present" }));
    setSheet({ ...sheet, learners: updated });
  };

  const submit = async () => {
    if (!sheet || sheet.batch_id !== Number(batchId) || sheet.attendance_date !== attDate) return;
    setSaving(true);
    setErr("");
    setMsg("");
    try {
      const res = await apiRequest<{ message: string }>("/api/attendance/mark", {
        method: "POST",
        body: JSON.stringify({
          batch_id: Number(batchId),
          attendance_date: attDate,
          records: sheet.learners
            .filter((l: any) => !l.already_marked || sheet.trainer_within_window)
            .map((l: any) => ({
              learner_id: l.learner_id,
              status: l.status,
              remarks: l.remarks,
            })),
        }),
      });
      await loadSheet();
      setMsg(res.message);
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
              aria-label="Batch"
              className="form-select w-auto"
              disabled={saving}
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            >
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_name}
                </option>
              ))}
            </select>
            <input
              aria-label="Attendance date"
              type="date"
              className="form-control w-auto"
              disabled={saving}
              value={attDate}
              onChange={(e) => setAttDate(e.target.value)}
            />
          </div>
        </div>
      </div>

      {msg && (
        <div role="status" className="alert alert-success">
          {msg}
        </div>
      )}
      {err && (
        <div role="alert" className="alert alert-danger">
          {err}
        </div>
      )}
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
              {sheet && (
                <>
                  Corrections are allowed today and up to {sheet.correction_window_days} days back. Approved
                  leaves are locked.{" "}
                  {!sheet.trainer_within_window && "Existing records are outside the correction window."}
                </>
              )}
            </div>
          </div>
          <div className="d-flex gap-2">
            <button
              type="button"
              className="btn btn-outline-secondary"
              disabled={blocked}
              onClick={markAllPresent}
            >
              Mark All Present
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={
                blocked ||
                (!sheet.trainer_within_window && sheet.learners.every((l: any) => l.already_marked))
              }
              onClick={submit}
            >
              <IconCheck size={16} className="me-1" />
              {saving ? "Submitting..." : "Submit Attendance"}
            </button>
          </div>
        </div>

        <div className="table-responsive">
          <table className="table table-vcenter card-table marking">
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
                        <IconLock size={14} className="me-1" /> {l.half_day ? "Half day (weight unresolved)" : "On Leave (Approved)"}
                      </span>
                    ) : (
                      <div className="btn-group" role="group" aria-label={l.full_name}>
                        {[
                          { label: "Present", cls: "btn-outline-success", activeCls: "btn-success" },
                          { label: "Late", cls: "btn-outline-warning", activeCls: "btn-warning" },
                          { label: "Absent", cls: "btn-outline-danger", activeCls: "btn-danger" },
                        ].map((opt) => (
                          <button
                            type="button"
                            key={opt.label}
                            disabled={blocked || locked(l)}
                            aria-pressed={l.status === opt.label}
                            onClick={() => setLearnerStatus(idx, opt.label)}
                            className={`btn btn-sm ${l.status === opt.label ? opt.activeCls : opt.cls}`}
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
                      aria-label={"Note for " + l.full_name}
                      disabled={blocked || locked(l)}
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
