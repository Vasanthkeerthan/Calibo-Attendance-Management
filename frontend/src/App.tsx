import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AdminAttendancePage } from "./pages/admin/AdminAttendancePage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminLeavesPage } from "./pages/admin/AdminLeavesPage";
import { BatchesPage } from "./pages/admin/BatchesPage";
import { HolidaysSettingsPage } from "./pages/admin/HolidaysSettingsPage";
import { LearnersPage } from "./pages/admin/LearnersPage";
import { TrainersPage } from "./pages/admin/TrainersPage";
import { ChangePasswordPage } from "./pages/common/ChangePasswordPage";
import { ForgotPasswordPage } from "./pages/common/ForgotPasswordPage";
import { LoginPage } from "./pages/common/LoginPage";
import { ProfilePage } from "./pages/common/ProfilePage";
import { ApplyLeavePage } from "./pages/learner/ApplyLeavePage";
import { LearnerCalendarPage } from "./pages/learner/LearnerCalendarPage";
import { LearnerDashboardPage } from "./pages/learner/LearnerDashboardPage";
import { LearnerLeavesPage } from "./pages/learner/LearnerLeavesPage";
import { ReportsPage } from "./pages/shared/ReportsPage";
import { MarkAttendancePage } from "./pages/trainer/MarkAttendancePage";
import { TrainerBatchesPage } from "./pages/trainer/TrainerBatchesPage";
import { TrainerDashboardPage } from "./pages/trainer/TrainerDashboardPage";
import { TrainerHistoryPage } from "./pages/trainer/TrainerHistoryPage";
import { TrainerLeavesPage } from "./pages/trainer/TrainerLeavesPage";
import type { UserRole } from "./types";

function RequireAuth({
  roles,
  children,
}: {
  roles?: UserRole[];
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-5 text-center">Loading session...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    return <Navigate to={`/${user.role}`} replace />;
  }
  return <>{children}</>;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-5 text-center">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={`/${user.role}`} replace />;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/" element={<HomeRedirect />} />

          <Route
            element={
              <RequireAuth>
                <Layout />
              </RequireAuth>
            }
          >
            {/* Common */}
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/change-password" element={<ChangePasswordPage />} />

            {/* Admin */}
            <Route path="/admin" element={<RequireAuth roles={["admin"]}><AdminDashboardPage /></RequireAuth>} />
            <Route path="/admin/batches" element={<RequireAuth roles={["admin"]}><BatchesPage /></RequireAuth>} />
            <Route path="/admin/trainers" element={<RequireAuth roles={["admin"]}><TrainersPage /></RequireAuth>} />
            <Route path="/admin/learners" element={<RequireAuth roles={["admin"]}><LearnersPage /></RequireAuth>} />
            <Route path="/admin/attendance" element={<RequireAuth roles={["admin"]}><AdminAttendancePage /></RequireAuth>} />
            <Route path="/admin/leaves" element={<RequireAuth roles={["admin"]}><AdminLeavesPage /></RequireAuth>} />
            <Route path="/admin/reports" element={<RequireAuth roles={["admin"]}><ReportsPage /></RequireAuth>} />
            <Route path="/admin/settings" element={<RequireAuth roles={["admin"]}><HolidaysSettingsPage /></RequireAuth>} />

            {/* Trainer */}
            <Route path="/trainer" element={<RequireAuth roles={["trainer"]}><TrainerDashboardPage /></RequireAuth>} />
            <Route path="/trainer/batches" element={<RequireAuth roles={["trainer"]}><TrainerBatchesPage /></RequireAuth>} />
            <Route path="/trainer/mark-attendance" element={<RequireAuth roles={["trainer"]}><MarkAttendancePage /></RequireAuth>} />
            <Route path="/trainer/history" element={<RequireAuth roles={["trainer"]}><TrainerHistoryPage /></RequireAuth>} />
            <Route path="/trainer/leaves" element={<RequireAuth roles={["trainer"]}><TrainerLeavesPage /></RequireAuth>} />
            <Route path="/trainer/reports" element={<RequireAuth roles={["trainer"]}><ReportsPage /></RequireAuth>} />

            {/* Learner */}
            <Route path="/learner" element={<RequireAuth roles={["learner"]}><LearnerDashboardPage /></RequireAuth>} />
            <Route path="/learner/calendar" element={<RequireAuth roles={["learner"]}><LearnerCalendarPage /></RequireAuth>} />
            <Route path="/learner/apply-leave" element={<RequireAuth roles={["learner"]}><ApplyLeavePage /></RequireAuth>} />
            <Route path="/learner/leaves" element={<RequireAuth roles={["learner"]}><LearnerLeavesPage /></RequireAuth>} />
          </Route>

          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
