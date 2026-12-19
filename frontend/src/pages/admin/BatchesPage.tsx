import { IconEdit, IconPlus, IconUsers } from "@tabler/icons-react";
import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { Summary, useDebounced, useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { Dialog, notify, reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function BatchesPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Batch | null>(null);
  const [learnersModal, setLearnersModal] = useState<{ batch: Batch; learners: any[] } | null>(null);
  const [form, setForm] = useState({
    batch_name: "",
    course_name: "",
    start_date: "",
    end_date: "",
    status: "Active" as "Active" | "Completed" | "Inactive",
  });
  const [error, setError] = useState("");

  const load = async () => {
    const res = await apiRequest<Batch[]>("/api/batches");
    setBatches(res);
  };

  useEffect(() => {
    load().catch(reportError);
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({ batch_name: "", course_name: "", start_date: "", end_date: "", status: "Active" });
    setError("");
    setModalOpen(true);
  };

  const openEdit = (b: Batch) => {
    setEditing(b);
    setForm({
      batch_name: b.batch_name,
      course_name: b.course_name,
      start_date: b.start_date,
      end_date: b.end_date,
      status: b.status,
    });
    setError("");
    setModalOpen(true);
  };

  const saveBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editing) {
        await apiRequest(`/api/batches/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify(form),
        });
      } else {
        await apiRequest("/api/batches", {
          method: "POST",
          body: JSON.stringify(form),
        });
      }
      setModalOpen(false);
      notify("Changes saved");
      load().catch(reportError);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleStatus = async (b: Batch) => {
    const next = b.status === "Active" ? "Inactive" : "Active";
    await apiRequest(`/api/batches/${b.id}`, {
      method: "PUT",
      body: JSON.stringify({ status: next }),
    });
    load().catch(reportError);
  };

  const viewLearners = async (b: Batch) => {
    const learners = await apiRequest<any[]>(`/api/batches/${b.id}/learners`);
    setLearnersModal({ batch: b, learners });
  };

  const term = useDebounced(search);
  const filtered = batches.filter(
    (b) =>
      b.batch_name.toLowerCase().includes(term.toLowerCase()) ||
      b.course_name.toLowerCase().includes(term.toLowerCase()) ||
      b.batch_code.toLowerCase().includes(term.toLowerCase()),
  );

  const list = useRecords(filtered, "batches");
  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <h2 className="page-title">Batch Management</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <input
              aria-label="Search"
              type="text"
              className="form-control"
              placeholder="Search batches..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button type="button" className="btn btn-primary text-nowrap" onClick={openCreate}>
              <IconPlus size={18} className="me-1" /> New Batch
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <Summary items={batches} label="batches" />
        {list.controls}
        <div className="table-responsive">
          <table className="table adaptive table-vcenter card-table">
            <thead>
              <tr>
                <th>Batch ID</th>
                <th>Batch Name</th>
                <th>Course Name</th>
                <th>Duration</th>
                <th>Assigned Trainer(s)</th>
                <th>Learners</th>
                <th>Status</th>
                <th className="w-1">Actions</th>
              </tr>
            </thead>
            <tbody>
              {list.rows.map((b) => (
                <tr key={b.id}>
                  <td data-label="Batch ID" className="text-muted">
                    {b.batch_code}
                  </td>
                  <td data-label="Batch Name" className="fw-semibold">
                    {b.batch_name}
                  </td>
                  <td data-label="Course Name">{b.course_name}</td>
                  <td data-label="Duration" className="small">
                    {b.start_date} → {b.end_date}
                  </td>
                  <td data-label="Assigned Trainer(s)">
                    {b.trainers.length === 0 ? (
                      <span className="text-muted">Unassigned</span>
                    ) : (
                      b.trainers.map((t) => (
                        <span key={t.id} className="badge bg-indigo-lt text-indigo me-1">
                          {t.full_name}
                        </span>
                      ))
                    )}
                  </td>
                  <td data-label="Learners">
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-secondary"
                      onClick={() => viewLearners(b).catch(reportError)}
                    >
                      <IconUsers size={15} className="me-1" />
                      {b.learner_count}
                    </button>
                  </td>
                  <td data-label="Status">
                    <StatusBadge status={b.status} />
                  </td>
                  <td data-label="Actions">
                    <div className="btn-list flex-nowrap">
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        aria-label={"Edit " + b.batch_name}
                        onClick={() => openEdit(b)}
                      >
                        <IconEdit size={15} />
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary"
                        onClick={() => toggleStatus(b).catch(reportError)}
                      >
                        {b.status === "Active" ? "Deactivate" : "Activate"}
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
        <Dialog label="Batches" close={() => setModalOpen(false)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">{editing ? "Update Batch" : "Create New Batch"}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setModalOpen(false)}
              />
            </div>
            <form onSubmit={saveBatch}>
              <div className="card-body">
                {error && (
                  <div role="alert" className="alert alert-danger">
                    {error}
                  </div>
                )}
                <div className="mb-3">
                  <label htmlFor="BatchesPage-0" className="form-label">
                    Batch Name
                  </label>
                  <input
                    id="BatchesPage-0"
                    type="text"
                    className="form-control"
                    placeholder="e.g. DIET Path-1 Batch-1"
                    value={form.batch_name}
                    onChange={(e) => setForm({ ...form, batch_name: e.target.value })}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label htmlFor="BatchesPage-1" className="form-label">
                    Course Name
                  </label>
                  <input
                    id="BatchesPage-1"
                    type="text"
                    className="form-control"
                    value={form.course_name}
                    onChange={(e) => setForm({ ...form, course_name: e.target.value })}
                    required
                  />
                </div>
                <div className="row">
                  <div className="col-md-6 mb-3">
                    <label htmlFor="BatchesPage-2" className="form-label">
                      Start Date
                    </label>
                    <input
                      id="BatchesPage-2"
                      type="date"
                      className="form-control"
                      value={form.start_date}
                      onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                      required
                    />
                  </div>
                  <div className="col-md-6 mb-3">
                    <label htmlFor="BatchesPage-3" className="form-label">
                      End Date
                    </label>
                    <input
                      id="BatchesPage-3"
                      type="date"
                      className="form-control"
                      value={form.end_date}
                      onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                      required
                    />
                  </div>
                </div>
                <div className="mb-3">
                  <label htmlFor="BatchesPage-4" className="form-label">
                    Batch Status
                  </label>
                  <select
                    id="BatchesPage-4"
                    className="form-select"
                    value={form.status}
                    onChange={(e) => setForm({ ...form, status: e.target.value as any })}
                  >
                    <option value="Active">Active</option>
                    <option value="Completed">Completed</option>
                    <option value="Inactive">Inactive</option>
                  </select>
                </div>
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Batch
                </button>
              </div>
            </form>
          </div>
        </Dialog>
      )}

      {learnersModal && (
        <Dialog label="Learners in" close={() => setLearnersModal(null)}>
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Learners in {learnersModal.batch.batch_name}</h3>
              <button
                type="button"
                aria-label="Close"
                className="btn-close ms-auto"
                onClick={() => setLearnersModal(null)}
              />
            </div>
            <div className="table-responsive">
              <table className="table adaptive table-vcenter card-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Mobile</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {learnersModal.learners.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="text-center text-muted py-3">
                        No learners assigned to this batch
                      </td>
                    </tr>
                  ) : (
                    learnersModal.learners.map((l) => (
                      <tr key={l.id}>
                        <td data-label="ID">{l.learner_code}</td>
                        <td data-label="Name">{l.full_name}</td>
                        <td data-label="Email">{l.email}</td>
                        <td data-label="Mobile">{l.mobile}</td>
                        <td data-label="Status">
                          <StatusBadge status={l.status} />
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}
