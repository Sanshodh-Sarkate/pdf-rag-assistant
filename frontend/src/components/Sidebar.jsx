import { useState } from "react";

export default function Sidebar({
  knowledgeBases,
  selectedKbId,
  onSelectKb,
  onCreateKb,
  onDeleteKb,
  user,
  onLogout,
}) {
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      await onCreateKb(name.trim(), description.trim());
      setName("");
      setDescription("");
      setShowForm(false);
    } finally {
      setCreating(false);
    }
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <h2>RAG Chatbot</h2>
        <button
          type="button"
          className="btn-small"
          onClick={() => setShowForm(!showForm)}
        >
          {showForm ? "Cancel" : "+ New KB"}
        </button>
      </div>

      {showForm && (
        <form className="kb-form" onSubmit={handleCreate}>
          <input
            type="text"
            placeholder="Knowledge Base name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <input
            type="text"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <button type="submit" className="btn-primary" disabled={creating}>
            {creating ? "Creating..." : "Create"}
          </button>
        </form>
      )}

      <div className="kb-list">
        <p className="sidebar-label">Knowledge Bases</p>
        {knowledgeBases.length === 0 ? (
          <p className="empty-hint">No knowledge bases yet. Create one above.</p>
        ) : (
          knowledgeBases.map((kb) => (
            <div
              key={kb.id}
              className={`kb-item ${kb.id === selectedKbId ? "active" : ""}`}
              onClick={() => onSelectKb(kb.id)}
            >
              <span className="kb-name">{kb.name}</span>
              <button
                type="button"
                className="btn-delete"
                title="Delete Knowledge Base"
                onClick={(e) => {
                  e.stopPropagation();
                  onDeleteKb(kb.id);
                }}
              >
                ×
              </button>
            </div>
          ))
        )}
      </div>

      <div className="sidebar-footer">
        <div className="user-info">
          <strong>{user?.name}</strong>
          <span>{user?.email}</span>
        </div>
        <button type="button" className="btn-logout" onClick={onLogout}>
          Logout
        </button>
      </div>
    </aside>
  );
}