import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, clearToken, getToken, onSessionExpired, setToken } from "./api";
import type { Role, User } from "./types";

type AuthState = {
  user: User | null;
  loading: boolean;
  signIn: (phone: string, password: string) => Promise<User>;
  signOut: () => void;
  refresh: () => Promise<User | null>;
};

const AuthContext = createContext<AuthState | null>(null);

export function roleHome(role: Role): string {
  switch (role) {
    case "farmer":
      return "/dashboard";
    case "extension_officer":
      return "/officer";
    case "lga_admin":
      return "/lga";
    default:
      return "/state";
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => getToken() !== null);

  const refresh = useCallback(async (): Promise<User | null> => {
    if (!getToken()) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const me = await api.get<User>("/auth/me");
      setUser(me);
      return me;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => onSessionExpired(() => setUser(null)), []);

  const signIn = useCallback(async (phone: string, password: string): Promise<User> => {
    const result = await api.post<{ access_token: string }>("/auth/login", { phone, password });
    setToken(result.access_token);
    const me = await api.get<User>("/auth/me");
    setUser(me);
    return me;
  }, []);

  const signOut = useCallback(() => {
    clearToken();
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, loading, signIn, signOut, refresh }), [user, loading, signIn, signOut, refresh]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

export function RequireRole({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="page-loading" role="status">Loading…</div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) {
    return (
      <section className="notice-page">
        <div className="notice-card">
          <h1>Access not available</h1>
          <p>Your account type does not have access to this page.</p>
          <a className="button button-secondary" href={roleHome(user.role)}>Go to my page</a>
        </div>
      </section>
    );
  }
  return <>{children}</>;
}
