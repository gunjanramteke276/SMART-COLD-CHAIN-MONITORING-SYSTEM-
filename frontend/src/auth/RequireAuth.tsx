import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";

import type { Role } from "../api/client";
import { useAuth } from "./AuthContext";

export function LoadingScreen({ label = "Loading" }: { label?: string }) {
  return (
    <div className="centered-screen">
      <div className="loader" role="status" aria-live="polite">
        <span className="loader-dot" />
        <span>{label}</span>
      </div>
    </div>
  );
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status, mustChangePassword } = useAuth();

  if (status === "loading") {
    return <LoadingScreen label="Restoring session" />;
  }
  if (status === "signed-out") {
    return <Navigate to="/login" replace />;
  }
  if (mustChangePassword) {
    return <Navigate to="/change-password" replace />;
  }
  return <>{children}</>;
}

export function RequireRole({
  roles,
  children,
}: {
  roles: Role[];
  children: ReactNode;
}) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}
