import { IconEdit, IconPlus, IconUsersGroup } from "@tabler/icons-react";
import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { Summary, useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, notify, reportError } from "../../components/Workspace";
import type { Batch, Trainer } from "../../types";

export function TrainersPage() {
  const [trainers, setTrainers] = useState<Trainer[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [assignModal, setAssignModal] = useState<Trainer | null>(null);
  const [selectedBatchIds, setSelectedBatchIds] = useState<number[]>([]);
  const [editing, setEditing] = useState<Trainer | null>(null);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    mobile: "",
    password: "",
  });
  const [error, setError] = useState("");

  const load = async () => {
    const [tr, b] = await Promise.all([
      apiRequest<Trainer[]>("/api/trainers"),
      apiRequest<Batch[]>("/api/batches"),
    ]);
    setTrainers(tr);
    setBatches(b);
  };

  useEffect(() => {
    load().catch(reportError);
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({ full_name: "", email: "", mobile: "", password: "" });
    setSelectedBatchIds([]);
    setError("");
    setModalOpen(true);
  };

  const openEdit = (t: Trainer) => {
    setEditing(t);
    setForm({ full_name: t.full_name, email: t.email, mobile: t.mobile, password: "" });
    setError("");
    setModalOpen(true);
  };

  const openAssign = (t: Trainer) => {
    setAssignModal(t);
    setSelectedBatchIds(t.batches.map((b) => b.id));
    setError("");
  };

  const toggleBatchSelection = (bid: number) => {
    setSelectedBatchIds((prev) => (prev.includes(bid) ? prev.filter((id) => id !== bid) : [...prev, bid]));
  };

  const saveTrainer = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editing) {
        await apiRequest(`/api/trainers/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify({
            full_name: form.full_name,
            email: form.email,
            mobile: form.mobile,
          }),
        });
      } else {
        await apiRequest("/api/trainers", {
          method: "POST",
          body: JSON.stringify({ ...form, batch_ids: selectedBatchIds }),
        });
      }
      setModalOpen(false);
      notify("Changes saved");
      load().catch(reportError);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const saveBatchAssignment = async () => {
    if (!assignModal) return;
    setError("");
    try {
      await apiRequest(`/api/trainers/${assignModal.id}/assign-batches`, {
        method: "POST",
        body: JSON.stringify({ batch_ids: selectedBatchIds }),
      });
      setAssignModal(null);
      notify("Batch assignments saved");
      load().catch(reportError);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleStatus = async (t: Trainer) => {
    const next = t.status === "Active" ? "Inactive" : "Active";
    await apiRequest(`/api/trainers/${t.id}`, {
      method: "PUT",
      body: JSON.stringify({ status: next }),
    });
    load().catch(reportError);
  };

  const list = useRecords(trainers, "trainers", (r) =>
    [r.full_name, r.trainer_code, r.email, ...r.batches.map((b) => b.batch_name)].join(" "),
  );
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <h2 className="page-title">Trainer Management</h2>
          </div>
          <div className="col-auto ms-auto">
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <IconPlus size={18} className="me-1" /> Add Trainer
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <Summary items={trainers} label="trainers" />
        {list.controls}
        <div className="table-responsive">
          <table className="table adaptive table-vcenter card-table">
            <thead>
              <tr>
                <th>Trainer ID</th>
                <th>Full Name</th>
                <th>Email</th>
                <th>Mobile</th>
                <th>Assigned Batches</th>
                <th>Status</th>
                <th className="w-1">Actions</th>
              </tr>
            </thead>
            <tbody>
              {list.rows.map((t) => (
                <tr key={t.id}>
                  <td data-label="Trainer ID" className="text-muted">
                    {t.trainer_code}
                  </td>
                  <td data-label="Full Name" className="fw-semibold">
                    {t.full_name}
                  </td>
                  <td data-label="Email">{t.email}</td>
                  <td data-label="Mobile">{t.mobile}</td>
                  <td data-label="Assigned Batches">
                    {t.batches.length === 0 ? (
                      <span className="text-muted">None</span>
                    ) : (
                      t.batches.map((b) => (
                        <span key={b.id} className="badge bg-blue-lt text-blue me-1">
                          {b.batch_name}
                        </span>
                      ))
                    )}
                  </td>
                  <td data-label="Status">
                    <StatusBadge status={t.status} />
                  </td>
                  <td data-label="Actions">
                    <div className="btn-list flex-nowrap">
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        aria-label={"Edit " + t.full_name}
                        onClick={() => openEdit(t)}
                        title="Edit Trainer"
                      >
                        <IconEdit size={15} />
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-info"
                        onClick={() => openAssign(t)}
                        title="Assign Batches"
                      >
                        <IconUsersGroup size={15} className="me-1" /> Batches
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary"
                        onClick={() => toggleStatus(t).catch(reportError)}
                      >
                        {t.status === "Active" ? "Deactivate" : "Activate"}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {modalOpen && (
        <Dialog label="Trainers" close={() => setModalOpen(false)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">{editing ? "Update Trainer" : "Add Trainer"}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setModalOpen(false)}
              />
            </div>
            <form onSubmit={saveTrainer}>
              <div className="card-body">
                {error && (
                  <div role="alert" className="alert alert-danger">
                    {error}
                  </div>
                )}
                <div className="mb-3">
                  <label htmlFor="TrainersPage-0" className="form-label">
                    Full Name
                  </label>
                  <input
                    id="TrainersPage-0"
                    type="text"
                    className="form-control"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label htmlFor="TrainersPage-1" className="form-label">
                    Email
                  </label>
                  <input
                    id="TrainersPage-1"
                    type="email"
                    className="form-control"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label htmlFor="TrainersPage-2" className="form-label">
                    Mobile Number
                  </label>
                  <input
                    id="TrainersPage-2"
                    type="text"
                    className="form-control"
                    value={form.mobile}
                    onChange={(e) => setForm({ ...form, mobile: e.target.value })}
                    required
                  />
                </div>
                {!editing && (
                  <>
                    <div className="mb-3">
                      <label htmlFor="TrainersPage-3" className="form-label">
                        Initial Password
                      </label>
                      <input
                        id="TrainersPage-3"
                        type="password"
                        className="form-control"
                        value={form.password}
                        onChange={(e) => setForm({ ...form, password: e.target.value })}
                        minLength={6}
                        required
                      />
                    </div>
                    <div className="mb-3">
                      <label className="form-label">Assign Batches</label>
                      <div className="d-flex flex-wrap gap-2">
                        {batches.map((b) => (
                          <label className="form-check form-check-inline" key={b.id}>
                            <input
                              type="checkbox"
                              className="form-check-input"
                              checked={selectedBatchIds.includes(b.id)}
                              onChange={() => toggleBatchSelection(b.id)}
                            />
                            <span className="form-check-label">{b.batch_name}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Trainer
                </button>
              </div>
            </form>
          </div>
        </Dialog>
      )}

      {assignModal && (
        <Dialog label="Assign Batches" close={() => setAssignModal(null)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Assign Batches — {assignModal.full_name}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setAssignModal(null)}
              />
            </div>
            <div className="card-body">
              {error && (
                <div role="alert" className="alert alert-danger">
                  {error}
                </div>
              )}
              <div className="list-group">
                {batches.map((b) => (
                  <label className="list-group-item d-flex align-items-center gap-2" key={b.id}>
                    <input
                      type="checkbox"
                      className="form-check-input m-0"
                      checked={selectedBatchIds.includes(b.id)}
                      onChange={() => toggleBatchSelection(b.id)}
                    />
                    <div>
                      <div className="fw-semibold">{b.batch_name}</div>
                      <div className="text-muted small">{b.course_name}</div>
                    </div>
                  </label>
                ))}
              </div>
            </div>
            <div className="card-footer d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-secondary" onClick={() => setAssignModal(null)}>
                Cancel
              </button>
              <button type="button" className="btn btn-primary" onClick={saveBatchAssignment}>
                Save Assignment
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}
