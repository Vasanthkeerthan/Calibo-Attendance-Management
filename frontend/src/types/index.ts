export type UserRole = "admin" | "trainer" | "learner";

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  full_name: string;
  mobile?: string | null;
  code?: string | null;
  trainer_id?: number | null;
  learner_id?: number | null;
  active_batch_id?: number | null;
  active_batch_name?: string | null;
  course_name?: string | null;
}

export interface Batch {
  id: number;
  batch_code: string;
  batch_name: string;
  course_name: string;
  start_date: string;
  end_date: string;
  status: "Active" | "Completed" | "Inactive";
  learner_count: number;
  trainers: { id: number; trainer_code: string; full_name: string }[];
}

export interface Trainer {
  id: number;
  user_id: number;
  trainer_code: string;
  full_name: string;
  email: string;
  username: string;
  mobile: string;
  status: "Active" | "Inactive";
  batches: { id: number; batch_code: string; batch_name: string }[];
}

export interface Learner {
  id: number;
  user_id: number;
  learner_code: string;
  full_name: string;
  email: string;
  username: string;
  mobile: string;
  joining_date: string;
  status: "Active" | "Inactive";
  batch_id: number | null;
  batch_name: string | null;
  course_name: string | null;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  type: string;
  reference_id?: number | null;
  is_read: boolean;
  created_at: string;
}

export interface LeaveItem {
  id: number;
  learner_id: number;
  learner_code: string;
  learner_name: string;
  batch_id: number;
  batch_name: string;
  leave_type: "Full Day" | "Half Day";
  from_date: string;
  to_date: string;
  reason: string;
  has_attachment: boolean;
  status: "Pending" | "Approved" | "Rejected" | "Cancelled";
  submitted_at: string;
  latest_remarks?: string | null;
  acted_by?: string | null;
  approval_history: {
    id: number;
    action: string;
    remarks?: string | null;
    acted_by: string;
    acted_at: string;
  }[];
}
