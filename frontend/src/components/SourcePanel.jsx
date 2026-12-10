import { useRef, useState } from "react";

export default function SourcePanel({ sources, onUploadFile, onIngestUrl, onStopSource }) {
  const fileInputRef = useRef(null);
  const [url, setUrl] = useState("");
  const [crawl, setCrawl] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [addingUrl, setAddingUrl] = useState(false);
  const [error, setError] = useState("");

  async function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setUploading(true);
    try {
      await onUploadFile(file);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleUrlSubmit(e) {
    e.preventDefault();
    if (!url.trim()) return;
    setError("");
    setAddingUrl(true);
    try {
      await onIngestUrl(url.trim(), crawl);
      setUrl("");
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingUrl(false);
    }
  }

  return (
    <section className="source-panel">
      <div className="source-actions">
        <div className="upload-box">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={handleFileChange}
            disabled={uploading}
            id="file-upload"
            hidden
          />
          <label htmlFor="file-upload" className="btn-primary upload-btn">
            {uploading ? "Uploading..." : "+ Upload Document (PDF, DOCX, TXT, MD)"}
          </label>
        </div>

        <form className="url-form" onSubmit={handleUrlSubmit}>
          <input
            type="url"
            placeholder="https://example.com/docs"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            required
          />
          <label style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "13px", whiteSpace: "nowrap" }}>
            <input
              type="checkbox"
              checked={crawl}
              onChange={(e) => setCrawl(e.target.checked)}
            />
            <span>Include linked pages</span>
          </label>
          <button type="submit" className="btn-secondary" disabled={addingUrl}>
            {addingUrl ? "Adding..." : "Add URL"}
          </button>
        </form>
      </div>

      {error && <p className="auth-error">{error}</p>}

      <div className="source-list">
        {sources.length === 0 ? (
          <p className="empty-hint">
            No sources uploaded yet. Upload a document or add a website URL above.
          </p>
        ) : (
          sources.map((src) => (
            <div key={src.id} className="source-item">
              <div className="source-meta">
                <span className="source-type">{src.source_type.toUpperCase()}</span>
                <span className="source-name" title={src.name_or_url}>
                  {src.name_or_url}
                </span>
              </div>

              <div className="source-status-wrap" style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                {src.status === "ready" && (
                  <span className="status-badge ready">
                    Ready ({src.chunk_count} chunks)
                  </span>
                )}
                {src.status === "processing" && (
                  <>
                    <span className="status-badge processing">
                      Processing ({src.chunk_count} chunks)...
                    </span>
                    <button
                      type="button"
                      className="btn-delete"
                      onClick={() => onStopSource(src.id)}
                    >
                      Stop Processing
                    </button>
                  </>
                )}
                {src.status === "stopping" && (
                  <span className="status-badge processing">
                    Stopping ({src.chunk_count} chunks)...
                  </span>
                )}
                {src.status === "stopped" && (
                  <span className="status-badge ready" title={src.error_message || ""}>
                    Stopped ({src.chunk_count} chunks)
                  </span>
                )}
                {src.status === "failed" && (
                  <span className="status-badge failed" title={src.error_message || ""}>
                    Failed {src.chunk_count > 0 ? `(${src.chunk_count} chunks)` : ""}
                  </span>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </section>
  );
}