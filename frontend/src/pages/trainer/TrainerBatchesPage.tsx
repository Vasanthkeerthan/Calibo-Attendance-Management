import { useEffect, useState } from "react";
import { IconUsers } from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import type { Batch } from "../../types";

export function TrainerBatchesPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<Batch | null>(null);
  const [learners, setLearners] = useState<any[]>([]);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches").then((bs) => {
      setBatches(bs);
      if (bs[0]) loadLearners(bs[0]);
    });
  }, []);

  const loadLearners = async (batch: Batch) => {
    setSelectedBatch(batch);
    const res = await apiRequest<any[]>(`/api/batches/${batch.id}/learners`);
    setLearners(res);
  };

  return (
    <>
      <div className="page-header mb-3">
        <h2 className="page-title">My Assigned Batches & Learner Roster</h2>
      </div>

      <div className="row row-cards">
        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Assigned Batches</h3>
            </div>
            <div className="list-group list-group-flush">
              {batches.map((b) => (
                <button
                  type="button"
                  key={b.id}
                  onClick={() => loadLearners(b)}
                  className={`list-group-item list-group-item-action d-flex justify-content-between align-items-center ${
                    selectedBatch?.id === b.id ? "active" : ""
                  }`}
                >
                  <div>
                    <div className="fw-semibold">{b.batch_name}</div>
                    <div className={`small ${selectedBatch?.id === b.id ? "text-white-50" : "text-muted"}`}>
                      {b.course_name} • {b.start_date} → {b.end_date}
                    </div>
                  </div>
                  <span className="badge bg-blue-lt text-blue">
                    <IconUsers size={14} className="me-1" />
                    {b.learner_count}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">
                {selectedBatch ? `Learners — ${selectedBatch.batch_name}` : "Batch Learners"}
              </h3>
            </div>
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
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
                  {learners.map((l) => (
                    <tr key={l.id}>
                      <td>{l.learner_code}</td>
                      <td className="fw-semibold">{l.full_name}</td>
                      <td>{l.email}</td>
                      <td>{l.mobile}</td>
                      <td><StatusBadge status={l.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
