import { useEffect, useState } from "react";
import {
  createKnowledgeBase,
  deleteKnowledgeBase,
  ingestUrl,
  listKnowledgeBases,
  listSources,
  stopSourceProcessing,
  uploadFile,
} from "../api/client";
import ChatWindow from "../components/chatWindow";
import FloatingChatWidget from "../components/FloatingChatWidget";
import SettingsModal from "../components/SettingsModal";
import ApiKeysModal from "../components/ApiKeysModal";
import Sidebar from "../components/Sidebar";
import SourcePanel from "../components/SourcePanel";
import { useAuth } from "../context/AuthContext";

export default function DashboardPage() {
  const { user, logout } = useAuth();
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [selectedKbId, setSelectedKbId] = useState(null);
  const [sources, setSources] = useState([]);
  const [error, setError] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [showApiKeys, setShowApiKeys] = useState(false);
  const [floatingEnabled, setFloatingEnabled] = useState(() => {
    return localStorage.getItem("floating_chat_enabled") === "true";
  });



  function handleToggleFloating() {
    setFloatingEnabled((prev) => {
      const next = !prev;
      localStorage.setItem("floating_chat_enabled", String(next));
      return next;
    });
  }
  const [llmConfig, setLlmConfig] = useState(() => {
    const saved = localStorage.getItem("llm_config");
    return saved ? JSON.parse(saved) : null;
  });



  function handleSaveLlmConfig(config) {
    setLlmConfig(config);
    if (config) {
      localStorage.setItem("llm_config", JSON.stringify(config));
    } else {
      localStorage.removeItem("llm_config");
    }
  }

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

  // Auto-poll every 3s while any source is still processing or stopping
  useEffect(() => {
    const hasProcessing = sources.some((s) =>
      ["processing", "stopping"].includes(s.status)
    );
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

  // handle the delete knowldge base flow  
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


  //  handle the upload file  api  
  async function handleUploadFile(file) {
    const newSource = await uploadFile(selectedKbId, file);
    setSources((prev) => [newSource, ...prev]);
  }


  // handle the  url fetching api  
  async function handleIngestUrl(url, crawl, useBrowser) {
    const newSource = await ingestUrl(selectedKbId, url, crawl, useBrowser);
    setSources((prev) => [newSource, ...prev]);
  }

  // stop source  
  async function handleStopSource(sourceId) {
    const updated = await stopSourceProcessing(selectedKbId, sourceId);
    setSources((prev) => prev.map((s) => (s.id === sourceId ? updated : s)));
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
              <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                <label className="floating-toggle">
                  <input
                    type="checkbox"
                    checked={floatingEnabled}
                    onChange={handleToggleFloating}
                  />
                  <span>Floating Chat</span>
                </label>
                <button type="button" className="btn-secondary" onClick={() => setShowSettings(true)}>
                  LLM Settings
                </button>
                <button type="button" className="btn-secondary" onClick={() => setShowApiKeys(true)}>
                  API Keys / Embed
                </button>
              </div>
            </header>

            <SourcePanel
              sources={sources}
              onUploadFile={handleUploadFile}
              onIngestUrl={handleIngestUrl}
              onStopSource={handleStopSource}
            />

            <ChatWindow kbId={selectedKb.id} llmConfig={llmConfig} />
          </div>
        )}
      </main>

      {showSettings && (
        <SettingsModal
          llmConfig={llmConfig}
          onSave={handleSaveLlmConfig}
          onClose={() => setShowSettings(false)}
        />
      )}

      {showApiKeys && selectedKb && (
        <ApiKeysModal
          kbId={selectedKb.id}
          kbName={selectedKb.name}
          onClose={() => setShowApiKeys(false)}
        />
      )}

      {floatingEnabled && (
        <FloatingChatWidget
          knowledgeBases={knowledgeBases}
          defaultKbId={selectedKbId}
          llmConfig={llmConfig}
        />
      )}
    </div>
  );
}
