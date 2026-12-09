import { useState } from "react";
import { testLlmSetup } from "../api/client";

export default function SettingsModal({ llmConfig, onSave, onClose }) {
  const [provider, setProvider] = useState(llmConfig?.provider || "groq");
  const [model, setModel] = useState(llmConfig?.model || "");
  const [apiKey, setApiKey] = useState(llmConfig?.api_key || "");
  const [testResult, setTestResult] = useState(null);
  const [testing, setTesting] = useState(false);

  async function handleTest() {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await testLlmSetup(provider, model, apiKey);
      setTestResult(res);
    } catch (err) {
      setTestResult({ ok: false, message: err.message });
    } finally {
      setTesting(false);
    }
  }

  function handleSave(e) {
    e.preventDefault();
    onSave({ provider, model: model.trim(), api_key: apiKey.trim() });
    onClose();
  }

  function handleReset() {
    onSave(null);
    onClose();
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>LLM Settings</h3>
          <button type="button" className="btn-delete" onClick={onClose}>
            ×
          </button>
        </div>

        <form className="auth-form" onSubmit={handleSave}>
          <div className="form-group">
            <label htmlFor="llm-provider">Provider</label>
            <select
              id="llm-provider"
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
            <label htmlFor="llm-model">Model (optional)</label>
            <input
              id="llm-model"
              type="text"
              placeholder="Leave blank for default"
              value={model}
              onChange={(e) => setModel(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label htmlFor="llm-key">API Key (optional)</label>
            <input
              id="llm-key"
              type="password"
              placeholder="Leave blank to use server default"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
          </div>

          {testResult && (
            <p className={testResult.ok ? "status-badge ready" : "auth-error"}>
              {testResult.message}
            </p>
          )}

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={handleTest} disabled={testing}>
              {testing ? "Testing..." : "Test Connection"}
            </button>
            <button type="button" className="btn-logout" onClick={handleReset}>
              Use Server Default
            </button>
            <button type="submit" className="btn-primary">
              Save
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
