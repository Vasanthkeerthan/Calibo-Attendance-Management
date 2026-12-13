import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  IconCalendarEvent,
  IconCalendarStats,
  IconCheck,
  IconClock,
  IconPercentage,
  IconUserOff,
} from "@tabler/icons-react";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { StatusBadge } from "../../components/StatusBadge";

export function LearnerDashboardPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/api/learner/dashboard")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="text-center py-5">Loading dashboard...</div>;

  const { learner, summary, recent_history } = data;
  const cards = [
    { label: "Current Attendance %", value: `${summary.attendance_percentage}%`, icon: <IconPercentage size={20} />, color: "bg-primary-lt text-primary" },
    { label: "Total Working Days", value: summary.total_working_days, icon: <IconCalendarStats size={20} />, color: "bg-indigo-lt text-indigo" },
    { label: "Present Days", value: summary.present_days, icon: <IconCheck size={20} />, color: "bg-green-lt text-green" },
    { label: "Late Days", value: summary.late_days, icon: <IconClock size={20} />, color: "bg-yellow-lt text-yellow" },
    { label: "Absent Days", value: summary.absent_days, icon: <IconUserOff size={20} />, color: "bg-red-lt text-red" },
    { label: "Approved Leave Days", value: summary.approved_leave_days, icon: <IconCalendarEvent size={20} />, color: "bg-blue-lt text-blue" },
  ];

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">
              {learner.learner_code} • {learner.batch_name} ({learner.course_name})
            </div>
            <h2 className="page-title">Welcome, {learner.full_name}</h2>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <Link to="/learner/calendar" className="btn btn-outline-primary">
              Attendance Calendar
            </Link>
            <Link to="/learner/apply-leave" className="btn btn-primary">
              Apply for Leave ({summary.pending_leave_applications} Pending)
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
        <div className="col-lg-5">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Attendance Breakdown</h3>
            </div>
            <div className="card-body">
              <ApexChart
                type="donut"
                height={260}
                options={{
                  labels: ["Present", "Late", "Absent", "Approved Leave"],
                  colors: ["#2fb344", "#f59f00", "#d63939", "#206bc4"],
                  legend: { position: "bottom" },
                }}
                series={[
                  summary.present_days,
                  summary.late_days,
                  summary.absent_days,
                  summary.approved_leave_days,
                ]}
              />
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          <div className="card">
            <div className="card-header d-flex justify-content-between align-items-center">
              <h3 className="card-title m-0">Recent Attendance History</h3>
              <Link to="/learner/calendar" className="btn btn-sm btn-outline-primary">
                Full Calendar
              </Link>
            </div>
            <div className="table-responsive">
              <table className="table table-vcenter card-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Remarks</th>
                  </tr>
                </thead>
                <tbody>
                  {recent_history.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="text-center text-muted py-4">
                        No attendance records yet
                      </td>
                    </tr>
                  ) : (
                    recent_history.map((r: any) => (
                      <tr key={r.id}>
                        <td>{r.date}</td>
                        <td><StatusBadge status={r.status} /></td>
                        <td className="small text-muted">{r.remarks || "-"}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
