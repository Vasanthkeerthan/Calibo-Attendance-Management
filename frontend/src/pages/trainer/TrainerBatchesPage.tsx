import { IconUsers } from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import { apiRequest } from "../../api/client";
import { useRecords } from "../../components/Records";
import { StatusBadge } from "../../components/StatusBadge";
import { reportError } from "../../components/Workspace";
import type { Batch } from "../../types";

export function TrainerBatchesPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<Batch | null>(null);
  const [learners, setLearners] = useState<any[]>([]);

  useEffect(() => {
    apiRequest<Batch[]>("/api/batches")
      .then((bs) => {
        setBatches(bs);
        if (bs[0]) loadLearners(bs[0]).catch(reportError);
      })
      .catch(reportError);
  }, []);

  const loadLearnersId = useRef(0);
  const loadLearners = async (batch: Batch) => {
    const version = ++loadLearnersId.current;
    setSelectedBatch(batch);
    setLearners([]);
    const res = await apiRequest<any[]>(`/api/batches/${batch.id}/learners`);
    if (version !== loadLearnersId.current) return;
    setLearners(res);
  };

  const list = useRecords(learners, "learners", (r) => [r.full_name, r.learner_code, r.email].join(" "));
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
                  onClick={() => loadLearners(b).catch(reportError)}
                  className={`list-group-item list-group-item-action d-flex justify-content-between align-items-center ${
                    selectedBatch?.id === b.id ? "active" : ""
                  }`}
                >
                  <div>
                    <div className="fw-semibold">{b.batch_name}</div>
                    <div className={`small ${selectedBatch?.id === b.id ? "text-muted" : "text-muted"}`}>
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
            {list.controls}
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
                  {list.rows.map((l) => (
                    <tr key={l.id}>
                      <td data-label="ID">{l.learner_code}</td>
                      <td data-label="Name" className="fw-semibold">
                        {l.full_name}
                      </td>
                      <td data-label="Email">{l.email}</td>
                      <td data-label="Mobile">{l.mobile}</td>
                      <td data-label="Status">
                        <StatusBadge status={l.status} />
                      </td>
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
