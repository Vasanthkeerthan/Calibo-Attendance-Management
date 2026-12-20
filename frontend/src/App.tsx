import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Loading } from "./components/Workspace";
import { AuthProvider, useAuth } from "./context/AuthContext";
import type { UserRole } from "./types";
const AdminAttendancePage = React.lazy(() =>
  import("./pages/admin/AdminAttendancePage").then((module) => ({ default: module.AdminAttendancePage })),
);
const AdminDashboardPage = React.lazy(() =>
  import("./pages/admin/AdminDashboardPage").then((module) => ({ default: module.AdminDashboardPage })),
);
const AdminLeavesPage = React.lazy(() =>
  import("./pages/admin/AdminLeavesPage").then((module) => ({ default: module.AdminLeavesPage })),
);
const BatchesPage = React.lazy(() =>
  import("./pages/admin/BatchesPage").then((module) => ({ default: module.BatchesPage })),
);
const HolidaysSettingsPage = React.lazy(() =>
  import("./pages/admin/HolidaysSettingsPage").then((module) => ({ default: module.HolidaysSettingsPage })),
);
const LearnersPage = React.lazy(() =>
  import("./pages/admin/LearnersPage").then((module) => ({ default: module.LearnersPage })),
);
const TrainersPage = React.lazy(() =>
  import("./pages/admin/TrainersPage").then((module) => ({ default: module.TrainersPage })),
);
const ChangePasswordPage = React.lazy(() =>
  import("./pages/common/ChangePasswordPage").then((module) => ({ default: module.ChangePasswordPage })),
);
const ForgotPasswordPage = React.lazy(() =>
  import("./pages/common/ForgotPasswordPage").then((module) => ({ default: module.ForgotPasswordPage })),
);
const LoginPage = React.lazy(() =>
  import("./pages/common/LoginPage").then((module) => ({ default: module.LoginPage })),
);
const ProfilePage = React.lazy(() =>
  import("./pages/common/ProfilePage").then((module) => ({ default: module.ProfilePage })),
);
const ApplyLeavePage = React.lazy(() =>
  import("./pages/learner/ApplyLeavePage").then((module) => ({ default: module.ApplyLeavePage })),
);
const LearnerCalendarPage = React.lazy(() =>
  import("./pages/learner/LearnerCalendarPage").then((module) => ({ default: module.LearnerCalendarPage })),
);
const LearnerDashboardPage = React.lazy(() =>
  import("./pages/learner/LearnerDashboardPage").then((module) => ({ default: module.LearnerDashboardPage })),
);
const LearnerLeavesPage = React.lazy(() =>
  import("./pages/learner/LearnerLeavesPage").then((module) => ({ default: module.LearnerLeavesPage })),
);
const ReportsPage = React.lazy(() =>
  import("./pages/shared/ReportsPage").then((module) => ({ default: module.ReportsPage })),
);
const IntelligencePage = React.lazy(() =>
  import("./pages/shared/IntelligencePage").then((module) => ({ default: module.IntelligencePage })),
);
const Learner360Page = React.lazy(() =>
  import("./pages/shared/Learner360Page").then((module) => ({ default: module.Learner360Page })),
);
const CommitmentPage = React.lazy(() =>
  import("./pages/learner/CommitmentPage").then((module) => ({ default: module.CommitmentPage })),
);
const OperationsPage = React.lazy(() =>
  import("./pages/shared/OperationsPage").then((module) => ({ default: module.OperationsPage })),
);
const MarkAttendancePage = React.lazy(() =>
  import("./pages/trainer/MarkAttendancePage").then((module) => ({ default: module.MarkAttendancePage })),
);
const TrainerBatchesPage = React.lazy(() =>
  import("./pages/trainer/TrainerBatchesPage").then((module) => ({ default: module.TrainerBatchesPage })),
);
const TrainerDashboardPage = React.lazy(() =>
  import("./pages/trainer/TrainerDashboardPage").then((module) => ({ default: module.TrainerDashboardPage })),
);
const TrainerHistoryPage = React.lazy(() =>
  import("./pages/trainer/TrainerHistoryPage").then((module) => ({ default: module.TrainerHistoryPage })),
);
const TrainerLeavesPage = React.lazy(() =>
  import("./pages/trainer/TrainerLeavesPage").then((module) => ({ default: module.TrainerLeavesPage })),
);

