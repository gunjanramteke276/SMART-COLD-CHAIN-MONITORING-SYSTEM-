import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./auth/AuthContext";
import { RequireAuth } from "./auth/RequireAuth";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ContainersPage } from "./pages/ContainersPage";
import { DashboardPage } from "./pages/DashboardPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { PhcsPage } from "./pages/PhcsPage";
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
            path="/phcs"
            element={
              <RequireAuth>
                <PhcsPage />
              </RequireAuth>
            }
          />
          <Route
            path="/vaccines"
            element={
              <RequireAuth>
                <VaccineCataloguePage />
              </RequireAuth>
            }
          />
          <Route
            path="/containers"
            element={
              <RequireAuth>
                <ContainersPage />
              </RequireAuth>
            }
          />
          <Route
            path="/inventory"
            element={
              <RequireAuth>
                <InventoryPage />
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
