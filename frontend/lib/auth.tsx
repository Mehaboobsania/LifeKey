"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";

export interface AuthUser { id: string; email: string; full_name: string; role: string; preferred_language: string; }

interface AuthCtx {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (body: any) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
}

const Ctx = createContext<AuthCtx>(null as any);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!getToken()) { setUser(null); setLoading(false); return; }
    try { const u = await api.me(); setUser(u); }
    catch { setUser(null); setToken(null); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login({ email, password });
    setToken(res.access_token);
    const u = await api.me();
    setUser(u);
    return u as AuthUser;
  }, []);

  const register = useCallback(async (body: any) => {
    await api.register(body);
  }, []);

  const logout = useCallback(() => { setToken(null); setUser(null); }, []);

  return <Ctx.Provider value={{ user, loading, login, register, logout, refresh }}>{children}</Ctx.Provider>;
}

export function useAuth() { return useContext(Ctx); }

export function homeForRole(role: string): string {
  switch (role) {
    case "doctor": return "/doctor";
    case "family_member": return "/family";
    case "caregiver": return "/caregiver";
    case "emergency_medical": return "/emergency";
    case "administrator": return "/admin";
    default: return "/app";
  }
}
