import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./auth/AuthContext";
import { RequireAuth, RequireRole } from "./auth/RequireAuth";
import { AddVaccineEntryPage } from "./pages/AddVaccineEntryPage";
import { AlertsPage } from "./pages/AlertsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ContainersPage } from "./pages/ContainersPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DevicesPage } from "./pages/DevicesPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LiveMonitoringPage } from "./pages/LiveMonitoringPage";
import { LoginPage } from "./pages/LoginPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { NurseEntriesPage } from "./pages/NurseEntriesPage";
import { NurseRecordsPage } from "./pages/NurseRecordsPage";
import { PhcsPage } from "./pages/PhcsPage";
import { PredictionsPage } from "./pages/PredictionsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReportsPage } from "./pages/ReportsPage";
import { UsersPage } from "./pages/UsersPage";
import { VaccineCataloguePage } from "./pages/VaccineCataloguePage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/change-password" element={<ChangePasswordPage />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <DashboardPage />
              </RequireAuth>
            }
          />
          <Route
            path="/alerts"
            element={
              <RequireAuth>
                <AlertsPage />
              </RequireAuth>
            }
          />
          <Route
            path="/notifications"
            element={
              <RequireAuth>
                <NotificationsPage />
              </RequireAuth>
            }
          />
          <Route
            path="/profile"
            element={
              <RequireAuth>
                <ProfilePage />
              </RequireAuth>
            }
          />

          {/* Nurse Portal Routes */}
          <Route
            path="/nurse/add-vaccine"
            element={
              <RequireAuth>
                <RequireRole roles={["NURSE"]}>
                  <AddVaccineEntryPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/nurse/records"
            element={
              <RequireAuth>
                <RequireRole roles={["NURSE"]}>
                  <NurseRecordsPage mode="all" />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/nurse/pending"
            element={
              <RequireAuth>
                <RequireRole roles={["NURSE"]}>
                  <NurseRecordsPage mode="pending" />
                </RequireRole>
              </RequireAuth>
            }
          />

          {/* Medical Officer Management Routes */}
          <Route
            path="/monitoring"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <LiveMonitoringPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/analytics/temperature"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <AnalyticsPage metric="temperature" />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/analytics/humidity"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <AnalyticsPage metric="humidity" />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/phcs"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <PhcsPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/vaccines"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <VaccineCataloguePage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/containers"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <ContainersPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/inventory"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <InventoryPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/nurse-entries"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <NurseEntriesPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/users"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <UsersPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/devices"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <DevicesPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/reports"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <ReportsPage />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/predictions"
            element={
              <RequireAuth>
                <RequireRole roles={["MEDICAL_OFFICER"]}>
                  <PredictionsPage />
                </RequireRole>
              </RequireAuth>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
