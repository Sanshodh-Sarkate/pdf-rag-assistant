import { AuthProvider, useAuth } from "./context/AuthContext";
import LoginPage from "./pages/LoginPage";

function MainView() {
  const { user, loading, logout } = useAuth();

  if (loading) return <p style={{ textAlign: "center", marginTop: 60 }}>Loading...</p>;
  if (!user) return <LoginPage />;

  return (
    <div style={{ maxWidth: 600, margin: "60px auto", padding: 24 }}>
      <h2>Welcome, {user.name}!</h2>
      <p>Logged in as: {user.email}</p>
      <button onClick={logout}>Logout</button>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <MainView />
    </AuthProvider>
  );
}
