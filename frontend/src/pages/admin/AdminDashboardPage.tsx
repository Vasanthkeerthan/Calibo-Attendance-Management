import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  IconCalendarEvent,
  IconCheck,
  IconPercentage,
  IconUsers,
  IconUsersGroup,
  IconUserCheck,
  IconUserOff,
  IconChalkboard,
} from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { StatusBadge } from "../../components/StatusBadge";

export function AdminDashboardPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/api/admin/dashboard")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="text-center py-5">Loading dashboard...</div>;

  const { kpis, batch_stats, trend, recent_pending_leaves } = data;

  const statCards = [
    { label: "Total Learners", value: kpis.total_learners, icon: <IconUsers size={20} />, color: "bg-blue-lt text-blue" },
    { label: "Total Trainers", value: kpis.total_trainers, icon: <IconChalkboard size={20} />, color: "bg-indigo-lt text-indigo" },
    { label: "Active Batches", value: kpis.active_batches, icon: <IconUsersGroup size={20} />, color: "bg-purple-lt text-purple" },
    { label: "Academy Attendance", value: `${kpis.overall_attendance_percentage}%`, icon: <IconPercentage size={20} />, color: "bg-green-lt text-green" },
    { label: "Present Today", value: kpis.present_today, icon: <IconUserCheck size={20} />, color: "bg-teal-lt text-teal" },
    { label: "Absent Today", value: kpis.absent_today, icon: <IconUserOff size={20} />, color: "bg-red-lt text-red" },
    { label: "On Approved Leave Today", value: kpis.on_leave_today, icon: <IconCalendarEvent size={20} />, color: "bg-azure-lt text-azure" },
    { label: "Pending Leave Requests", value: kpis.pending_leaves, icon: <IconCheck size={20} />, color: "bg-yellow-lt text-yellow" },
  ];

  return (
    <>
      <div className="page-header d-print-none mb-3">
        <div className="row align-items-center">
          <div className="col">
            <div className="page-pretitle">Overview</div>
            <h2 className="page-title">Admin Dashboard</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <Link to="/admin/batches" className="btn btn-outline-primary">
              Manage Batches
            </Link>
            <Link to="/admin/reports" className="btn btn-primary">
              View Reports
            </Link>
          </div>
        </div>
      </div>

      {/* 8 KPI Cards */}
      <div className="row row-cards mb-4">
        {statCards.map((card) => (
          <div className="col-sm-6 col-lg-3" key={card.label}>
            <div className="card card-sm">
              <div className="card-body">
                <div className="row align-items-center">
                  <div className="col-auto">
                    <span className={`avatar ${card.color}`}>{card.icon}</span>
                  </div>
                  <div className="col">
                    <div className="font-weight-medium h2 m-0">{card.value}</div>
                    <div className="text-muted small">{card.label}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="row row-cards mb-4">
        <div className="col-lg-6">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Batch-wise Attendance % (Last 30 Days)</h3>
            </div>
            <div className="card-body">
              <ApexChart
                type="bar"
                height={280}
                options={{
                  xaxis: { categories: batch_stats.map((b: any) => b.batch_name) },
                  yaxis: { max: 100, title: { text: "Attendance %" } },
                  colors: ["#206bc4"],
                  plotOptions: { bar: { borderRadius: 4, columnWidth: "48%" } },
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
              <h3 className="card-title">Recent Daily Attendance Trend</h3>
            </div>
            <div className="card-body">
              <ApexChart
                type="area"
                height={280}
                options={{
                  xaxis: { categories: trend.map((t: any) => t.date) },
                  colors: ["#2fb344", "#f59f00", "#d63939", "#206bc4"],
                  stroke: { curve: "smooth", width: 2 },
                  dataLabels: { enabled: false },
                }}
                series={[
                  { name: "Present", data: trend.map((t: any) => t.present) },
                  { name: "Late", data: trend.map((t: any) => t.late) },
                  { name: "Absent", data: trend.map((t: any) => t.absent) },
                  { name: "On Leave", data: trend.map((t: any) => t.on_leave) },
                ]}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Pending Leaves & Batch Overview */}
      <div className="row row-cards">
        <div className="col-lg-7">
          <div className="card">
            <div className="card-header d-flex justify-content-between align-items-center">
              <h3 className="card-title m-0">Pending Leave Applications</h3>
              <Link to="/admin/leaves" className="btn btn-sm btn-outline-primary">
                Review All
              </Link>
            </div>
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Learner</th>
                    <th>Batch</th>
                    <th>Dates</th>
                    <th>Type</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_pending_leaves.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="text-center text-muted py-4">
                        No pending leave requests
                      </td>
                    </tr>
                  ) : (
                    recent_pending_leaves.map((lv: any) => (
                      <tr key={lv.id}>
                        <td>
                          <div className="fw-semibold">{lv.learner_name}</div>
                          <div className="text-muted small">{lv.learner_code}</div>
                        </td>
                        <td>{lv.batch_name}</td>
                        <td className="small">
                          {lv.from_date} to {lv.to_date}
                        </td>
                        <td>
                          <span className="badge bg-yellow-lt text-yellow">{lv.leave_type}</span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title m-0">Active Batches</h3>
            </div>
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Batch</th>
                    <th>Learners</th>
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
