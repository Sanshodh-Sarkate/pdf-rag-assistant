import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import ChatWindow from "./chatWindow";

function copyStylesToWindow(targetDoc) {
  for (const sheet of document.styleSheets) {
    try {
      const rules = [...sheet.cssRules].map((r) => r.cssText).join("\n");
      const style = targetDoc.createElement("style");
      style.textContent = rules;
      targetDoc.head.appendChild(style);
    } catch {
      if (sheet.href) {
        const link = targetDoc.createElement("link");
        link.rel = "stylesheet";
        link.href = sheet.href;
        targetDoc.head.appendChild(link);
      }
    }
  }
}

export default function FloatingChatWidget({ knowledgeBases, defaultKbId, llmConfig }) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeKbId, setActiveKbId] = useState(defaultKbId || "");
  const [pipWindow, setPipWindow] = useState(null);
  const [pos, setPos] = useState({ right: 24, bottom: 24 });
  const dragRef = useRef({
    active: false,
    moved: false,
    startX: 0,
    startY: 0,
    startRight: 24,
    startBottom: 24,
  });

  const supportsPip = typeof window !== "undefined" && "documentPictureInPicture" in window;

  useEffect(() => {
    if (defaultKbId) setActiveKbId(defaultKbId);
  }, [defaultKbId]);

  useEffect(() => {
    return () => {
      if (pipWindow && !pipWindow.closed) {
        pipWindow.close();
      }
    };
  }, [pipWindow]);

  // Resize the PiP window when collapsing/expanding
  useEffect(() => {
    if (!pipWindow || pipWindow.closed) return;
    try {
      if (isOpen) {
        pipWindow.resizeTo(400, 540);
      } else {
        pipWindow.resizeTo(140, 140);
      }
    } catch {
      // Browser may clamp or ignore resizeTo depending on platform
    }
  }, [isOpen, pipWindow]);

  function handlePointerDown(e) {
    if (pipWindow) return;
    dragRef.current = {
      active: true,
      moved: false,
      startX: e.clientX,
      startY: e.clientY,
      startRight: pos.right,
      startBottom: pos.bottom,
    };

    function onMove(ev) {
      if (!dragRef.current.active) return;
      const dx = dragRef.current.startX - ev.clientX;
      const dy = dragRef.current.startY - ev.clientY;
      if (Math.abs(dx) > 4 || Math.abs(dy) > 4) {
        dragRef.current.moved = true;
      }
      const nextRight = Math.min(Math.max(12, dragRef.current.startRight + dx), window.innerWidth - 72);
      const nextBottom = Math.min(Math.max(12, dragRef.current.startBottom + dy), window.innerHeight - 72);
      setPos({ right: nextRight, bottom: nextBottom });
    }

    function onUp() {
      dragRef.current.active = false;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    }

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  }

  function handleLauncherClick() {
    if (dragRef.current.moved) {
      dragRef.current.moved = false;
      return;
    }
    setIsOpen((prev) => !prev);
  }

  async function handlePopOut() {
    if (!supportsPip) return;
    if (pipWindow && !pipWindow.closed) {
      pipWindow.close();
      setPipWindow(null);
      return;
    }

    const win = await window.documentPictureInPicture.requestWindow({
      width: 400,
      height: 540,
    });
    copyStylesToWindow(win.document);
    win.document.title = "RAG Chatbot — Floating";
    win.addEventListener("pagehide", () => setPipWindow(null));
    setPipWindow(win);
    setIsOpen(true);
  }

  if (!knowledgeBases.length) return null;

  const widgetUi = (
    <div
      className={
        pipWindow
          ? `floating-pip-root ${isOpen ? "open" : "collapsed"}`
          : "floating-widget-root"
      }
      style={pipWindow ? undefined : { right: `${pos.right}px`, bottom: `${pos.bottom}px` }}
    >
      {isOpen && (
        <div className="floating-chat-popup">
          <div className="floating-chat-header">
            <select
              value={activeKbId}
              onChange={(e) => setActiveKbId(e.target.value)}
              className="floating-kb-select"
            >
              {knowledgeBases.map((kb) => (
                <option key={kb.id} value={kb.id}>
                  {kb.name}
                </option>
              ))}
            </select>

            {supportsPip && !pipWindow && (
              <button
                type="button"
                className="floating-popout-btn"
                title="Pop out always-on-top window"
                onClick={handlePopOut}
              >
                Pop Out
              </button>
            )}

            <button
              type="button"
              className="btn-delete"
              title="Minimize"
              onClick={() => setIsOpen(false)}
            >
              —
            </button>
          </div>

          <div className="floating-chat-body">
            {activeKbId && <ChatWindow kbId={activeKbId} llmConfig={llmConfig} />}
          </div>
        </div>
      )}

      <button
        type="button"
        className="floating-launcher-btn"
        onPointerDown={handlePointerDown}
        onClick={handleLauncherClick}
        title={isOpen ? "Minimize Chat" : "Open Chat"}
      >
        {isOpen ? "×" : "Chat"}
      </button>
    </div>
  );

  if (pipWindow) {
    return (
      <>
        {createPortal(widgetUi, pipWindow.document.body)}
        <div
          className="floating-widget-root"
          style={{ right: `${pos.right}px`, bottom: `${pos.bottom}px` }}
        >
          <button
            type="button"
            className="floating-launcher-btn"
            onClick={handlePopOut}
            title="Dock back to tab"
          >
            Dock
          </button>
        </div>
      </>
    );
  }

  return widgetUi;
}
