import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { TokenResponse, User, UserRole } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, role: UserRole) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("dt_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get<User>("/api/auth/me")
      .then((res) => setUser(res.data))
      .catch(() => localStorage.removeItem("dt_token"))
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    // FastAPI OAuth2PasswordRequestForm expects x-www-form-urlencoded with 'username'
    const form = new URLSearchParams();
    form.append("username", email);
    form.append("password", password);

    const res = await api.post<TokenResponse>("/api/auth/login", form, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    localStorage.setItem("dt_token", res.data.access_token);
    setUser(res.data.user);
  };

  const register = async (email: string, fullName: string, password: string, role: UserRole) => {
    await api.post("/api/auth/register", {
      email,
      full_name: fullName,
      password,
      role,
    });
    await login(email, password);
  };

  const logout = () => {
    localStorage.removeItem("dt_token");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}