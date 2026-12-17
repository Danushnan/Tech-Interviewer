import { useState, type FormEvent } from "react";
import { learning } from "./learningApi";
import { Status, useOperation } from "./LearningUI";
import type { PersonalProvider, Save, Workspace } from "./learningTypes";

export const providerNames = { openai: "OpenAI", anthropic: "Claude", openrouter: "OpenRouter", demo: "Local practice" };

export default function LLMSettings({ data, save }: { data: Workspace; save: Save }) {
  const [provider, setProvider] = useState<PersonalProvider>(data.personal_provider ?? "openai");
  const [apiKey, setApiKey] = useState("");
  const [message, setMessage] = useState("");
  const { busy, error, run } = useOperation();

  function changeKey(method: "PUT" | "DELETE") {
    setMessage("");
    void run(method === "PUT" ? "Saving your API key…" : "Removing your API key…", async () => {
      const updated = await learning<Workspace>("/settings/llm-key", method,
        method === "PUT" ? { provider, api_key: apiKey.trim() } : undefined);
      save(updated);
      setApiKey("");
      setMessage(method === "PUT" ? `${providerNames[provider]} API key saved.` : "API key removed.");
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    changeKey("PUT");
  }

  return <section className="learning-panel settings-summary" aria-labelledby="ai-settings-title">
    <h2 id="ai-settings-title">AI provider</h2>
    <p>Add an OpenAI API key for ChatGPT models or an Anthropic API key for Claude. Prepwise uses your key when you allow external AI text processing.</p>
    {data.openrouter_available && <p>Prepwise uses its OpenRouter connection when you have no personal key or your provider can’t complete a request.</p>}
    {!data.key_storage_enabled && <p className="muted">This server needs to enable API key storage before you can save a personal key.</p>}
    {data.personal_provider && <div className="setting-row">
      <span><strong>{providerNames[data.personal_provider]} API key</strong>
        <small>{data.personal_key_available ? "Saved" : "Unavailable. Enter a new key to replace it."}</small></span>
      <button type="button" className="learn-button secondary" disabled={!!busy} onClick={() => changeKey("DELETE")}>Remove key</button>
    </div>}
    <form className="api-key-form" onSubmit={submit}>
      <fieldset disabled={!!busy || !data.key_storage_enabled} className="learning-form-grid">
        <label>Provider<select value={provider} onChange={event => { setProvider(event.target.value as PersonalProvider); setApiKey(""); }}>
          <option value="openai">OpenAI (ChatGPT)</option>
          <option value="anthropic">Anthropic (Claude)</option>
        </select></label>
        <label>API key<input type="password" required autoComplete="off" spellCheck={false} maxLength={512}
          value={apiKey} onChange={event => setApiKey(event.target.value)} /></label>
        <button className="learn-button primary" disabled={!apiKey.trim()}>{data.personal_provider ? "Replace key" : "Save key"}</button>
      </fieldset>
    </form>
    <div role="status" className={message ? "muted" : "sr-only"}>{message}</div>
    <Status busy={busy} error={error} />
  </section>;
}
