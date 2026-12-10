import { useEffect, useState } from "react";
import { listKnowledgeBases } from "../api/client";
import FloatingChatWidget from "../components/FloatingChatWidget";

export default function FloatingOnlyPage() {
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [llmConfig] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("rag_llm_config") || "null");
    } catch {
      return null;
    }
  });

  useEffect(() => {
    const prevBg = document.body.style.background;
    document.body.style.background = "transparent";

    listKnowledgeBases()
      .then(setKnowledgeBases)
      .catch(() => setKnowledgeBases([]));

    return () => {
      document.body.style.background = prevBg;
    };
  }, []);

  return (
    <div style={{ width: "100vw", height: "100vh", background: "transparent" }}>
      <FloatingChatWidget
        knowledgeBases={knowledgeBases}
        defaultKbId={knowledgeBases[0]?.id || ""}
        llmConfig={llmConfig}
      />
    </div>
  );
}
