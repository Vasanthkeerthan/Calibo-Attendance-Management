import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  IconCalendarEvent,
  IconChecklist,
  IconUserCheck,
  IconUserOff,
  IconUsers,
  IconUsersGroup,
} from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { StatusBadge } from "../../components/StatusBadge";

export function TrainerDashboardPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/api/trainer/dashboard")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="text-center py-5">Loading dashboard...</div>;

  const { kpis, batch_stats } = data;
  const cards = [
    { label: "Assigned Batches", value: kpis.assigned_batches, icon: <IconUsersGroup size={20} />, color: "bg-blue-lt text-blue" },
    { label: "Total Learners", value: kpis.total_learners, icon: <IconUsers size={20} />, color: "bg-indigo-lt text-indigo" },
    { label: "Present Today", value: kpis.present_today, icon: <IconUserCheck size={20} />, color: "bg-green-lt text-green" },
    { label: "Absent Today", value: kpis.absent_today, icon: <IconUserOff size={20} />, color: "bg-red-lt text-red" },
    { label: "Approved Leaves Today", value: kpis.approved_leaves_today, icon: <IconCalendarEvent size={20} />, color: "bg-azure-lt text-azure" },
    { label: "Pending Leave Requests", value: kpis.pending_leaves, icon: <IconChecklist size={20} />, color: "bg-yellow-lt text-yellow" },
  ];

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center">
          <div className="col">
            <div className="page-pretitle">Trainer Portal</div>
            <h2 className="page-title">Trainer Dashboard</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <Link to="/trainer/mark-attendance" className="btn btn-primary">
              Mark Today's Attendance
            </Link>
            <Link to="/trainer/leaves" className="btn btn-outline-primary">
              Review Leaves
            </Link>
          </div>
        </div>
      </div>

      <div className="row row-cards mb-4">
        {cards.map((c) => (
          <div className="col-sm-6 col-lg-4" key={c.label}>
            <div className="card card-sm">
              <div className="card-body">
                <div className="row align-items-center">
                  <div className="col-auto">
                    <span className={`avatar ${c.color}`}>{c.icon}</span>
                  </div>
                  <div className="col">
                    <div className="h2 m-0">{c.value}</div>
                    <div className="text-muted small">{c.label}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="row row-cards">
        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Assigned Batch Attendance %</h3>
            </div>
            <div className="card-body">
              <ApexChart
                type="bar"
                height={260}
                options={{
                  xaxis: { categories: batch_stats.map((b: any) => b.batch_name) },
                  yaxis: { max: 100 },
                  colors: ["#206bc4"],
                }}
                series={[
                  {
                    name: "Attendance %",
                    data: batch_stats.map((b: any) => b.attendance_percentage),
                  },
                ]}
              />
            </div>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">My Assigned Batches</h3>
            </div>
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Learners</th>
                    <th>Attendance %</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batch_stats.map((b: any) => (
                    <tr key={b.batch_id}>
                      <td>
                        <div className="fw-semibold">{b.batch_name}</div>
                        <div className="text-muted small">{b.course_name}</div>
                      </td>
                      <td>{b.learner_count}</td>
                      <td className="fw-bold">{b.attendance_percentage}%</td>
                      <td><StatusBadge status={b.status} /></td>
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
