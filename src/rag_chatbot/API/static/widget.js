// Self-contained embeddable RAG Chatbot widget (isolated via Shadow DOM)

(function () {
  // Read widget configuration from the embedding <script> tag attributes
  const scriptEl = document.currentScript;
  if (!scriptEl) return;

  const apiKey = scriptEl.getAttribute("data-api-key") || "";
  const kbId = scriptEl.getAttribute("data-kb-id") || "";
  const title = scriptEl.getAttribute("data-title") || "Assistant";
  
  const apiBase =
    scriptEl.getAttribute("data-api-url") || new URL(scriptEl.src).origin;

  if (!apiKey || !kbId) {
    console.error("[RAG Widget] Missing data-api-key or data-kb-id");
    return;
  }

  // Track active chat session and prevent concurrent requests while streaming
  let sessionId = null;
  let streaming = false;


  const host = document.createElement("div");
  host.id = "rag-chatbot-widget-host";
  document.body.appendChild(host);
  const shadow = host.attachShadow({ mode: "open" });

  shadow.innerHTML = `
    <style>
      * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
      .launcher {
        position: fixed; right: 24px; bottom: 24px; z-index: 999999;
        width: 58px; height: 58px; border-radius: 50%; border: none;
        background: #2563eb; color: #fff; font-weight: 700; font-size: 14px;
        cursor: pointer; box-shadow: 0 8px 24px rgba(37, 99, 235, 0.35);
      }
      .popup {
        position: fixed; right: 24px; bottom: 94px; z-index: 999999;
        width: 370px; max-width: calc(100vw - 32px); height: 500px; max-height: 75vh;
        background: #fff; border-radius: 14px; border: 1px solid #e2e8f0;
        box-shadow: 0 16px 40px rgba(15, 23, 42, 0.18);
        display: none; flex-direction: column; overflow: hidden;
      }
      .popup.open { display: flex; }
      .header {
        background: #0f172a; color: #fff; padding: 12px 14px;
        display: flex; justify-content: space-between; align-items: center;
        font-weight: 600; font-size: 14px;
      }
      .close-btn {
        background: transparent; border: none; color: #cbd5e1;
        font-size: 18px; cursor: pointer;
      }
      .messages {
        flex: 1; padding: 12px; overflow-y: auto; display: flex;
        flex-direction: column; gap: 10px; background: #ffffff;
      }
      .msg {
        max-width: 84%; padding: 9px 12px; border-radius: 10px;
        font-size: 13.5px; line-height: 1.45; white-space: pre-wrap; word-break: break-word;
      }
      .msg.user { align-self: flex-end; background: #2563eb; color: #fff; }
      .msg.assistant { align-self: flex-start; background: #f1f5f9; color: #0f172a; }
      .form {
        display: flex; gap: 8px; padding: 10px; border-top: 1px solid #e2e8f0;
      }
      .input {
        flex: 1; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 8px;
        font-size: 13.5px; outline: none;
      }
      .send {
        padding: 8px 14px; border: none; border-radius: 8px;
        background: #2563eb; color: #fff; font-weight: 600; cursor: pointer;
      }
      .send:disabled { opacity: 0.6; cursor: not-allowed; }
    </style>

    <div class="popup" id="popup">
      <div class="header">
        <span></span>
        <button class="close-btn" id="closeBtn" title="Close">×</button>
      </div>
      <div class="messages" id="messages">
        <div class="msg assistant" id="welcomeMsg"></div>
      </div>
      <form class="form" id="form">
        <input class="input" id="input" type="text" placeholder="Ask a question..." required />
        <button class="send" id="sendBtn" type="submit">Send</button>
      </form>
    </div>

    <button class="launcher" id="launcher">Chat</button>
  `;

  // Set dynamic title and welcome message safely via textContent
  shadow.querySelector(".header span").textContent = title;
  shadow.getElementById("welcomeMsg").textContent = `Hi! Ask me anything about ${title}.`;

  const popup = shadow.getElementById("popup");
  const launcher = shadow.getElementById("launcher");
  const closeBtn = shadow.getElementById("closeBtn");
  const messagesEl = shadow.getElementById("messages");
  const form = shadow.getElementById("form");
  const input = shadow.getElementById("input");
  const sendBtn = shadow.getElementById("sendBtn");

  // Toggle chat popup visibility
  launcher.addEventListener("click", () => popup.classList.toggle("open"));
  closeBtn.addEventListener("click", () => popup.classList.remove("open"));

  // Append a user or assistant message bubble and scroll to bottom
  function appendMsg(role, text) {
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    div.textContent = text;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return div;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const question = input.value.trim();
    if (!question || streaming) return;

    input.value = "";
    streaming = true;
    sendBtn.disabled = true;

    appendMsg("user", question);
    const botEl = appendMsg("assistant", "Thinking...");

    // Stream answer from FastAPI SSE endpoint authenticated via X-API-Key
    try {
      const res = await fetch(`${apiBase}/api/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Key": apiKey,
        },
        body: JSON.stringify({
          knowledge_base_id: kbId,
          question,
          session_id: sessionId,
        }),
      });

      if (!res.ok) throw new Error(`Request failed (${res.status})`);

      // Parse Server-Sent Events (SSE) chunks line by line
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      botEl.textContent = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data: ")) continue;
          const evt = JSON.parse(trimmed.slice(6));
          if (evt.type === "session") sessionId = evt.session_id;
          if (evt.type === "token") {
            botEl.textContent += evt.content;
            messagesEl.scrollTop = messagesEl.scrollHeight;
          }
        }
      }
    } catch (err) {
      botEl.textContent = `Error: ${err.message}`;
    } finally {
      streaming = false;
      sendBtn.disabled = false;
    }
  });
})();