import { createContext, useContext, useEffect, useState } from "react";
import { getMe, getToken, loginUser, registerUser, setToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children, localMode = false }) {
  const [user, setUser] = useState(
    localMode ? { id: "local", name: "Local User" } : null
  );
  const [loading, setLoading] = useState(!localMode);

  useEffect(() => {
    if (localMode) {
      setUser({ id: "local", name: "Local User" });
      setLoading(false);
      return;
    }

    const token = getToken();
    if (!token) {
      setLoading(false);
      return;
    }

    getMe()
      .then((userData) => setUser(userData))
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, [localMode]);

  async function login(email, password) {
    const data = await loginUser(email, password);
    setToken(data.access_token);
    const userData = await getMe();
    setUser(userData);
  }

  async function register(name, email, password) {
    await registerUser(name, email, password);
    await login(email, password);
  }

  function logout() {
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
