import { useState } from "react";
import { saveLocalSetup } from "../api/client";

export default function SetupWizardPage({ onComplete }) {
  const [provider, setProvider] = useState("groq");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await saveLocalSetup({
        provider,
        model: model.trim() || null,
        api_key: apiKey.trim(),
      });
      onComplete();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h1 className="auth-title">Welcome to RAG Chatbot</h1>
        <p className="auth-subtitle">
          Enter your LLM API key once to start using the local desktop assistant.
        </p>

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="wizard-provider">LLM Provider</label>
            <select
              id="wizard-provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              className="modal-input"
            >
              <option value="groq">Groq</option>
              <option value="openai">OpenAI</option>
              <option value="gemini">Gemini</option>
              <option value="huggingface">Hugging Face</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="wizard-model">Model (optional)</label>
            <input
              id="wizard-model"
              type="text"
              placeholder="Leave blank for default model"
              value={model}
              onChange={(e) => setModel(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label htmlFor="wizard-apikey">API Key</label>
            <input
              id="wizard-apikey"
              type="password"
              placeholder="Paste your API key"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              required
            />
          </div>

          {error && <p className="auth-error">{error}</p>}

          <button type="submit" className="btn-primary" disabled={saving}>
            {saving ? "Testing & Saving..." : "Save & Start"}
          </button>
        </form>
      </div>
    </div>
  );
}
