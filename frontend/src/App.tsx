import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./auth/AuthContext";
import { RequireAuth, RequireRole } from "./auth/RequireAuth";
import { AddVaccineEntryPage } from "./pages/AddVaccineEntryPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ContainersPage } from "./pages/ContainersPage";
import { DashboardPage } from "./pages/DashboardPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { NurseEntriesPage } from "./pages/NurseEntriesPage";
import { NurseRecordsPage } from "./pages/NurseRecordsPage";
import { PhcsPage } from "./pages/PhcsPage";
import { ProfilePage } from "./pages/ProfilePage";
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

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
