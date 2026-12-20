import type { Calculation } from "../components/AttendanceRate";
import { useEffect, useState } from "react";
import type { Batch, Learner, LeaveItem, UserRole } from "../types";
import { apiRequest } from "./client";

type BatchStats = Calculation & Pick<Batch, "batch_name" | "course_name" | "status" | "learner_count"> & {
  batch_id: number;
};
interface DailyTotals {
  total_learners: number;
  present_today: number;
  absent_today: number;
  pending_leaves: number;
}
interface DashboardData {
  admin: {
    summary: Calculation;
    today: { missing: number; unresolved: number };
    kpis: DailyTotals & {
      total_trainers: number;
      active_batches: number;
      on_leave_today: number;
      overall_attendance_percentage: number | null;
    };
    batch_stats: BatchStats[];
    trend: { date: string; present: number; late: number; absent: number; on_leave: number }[];
    recent_pending_leaves: Pick<
      LeaveItem,
      "id" | "learner_name" | "learner_code" | "batch_name" | "leave_type" | "from_date" | "to_date"
    >[];
  };
  trainer: {
    summary: Calculation;
    today: { missing: number; unresolved: number };
    kpis: DailyTotals & { assigned_batches: number; approved_leaves_today: number };
    batch_stats: BatchStats[];
    can_approve_leave: boolean;
  };
  learner: {
    learner: Pick<Learner, "learner_code" | "batch_name" | "course_name" | "full_name">;
    summary: Calculation & {
      total_working_days: number;
      countable_working_days: number | null;
      present_days: number;
      late_days: number;
      absent_days: number;
      approved_leave_days: number;
      pending_leave_applications: number;
    };
    recent_history: { id: number | null; date: string; status: string; remarks: string | null }[];
  };
}
export function useDashboard<R extends UserRole>(role: R) {
  const [data, setData] = useState<DashboardData[R] | null>(null);
  const [error, fail] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<DashboardData[R]>("/api/" + role + "/dashboard", { signal: controller.signal })
      .then(setData)
      .catch((e) => {
        if (!controller.signal.aborted) fail(e.message);
      });
    return () => controller.abort();
  }, [role]);
  return { data, error };
}
