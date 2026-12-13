import React, { useEffect, useState } from "react";
import {
  IconArrowsExchange,
  IconDownload,
  IconEdit,
  IconPlus,
  IconUpload,
} from "@tabler/icons-react";
import { apiRequest, downloadFile } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import type { Batch, Learner } from "../../types";

export function LearnersPage() {
  const [learners, setLearners] = useState<Learner[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [filterBatch, setFilterBatch] = useState("");
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Learner | null>(null);
  const [transferModal, setTransferModal] = useState<Learner | null>(null);
  const [transferHistory, setTransferHistory] = useState<any[]>([]);
  const [targetBatchId, setTargetBatchId] = useState("");
  const [importModalOpen, setImportModalOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<any>(null);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    mobile: "",
    password: "",
    joining_date: new Date().toISOString().slice(0, 10),
    batch_id: "",
  });
  const [error, setError] = useState("");

  const load = async () => {
    const [lrns, bs] = await Promise.all([
      apiRequest<Learner[]>(`/api/learners${filterBatch ? `?batch_id=${filterBatch}` : ""}`),
      apiRequest<Batch[]>("/api/batches"),
    ]);
    setLearners(lrns);
    setBatches(bs);
  };

  useEffect(() => {
    load();
  }, [filterBatch]);

  const openCreate = () => {
    setEditing(null);
    setForm({
      full_name: "",
      email: "",
      mobile: "",
      password: "",
      joining_date: new Date().toISOString().slice(0, 10),
      batch_id: batches[0]?.id?.toString() || "",
    });
    setError("");
    setModalOpen(true);
  };

  const openEdit = (l: Learner) => {
    setEditing(l);
    setForm({
      full_name: l.full_name,
      email: l.email,
      mobile: l.mobile,
      password: "",
      joining_date: l.joining_date,
      batch_id: l.batch_id?.toString() || "",
    });
    setError("");
    setModalOpen(true);
  };

  const saveLearner = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editing) {
        await apiRequest(`/api/learners/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify({
            full_name: form.full_name,
            email: form.email,
            mobile: form.mobile,
            joining_date: form.joining_date,
          }),
        });
      } else {
        await apiRequest("/api/learners", {
          method: "POST",
          body: JSON.stringify({
            ...form,
            batch_id: form.batch_id ? Number(form.batch_id) : null,
          }),
        });
      }
      setModalOpen(false);
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const openTransfer = async (l: Learner) => {
    setTransferModal(l);
    setTargetBatchId("");
    setError("");
    const history = await apiRequest<any[]>(`/api/learners/${l.id}/batch-history`);
    setTransferHistory(history);
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transferModal || !targetBatchId) return;
    setError("");
    try {
      await apiRequest(`/api/learners/${transferModal.id}/transfer-batch`, {
        method: "POST",
        body: JSON.stringify({ batch_id: Number(targetBatchId) }),
      });
      setTransferModal(null);
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleStatus = async (l: Learner) => {
    const next = l.status === "Active" ? "Inactive" : "Active";
    await apiRequest(`/api/learners/${l.id}`, {
      method: "PUT",
      body: JSON.stringify({ status: next }),
    });
    load();
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;
    const fd = new FormData();
    fd.append("file", importFile);
    const res = await apiRequest("/api/learners/import", { method: "POST", body: fd });
    setImportResult(res);
    load();
  };

  const filtered = learners.filter(
    (l) =>
      l.full_name.toLowerCase().includes(search.toLowerCase()) ||
      l.learner_code.toLowerCase().includes(search.toLowerCase()) ||
      l.email.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <h2 className="page-title">Learner Management</h2>
          </div>
          <div className="col-auto ms-auto d-flex flex-wrap gap-2">
            <input
              type="text"
              className="form-control w-auto"
              placeholder="Search learners..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="form-select w-auto"
              value={filterBatch}
              onChange={(e) => setFilterBatch(e.target.value)}
            >
              <option value="">All Batches</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_name}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-outline-secondary"
              onClick={() => {
                setImportResult(null);
                setImportModalOpen(true);
              }}
            >
              <IconUpload size={16} className="me-1" /> Import Excel/CSV
            </button>
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <IconPlus size={18} className="me-1" /> Register Learner
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="table-responsive">
          <table className="table table-vcenter card-table">
            <thead>
              <tr>
                <th>Learner ID</th>
                <th>Full Name</th>
                <th>Email / Mobile</th>
                <th>Batch & Course</th>
                <th>Joining Date</th>
                <th>Status</th>
                <th className="w-1">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((l) => (
                <tr key={l.id}>
                  <td className="text-muted">{l.learner_code}</td>
                  <td className="fw-semibold">{l.full_name}</td>
                  <td>
                    <div>{l.email}</div>
                    <div className="text-muted small">{l.mobile}</div>
                  </td>
                  <td>
                    <div className="fw-medium">{l.batch_name || "Unassigned"}</div>
                    <div className="text-muted small">{l.course_name || "-"}</div>
                  </td>
                  <td>{l.joining_date}</td>
                  <td><StatusBadge status={l.status} /></td>
                  <td>
                    <div className="btn-list flex-nowrap">
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => openEdit(l)}
                        title="Edit Learner"
                      >
                        <IconEdit size={15} />
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-info"
                        onClick={() => openTransfer(l)}
                        title="Transfer Batch"
                      >
                        <IconArrowsExchange size={15} className="me-1" /> Transfer
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary"
                        onClick={() => toggleStatus(l)}
                      >
                        {l.status === "Active" ? "Deactivate" : "Activate"}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create/Edit Modal */}
      {modalOpen && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">{editing ? "Update Learner" : "Register Learner"}</h3>
              <button type="button" className="btn-close" onClick={() => setModalOpen(false)} />
            </div>
            <form onSubmit={saveLearner}>
              <div className="card-body">
                {error && <div className="alert alert-danger">{error}</div>}
                <div className="mb-3">
                  <label className="form-label">Full Name</label>
                  <input
                    type="text"
                    className="form-control"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label className="form-label">Email</label>
                  <input
                    type="email"
                    className="form-control"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    required
                  />
                </div>
                <div className="row">
                  <div className="col-md-6 mb-3">
                    <label className="form-label">Mobile</label>
                    <input
                      type="text"
                      className="form-control"
                      value={form.mobile}
                      onChange={(e) => setForm({ ...form, mobile: e.target.value })}
                      required
                    />
                  </div>
                  <div className="col-md-6 mb-3">
                    <label className="form-label">Joining Date</label>
                    <input
                      type="date"
                      className="form-control"
                      value={form.joining_date}
                      onChange={(e) => setForm({ ...form, joining_date: e.target.value })}
                      required
                    />
                  </div>
                </div>
                {!editing && (
                  <div className="row">
                    <div className="col-md-6 mb-3">
                      <label className="form-label">Initial Password</label>
                      <input
                        type="password"
                        className="form-control"
                        value={form.password}
                        onChange={(e) => setForm({ ...form, password: e.target.value })}
                        minLength={6}
                        required
                      />
                    </div>
                    <div className="col-md-6 mb-3">
                      <label className="form-label">Assign Batch</label>
                      <select
                        className="form-select"
                        value={form.batch_id}
                        onChange={(e) => setForm({ ...form, batch_id: e.target.value })}
                      >
                        <option value="">Unassigned</option>
                        {batches.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.batch_name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                )}
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Save Learner
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Transfer Batch Modal */}
      {transferModal && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Transfer Batch — {transferModal.full_name}</h3>
              <button type="button" className="btn-close" onClick={() => setTransferModal(null)} />
            </div>
            <form onSubmit={handleTransfer}>
              <div className="card-body">
                {error && <div className="alert alert-danger">{error}</div>}
                <div className="alert alert-info small">
                  Historical attendance records from previous batches are automatically preserved.
                </div>
                <div className="mb-3">
                  <label className="form-label">Target Batch</label>
                  <select
                    className="form-select"
                    value={targetBatchId}
                    onChange={(e) => setTargetBatchId(e.target.value)}
                    required
                  >
                    <option value="">Select new batch...</option>
                    {batches
                      .filter((b) => b.id !== transferModal.batch_id)
                      .map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.batch_name} ({b.course_name})
                        </option>
                      ))}
                  </select>
                </div>

                <h4 className="mt-4">Batch Assignment History</h4>
                <table className="table table-sm">
                  <thead>
                    <tr>
                      <th>Batch</th>
                      <th>Assigned</th>
                      <th>Ended</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {transferHistory.map((h) => (
                      <tr key={h.id}>
                        <td>{h.batch_name}</td>
                        <td>{h.assigned_date}</td>
                        <td>{h.end_date || "-"}</td>
                        <td>
                          <StatusBadge status={h.is_active ? "Active" : "Completed"} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setTransferModal(null)}>
                  Close
                </button>
                <button type="submit" className="btn btn-primary">
                  Confirm Transfer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bulk Import Modal */}
      {importModalOpen && (
        <div className="modal-backdrop-custom">
          <div className="modal-dialog-custom card shadow-lg">
            <div className="card-header">
              <h3 className="card-title">Import Learners (Excel / CSV)</h3>
              <button type="button" className="btn-close" onClick={() => setImportModalOpen(false)} />
            </div>
            <form onSubmit={handleImport}>
              <div className="card-body">
                <p className="text-muted small">
                  Upload an <code>.xlsx</code> or <code>.csv</code> file using our template columns:
                  <code> full_name, email, mobile, batch_name, joining_date, password</code>.
                </p>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-primary mb-3"
                  onClick={() => downloadFile("/api/learners/import-template", "learner_import_template.xlsx")}
                >
                  <IconDownload size={15} className="me-1" /> Download Template (.xlsx)
                </button>
                <input
                  type="file"
                  accept=".xlsx,.csv"
                  className="form-control"
                  onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                  required
                />
                {importResult && (
                  <div className="alert alert-info mt-3 mb-0">
                    <div>Created: <strong>{importResult.created}</strong> learner(s)</div>
                    {importResult.errors?.length > 0 && (
                      <ul className="mb-0 mt-1 small">
                        {importResult.errors.map((err: string, i: number) => (
                          <li key={i}>{err}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
              <div className="card-footer d-flex justify-content-end gap-2">
                <button type="button" className="btn btn-secondary" onClick={() => setImportModalOpen(false)}>
                  Close
                </button>
                <button type="submit" className="btn btn-primary">
                  Upload & Import
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
