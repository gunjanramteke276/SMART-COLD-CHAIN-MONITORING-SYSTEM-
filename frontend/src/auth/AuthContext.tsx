import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  ApiError,
  changePassword as apiChangePassword,
  fetchMe,
  hasStoredSession,
  login as apiLogin,
  logout as apiLogout,
  refreshSession,
  type MeResponse,
  type PHC,
  type User,
} from "../api/client";

type AuthStatus = "loading" | "signed-out" | "signed-in";

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  phcs: PHC[];
  mustChangePassword: boolean;
  signIn: (employeeCode: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  changePassword: (current: string, next: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [phcs, setPhcs] = useState<PHC[]>([]);

  const applyProfile = useCallback((profile: MeResponse) => {
    setUser(profile.user);
    setPhcs(profile.phcs);
    setStatus("signed-in");
  }, []);

  const loadProfile = useCallback(async () => {
    const profile = await fetchMe();
    applyProfile(profile);
  }, [applyProfile]);

  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      if (!hasStoredSession()) {
        setStatus("signed-out");
        return;
      }
      try {
        await refreshSession();
        const profile = await fetchMe();
        if (!cancelled) {
          applyProfile(profile);
        }
      } catch {
        if (!cancelled) {
          setUser(null);
          setPhcs([]);
          setStatus("signed-out");
        }
      }
    }

    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, [applyProfile]);

  const signIn = useCallback(
    async (employeeCode: string, password: string) => {
      await apiLogin(employeeCode, password);
      await loadProfile();
    },
    [loadProfile],
  );

  const signOut = useCallback(async () => {
    await apiLogout();
    setUser(null);
    setPhcs([]);
    setStatus("signed-out");
  }, []);

  const changePassword = useCallback(
    async (current: string, next: string) => {
      await apiChangePassword(current, next);
      await loadProfile();
    },
    [loadProfile],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      phcs,
      mustChangePassword: Boolean(user?.must_change_password),
      signIn,
      signOut,
      changePassword,
    }),
    [status, user, phcs, signIn, signOut, changePassword],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return context;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong. Try again.";
}