function RequireAuth({ roles, children }: { roles?: UserRole[]; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    return <Navigate to={`/${user.role}`} replace />;
  }
  return <>{children}</>;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={`/${user.role}`} replace />;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <React.Suspense fallback={<Loading />}>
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
              <Route
                path="/admin"
                element={
                  <RequireAuth roles={["admin"]}>
                    <AdminDashboardPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/batches"
                element={
                  <RequireAuth roles={["admin"]}>
                    <BatchesPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/trainers"
                element={
                  <RequireAuth roles={["admin"]}>
                    <TrainersPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/learners"
                element={
                  <RequireAuth roles={["admin"]}>
                    <LearnersPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/attendance"
                element={
                  <RequireAuth roles={["admin"]}>
                    <AdminAttendancePage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/leaves"
                element={
                  <RequireAuth roles={["admin"]}>
                    <AdminLeavesPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/admin/reports"
                element={
                  <RequireAuth roles={["admin"]}>
                    <ReportsPage />
                  </RequireAuth>
                }
              />
              <Route path="/admin/intelligence" element={<RequireAuth roles={["admin"]}><IntelligencePage /></RequireAuth>} />
              <Route path="/admin/operations" element={<RequireAuth roles={["admin"]}><OperationsPage /></RequireAuth>} />
              <Route path="/admin/learners/:learnerId" element={<RequireAuth roles={["admin"]}><Learner360Page /></RequireAuth>} />
              <Route
                path="/admin/settings"
                element={
                  <RequireAuth roles={["admin"]}>
                    <HolidaysSettingsPage />
                  </RequireAuth>
                }
              />

              {/* Trainer */}
              <Route
                path="/trainer"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <TrainerDashboardPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/trainer/batches"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <TrainerBatchesPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/trainer/mark-attendance"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <MarkAttendancePage />
                  </RequireAuth>
                }
              />
              <Route
                path="/trainer/history"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <TrainerHistoryPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/trainer/leaves"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <TrainerLeavesPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/trainer/reports"
                element={
                  <RequireAuth roles={["trainer"]}>
                    <ReportsPage />
                  </RequireAuth>
                }
              />
              <Route path="/trainer/intelligence" element={<RequireAuth roles={["trainer"]}><IntelligencePage /></RequireAuth>} />
              <Route path="/trainer/operations" element={<RequireAuth roles={["trainer"]}><OperationsPage /></RequireAuth>} />
              <Route path="/trainer/learners/:learnerId" element={<RequireAuth roles={["trainer"]}><Learner360Page /></RequireAuth>} />

              {/* Learner */}
              <Route
                path="/learner"
                element={
                  <RequireAuth roles={["learner"]}>
                    <LearnerDashboardPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/learner/calendar"
                element={
                  <RequireAuth roles={["learner"]}>
                    <LearnerCalendarPage />
                  </RequireAuth>
                }
              />
              <Route path="/learner/commitment" element={<RequireAuth roles={["learner"]}><CommitmentPage /></RequireAuth>} />
              <Route path="/learner/profile-360" element={<RequireAuth roles={["learner"]}><Learner360Page /></RequireAuth>} />
              <Route
                path="/learner/apply-leave"
                element={
                  <RequireAuth roles={["learner"]}>
                    <ApplyLeavePage />
                  </RequireAuth>
                }
              />
              <Route
                path="/learner/leaves"
                element={
                  <RequireAuth roles={["learner"]}>
                    <LearnerLeavesPage />
                  </RequireAuth>
                }
              />
            </Route>

            <Route path="*" element={<HomeRedirect />} />
          </Routes>
        </React.Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
