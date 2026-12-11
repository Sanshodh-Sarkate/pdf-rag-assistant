import { useEffect, useState } from "react";
import { getSetupStatus } from "./api/client";
import { AuthProvider, useAuth } from "./context/AuthContext";
import DashboardPage from "./pages/DashboardPage";
import FloatingOnlyPage from "./pages/FloatingOnlyPage";
import LoginPage from "./pages/LoginPage";
import SetupWizardPage from "./pages/SetupWizardPage";

function MainView({ localMode }) {
  const { user, loading } = useAuth();

  if (loading) return <p style={{ textAlign: "center", marginTop: 60 }}>Loading...</p>;
  if (!localMode && !user) return <LoginPage />;

  return <DashboardPage />;
}

export default function App() {
  const isFloatingMode =
    new URLSearchParams(window.location.search).get("mode") === "floating";

  const [setupStatus, setSetupStatus] = useState(null);
  const [statusError, setStatusError] = useState("");

  useEffect(() => {
    if (isFloatingMode) return;
    getSetupStatus()
      .then(setSetupStatus)
      .catch((err) => setStatusError(err.message));
  }, [isFloatingMode]);

  if (isFloatingMode) {
    return <FloatingOnlyPage />;
  }

  if (statusError) {
    return (
      <p style={{ textAlign: "center", marginTop: 60, color: "#dc2626" }}>
        Backend connection failed: {statusError}
      </p>
    );
  }

  if (!setupStatus) {
    return <p style={{ textAlign: "center", marginTop: 60 }}>Loading...</p>;
  }

  const isLocal = setupStatus.app_mode === "local";

  if (isLocal && !setupStatus.configured) {
    return (
      <SetupWizardPage
        onComplete={() => setSetupStatus((prev) => ({ ...prev, configured: true }))}
      />
    );
  }

  return (
    <AuthProvider localMode={isLocal}>
      <MainView localMode={isLocal} />
    </AuthProvider>
  );
}
