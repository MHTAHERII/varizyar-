"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, ApiError, getStoredToken, setStoredToken } from "@/lib/api";
import type { Seller } from "@/lib/types";

interface AuthContextValue {
  seller: Seller | null;
  loading: boolean;
  login: (mobile: string, password: string) => Promise<void>;
  register: (mobile: string, password: string) => Promise<void>;
  logout: () => void;
  refreshSeller: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [seller, setSeller] = useState<Seller | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSeller = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setSeller(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setSeller(me);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setStoredToken(null);
        setSeller(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshSeller();
  }, [refreshSeller]);

  const login = useCallback(async (mobile: string, password: string) => {
    const res = await api.login(mobile, password);
    setStoredToken(res.access_token);
    setSeller(res.seller);
  }, []);

  const register = useCallback(async (mobile: string, password: string) => {
    const res = await api.register(mobile, password);
    setStoredToken(res.access_token);
    setSeller(res.seller);
  }, []);

  const logout = useCallback(() => {
    setStoredToken(null);
    setSeller(null);
  }, []);

  const value = useMemo(
    () => ({ seller, loading, login, register, logout, refreshSeller }),
    [seller, loading, login, register, logout, refreshSeller]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
