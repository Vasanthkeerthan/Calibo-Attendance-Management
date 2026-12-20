import {
  IconCalendarEvent,
  IconCheck,
  IconClock,
  IconFlame,
  IconInfoCircle,
  IconSparkles,
  IconUserOff,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../../api/client";
import { ApexChart } from "../../components/ApexChart";
import { AttendanceHeatmap } from "../../components/AttendanceHeatmap";
import { CalculationNote } from "../../components/AttendanceRate";
import { Hero, Tile } from "../../components/Overview";
import { Failure, Loading } from "../../components/Workspace";

export function CommitmentPage() {
  const [data, setData] = useState<any>(null);
  const [heatmap, setHeatmap] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      apiRequest("/api/intelligence/commitment"),
      apiRequest("/api/intelligence/heatmap?days=90"),
    ])
      .then(([c, h]) => {
        if (active) {
          setData(c);
          setHeatmap(h);
        }
      })
      .catch((e: any) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, []);

  if (error) return <Failure message={error} />;
  if (!data || !heatmap) return <Loading />;

  const { summary, streak, punctuality, monthly_consistency, encouragement, aspiration_notice } = data;

  return (
    <>
      <div className="page-header mb-3">
        <div className="row align-items-center g-2">
          <div className="col">
            <div className="page-pretitle">Personal Attendance Commitment</div>
            <h1 className="page-title">Consistency & Progress</h1>
          </div>
          <div className="col-auto ms-auto d-flex gap-2">
            <Link to="/learner/calendar" className="btn btn-outline-primary">
              Monthly Calendar
            </Link>
            <Link to="/learner/apply-leave" className="btn btn-primary">
              Request Leave
            </Link>
          </div>
        </div>
      </div>

      <div className="alert alert-success d-flex align-items-start gap-2 mb-3">
        <IconSparkles size={20} className="flex-shrink-0 mt-1" />
        <div>
          <div className="fw-semibold">{encouragement}</div>
          <small className="d-block mt-1">{aspiration_notice}</small>
        </div>
      </div>

      <div className="bento mb-4">
        <Hero title="Verified attendance" rate={summary.attendance_percentage}>
          <p><CalculationNote value={summary} /></p>
          <p>
            <IconFlame size={16} className="me-1" />
            Current attended streak: <b>{streak.current_streak}</b> day(s)
          </p>
          <p>Best attended streak: <b>{streak.longest_streak}</b> day(s)</p>
          <p className="small mb-0">
            Punctuality: <b>{punctuality.on_time_rate == null ? "N/A" : `${punctuality.on_time_rate}%`}</b> on-time
          </p>
        </Hero>
        <Tile label="Present days" value={summary.present_days} tone="green" icon={<IconCheck />} />
        <Tile label="Late days" value={summary.late_days} tone="amber" icon={<IconClock />} />
        <Tile label="Recorded absences" value={summary.absent_days} tone="red" icon={<IconUserOff />} />
        <Tile label="Approved leave" value={summary.approved_leave_days} tone="blue" icon={<IconCalendarEvent />} />
      </div>

      <div className="row row-cards mb-4">
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Monthly Consistency (Last 6 Months)</h2>
            </div>
            <div className="card-body">
              {monthly_consistency.length === 0 ? (
                <p className="text-muted mb-0">No monthly records available yet.</p>
              ) : (
                <ApexChart
                  type="bar"
                  height={260}
                  options={{
                    xaxis: { categories: monthly_consistency.map((m: any) => m.label) },
                    yaxis: { min: 0, max: 100 },
                    colors: ["#10b981"],
                    plotOptions: { bar: { borderRadius: 6, columnWidth: "46%" } },
                    dataLabels: { enabled: false },
                  }}
                  series={[{ name: "Attendance %", data: monthly_consistency.map((m: any) => m.attendance_percentage) }]}
                />
              )}
            </div>
          </div>
        </div>
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header">
              <h2 className="card-title">Personal 90-Day Heatmap</h2>
            </div>
            <div className="card-body">
              <AttendanceHeatmap days={heatmap.days} legend={heatmap.legend} title="Last 90 days" />
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-body d-flex align-items-start gap-2 text-muted small">
          <IconInfoCircle size={18} className="flex-shrink-0 mt-1" />
          <div>
            <div><strong>How streaks work:</strong> {streak.note}</div>
            <div className="mt-1"><strong>Upcoming sessions:</strong> {data.upcoming_classes_note}</div>
          </div>
        </div>
      </div>
    </>
  );
}

