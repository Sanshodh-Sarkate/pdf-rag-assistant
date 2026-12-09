import { useEffect, useState } from "react";
import {
  createKnowledgeBase,
  deleteKnowledgeBase,
  ingestUrl,
  listKnowledgeBases,
  listSources,
  uploadFile,
} from "../api/client";
import Sidebar from "../components/Sidebar";
import SourcePanel from "../components/SourcePanel";
import { useAuth } from "../context/AuthContext";

export default function DashboardPage() {
  const { user, logout } = useAuth();
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [selectedKbId, setSelectedKbId] = useState(null);
  const [sources, setSources] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    listKnowledgeBases()
      .then((list) => {
        setKnowledgeBases(list);
        if (list.length > 0) setSelectedKbId(list[0].id);
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!selectedKbId) {
      setSources([]);
      return;
    }
    listSources(selectedKbId)
      .then(setSources)
      .catch((err) => setError(err.message));
  }, [selectedKbId]);

  // Auto-poll every 3s while any source is still processing
  useEffect(() => {
    const hasProcessing = sources.some((s) => s.status === "processing");
    if (!selectedKbId || !hasProcessing) return;

    const timer = setInterval(() => {
      listSources(selectedKbId).then(setSources).catch(() => {});
    }, 3000);

    return () => clearInterval(timer);
  }, [selectedKbId, sources]);

  async function handleCreateKb(name, description) {
    setError("");
    const newKb = await createKnowledgeBase(name, description);
    setKnowledgeBases((prev) => [newKb, ...prev]);
    setSelectedKbId(newKb.id);
  }

  async function handleDeleteKb(kbId) {
    setError("");
    await deleteKnowledgeBase(kbId);
    setKnowledgeBases((prev) => {
      const remaining = prev.filter((kb) => kb.id !== kbId);
      if (selectedKbId === kbId) {
        setSelectedKbId(remaining[0]?.id || null);
      }
      return remaining;
    });
  }

  async function handleUploadFile(file) {
    const newSource = await uploadFile(selectedKbId, file);
    setSources((prev) => [newSource, ...prev]);
  }

  async function handleIngestUrl(url) {
    const newSource = await ingestUrl(selectedKbId, url);
    setSources((prev) => [newSource, ...prev]);
  }

  const selectedKb = knowledgeBases.find((kb) => kb.id === selectedKbId);

  return (
    <div className="dashboard-layout">
      <Sidebar
        knowledgeBases={knowledgeBases}
        selectedKbId={selectedKbId}
        onSelectKb={setSelectedKbId}
        onCreateKb={handleCreateKb}
        onDeleteKb={handleDeleteKb}
        user={user}
        onLogout={logout}
      />

      <main className="main-content">
        {error && <p className="auth-error">{error}</p>}

        {!selectedKb ? (
          <div className="empty-workspace">
            <h2>Welcome, {user?.name}</h2>
            <p>Create or select a Knowledge Base from the sidebar to upload documents and start chatting.</p>
          </div>
        ) : (
          <div className="workspace">
            <header className="workspace-header">
              <div>
                <h1>{selectedKb.name}</h1>
                {selectedKb.description && <p>{selectedKb.description}</p>}
              </div>
            </header>

            <SourcePanel
              sources={sources}
              onUploadFile={handleUploadFile}
              onIngestUrl={handleIngestUrl}
            />

            <div className="chat-placeholder">
              <p>Chat interface will be added here in the next branch (<code>feat/react-streaming-chat</code>).</p>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
