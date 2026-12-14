import { useEffect, useState } from "react";
import { createApiKey, deleteApiKey, listApiKeys } from "../api/client";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function ApiKeysModal({ kbId, kbName, onClose }) {
  const [keys, setKeys] = useState([]);
  const [label, setLabel] = useState("");
  const [createdKey, setCreatedKey] = useState(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [copied, setCopied] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!kbId) return;
    setLoading(true);
    listApiKeys(kbId)
      .then(setKeys)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [kbId]);

  // create apikey 
  async function handleCreate(e) {
    e.preventDefault();
    if (!label.trim()) return;
    setError("");
    setCreating(true);
    try {
      const created = await createApiKey(kbId, label.trim());
      setCreatedKey(created);
      setKeys((prev) => [created, ...prev]);
      setLabel("");
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  // delete api key  
  async function handleDelete(keyId) {
    setError("");
    try {
      await deleteApiKey(keyId);
      setKeys((prev) => prev.filter((k) => k.id !== keyId));
      if (createdKey?.id === keyId) setCreatedKey(null);
    } catch (err) {
      setError(err.message);
    }
  }
//  copy function 
  function handleCopy(text, tag) {
    navigator.clipboard.writeText(text);
    setCopied(tag);
    setTimeout(() => setCopied(""), 2000);
  }

  const embedSnippet = `<script
  src="${API_BASE}/widget.js"
  data-api-key="${createdKey?.raw_key || "YOUR_API_KEY"}"
  data-kb-id="${kbId}"
  data-title="${kbName || "Assistant"}"
></script>`;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-card"
        style={{ maxWidth: "560px", width: "92%" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-header">
          <h3>API Keys & Embed — {kbName}</h3>
          <button type="button" className="btn-delete" onClick={onClose}>
            ×
          </button>
        </div>

        <form className="auth-form" onSubmit={handleCreate} style={{ marginBottom: "14px" }}>
          <div style={{ display: "flex", gap: "8px" }}>
            <input
              type="text"
              placeholder="Key label (e.g. Company Dashboard)"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              required
              style={{ flex: 1 }}
            />
            <button type="submit" className="btn-primary" disabled={creating}>
              {creating ? "Creating..." : "Create Key"}
            </button>
          </div>
        </form>

        {error && <p className="auth-error">{error}</p>}

        {createdKey && (
          <div
            style={{
              background: "#f0fdf4",
              border: "1px solid #86efac",
              borderRadius: "8px",
              padding: "10px 12px",
              marginBottom: "14px",
              fontSize: "13px",
            }}
          >
            <strong>Copy your API key now (shown once):</strong>
            <div style={{ display: "flex", gap: "8px", alignItems: "center", marginTop: "6px" }}>
              <code style={{ wordBreak: "break-all", flex: 1 }}>{createdKey.raw_key}</code>
              <button
                type="button"
                className="btn-small"
                onClick={() => handleCopy(createdKey.raw_key, "key")}
              >
                {copied === "key" ? "Copied!" : "Copy Key"}
              </button>
            </div>
          </div>
        )}

        <div style={{ marginBottom: "14px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px" }}>
            <strong style={{ fontSize: "13px" }}>Embed in any HTML / Dashboard:</strong>
            <button
              type="button"
              className="btn-small"
              onClick={() => handleCopy(embedSnippet, "embed")}
            >
              {copied === "embed" ? "Copied!" : "Copy Embed Code"}
            </button>
          </div>
          <pre
            style={{
              background: "#0f172a",
              color: "#f8fafc",
              padding: "10px",
              borderRadius: "8px",
              fontSize: "12px",
              overflowX: "auto",
              margin: 0,
            }}
          >
            {embedSnippet}
          </pre>
        </div>

        <div>
          <strong style={{ fontSize: "13px" }}>Active Keys:</strong>
          {loading ? (
            <p style={{ fontSize: "13px", color: "#64748b" }}>Loading keys...</p>
          ) : keys.length === 0 ? (
            <p style={{ fontSize: "13px", color: "#64748b" }}>No API keys created yet.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "6px", marginTop: "6px" }}>
              {keys.map((k) => (
                <div
                  key={k.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "6px 10px",
                    background: "#f8fafc",
                    borderRadius: "6px",
                    fontSize: "13px",
                  }}
                >
                  <span>{k.label}</span>
                  <button
                    type="button"
                    className="btn-delete"
                    onClick={() => handleDelete(k.id)}
                  >
                    Revoke
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}