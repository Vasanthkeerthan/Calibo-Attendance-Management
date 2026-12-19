import { IconPlus, IconTrash } from "@tabler/icons-react";
import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { reportError, useConfirmation } from "../../components/Workspace";

export function HolidaysSettingsPage() {
  const [holidays, setHolidays] = useState<any[]>([]);
  const [holidayForm, setHolidayForm] = useState({ holiday_date: "", title: "", description: "" });
  const [ready, setReady] = useState(false);
  const [settings, setSettings] = useState({
    trainer_can_approve_leave: true,
    trainer_correction_window_days: 3,
    allow_past_date_leave: false,
    allow_multiple_trainers_per_batch: true,
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = async () => {
    const [h, s] = await Promise.all([apiRequest<any[]>("/api/holidays"), apiRequest<any>("/api/settings")]);
    setHolidays(h);
    setSettings(s);
    setReady(true);
  };

  useEffect(() => {
    load().catch(reportError);
  }, []);

  const addHoliday = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    try {
      await apiRequest("/api/holidays", {
        method: "POST",
        body: JSON.stringify(holidayForm),
      });
      setHolidayForm({ holiday_date: "", title: "", description: "" });
      load().catch(reportError);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const deleteHoliday = async (id: number) => {
    await apiRequest(`/api/holidays/${id}`, { method: "DELETE" });
    load().catch(reportError);
  };

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    await apiRequest("/api/settings", {
      method: "PUT",
      body: JSON.stringify(settings),
    });
    setMsg("Academy policy settings updated.");
  };

  const { ask, confirmation } = useConfirmation();
  return (
    <>
      {confirmation}
      <div className="page-header mb-3">
        <h2 className="page-title">Holidays & Academy Policy Settings</h2>
      </div>

      <div className="row row-cards">
        {/* Holidays */}
        <div className="col-lg-7">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Academy Holidays & Non-Working Days</h3>
            </div>
            <div className="card-body">
              {err && (
                <div role="alert" className="alert alert-danger">
                  {err}
                </div>
              )}
              <form className="row g-2 mb-3" onSubmit={addHoliday}>
                <div className="col-md-4">
                  <input
                    aria-label="Holiday date"
                    type="date"
                    className="form-control"
                    value={holidayForm.holiday_date}
                    onChange={(e) => setHolidayForm({ ...holidayForm, holiday_date: e.target.value })}
                    required
                  />
                </div>
                <div className="col-md-4">
                  <input
                    aria-label="Title"
                    type="text"
                    className="form-control"
                    placeholder="Holiday Title"
                    value={holidayForm.title}
                    onChange={(e) => setHolidayForm({ ...holidayForm, title: e.target.value })}
                    required
                  />
                </div>
                <div className="col-md-4 d-flex gap-2">
                  <input
                    aria-label="Description"
                    type="text"
                    className="form-control"
                    placeholder="Description"
                    value={holidayForm.description}
                    onChange={(e) => setHolidayForm({ ...holidayForm, description: e.target.value })}
                  />
                  <button type="submit" className="btn btn-primary text-nowrap" aria-label="Add holiday">
                    <IconPlus size={16} />
                  </button>
                </div>
              </form>

              <table className="table table-vcenter">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Title</th>
                    <th>Description</th>
                    <th className="w-1" />
                  </tr>
                </thead>
                <tbody>
                  {holidays.map((h) => (
                    <tr key={h.id}>
                      <td>{h.holiday_date}</td>
                      <td className="fw-semibold">{h.title}</td>
                      <td className="text-muted small">{h.description || "-"}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-danger"
                          aria-label={"Delete " + h.title}
                          onClick={() => {
                            ask("Delete " + h.title + " on " + h.holiday_date + "?", () =>
                              deleteHoliday(h.id),
                            );
                          }}
                        >
                          <IconTrash size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Policy Settings */}
        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Configurable Business Policies</h3>
            </div>
            <form onSubmit={(e) => saveSettings(e).catch(reportError)}>
              <fieldset disabled={!ready}>
                <div className="card-body">
                  {msg && (
                    <div role="status" className="alert alert-success">
                      {msg}
                    </div>
                  )}

                  <label className="form-check form-switch mb-3">
                    <input
                      type="checkbox"
                      className="form-check-input"
                      checked={settings.trainer_can_approve_leave}
                      onChange={(e) =>
                        setSettings({ ...settings, trainer_can_approve_leave: e.target.checked })
                      }
                    />
                    <span className="form-check-label">
                      Allow Trainers to Approve / Reject Leaves (in addition to Admin)
                    </span>
                  </label>

                  <label className="form-check form-switch mb-3">
                    <input
                      type="checkbox"
                      className="form-check-input"
                      checked={settings.allow_past_date_leave}
                      onChange={(e) => setSettings({ ...settings, allow_past_date_leave: e.target.checked })}
                    />
                    <span className="form-check-label">Allow Learners to Apply Leave for Past Dates</span>
                  </label>

                  <label className="form-check form-switch mb-3">
                    <input
                      type="checkbox"
                      className="form-check-input"
                      checked={settings.allow_multiple_trainers_per_batch}
                      onChange={(e) =>
                        setSettings({
                          ...settings,
                          allow_multiple_trainers_per_batch: e.target.checked,
                        })
                      }
                    />
                    <span className="form-check-label">Allow Multiple Trainers Assigned to One Batch</span>
                  </label>

                  <div className="mb-3">
                    <label htmlFor="HolidaysSettingsPage-0" className="form-label">
                      Trainer Attendance Correction Window (Days)
                    </label>
                    <input
                      id="HolidaysSettingsPage-0"
                      type="number"
                      min={0}
                      max={365}
                      className="form-control"
                      value={settings.trainer_correction_window_days}
                      onChange={(e) =>
                        setSettings({
                          ...settings,
                          trainer_correction_window_days: Number(e.target.value),
                        })
                      }
                    />
                  </div>
                </div>
                <div className="card-footer">
                  <button type="submit" className="btn btn-primary w-100">
                    Save Policy Settings
                  </button>
                </div>
              </fieldset>
            </form>
          </div>
        </div>
      </div>
    </>
  );
}
