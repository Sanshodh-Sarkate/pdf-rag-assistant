 //  store the base  url  
const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// This get token from the  localstorage 
export function getToken() {
  return localStorage.getItem("access_token");
}


export function setToken(token) {
  if (token) {
    localStorage.setItem("access_token", token);
  } else {
    localStorage.removeItem("access_token");
  }
}

// This function is for the api call  
export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };

  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const errData = await response.json();
      if (typeof errData.detail === "string") {
        message = errData.detail;
      } else if (Array.isArray(errData.detail) && errData.detail[0]?.msg) {
        message = errData.detail[0].msg;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }

  if (response.status === 204) return null;
  return response.json();
}

// ## register user  
export function registerUser(name, email, password) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
}

// Login user  
export function loginUser(email, password) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

// get profile 
export function getMe() {
  return apiRequest("/api/auth/me");
}


// for the knowledge base  
export function listKnowledgeBases() {
  return apiRequest("/api/knowledge-bases");
}

// create the kb  
export function createKnowledgeBase(name , description = ""){
  return apiRequest("/api/knowledge-bases",{
    method: "POST",
      body: JSON.stringify({ name, description: description || null }),
  })
}


export function deleteKnowledgeBase(kbId) {
  return apiRequest(`/api/knowledge-bases/${kbId}`, {
    method: "DELETE",
  });
}

// --- Sources (Files & URLs) ---
export function listSources(kbId) {
  return apiRequest(`/api/knowledge-bases/${kbId}/sources`);
}

export function uploadFile(kbId, file) {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest(`/api/knowledge-bases/${kbId}/upload`, {
    method: "POST",
    body: formData,
  });
}

// call the fetch url  api  
export function ingestUrl(kbId, url, crawl = false, useBrowser = false) {
  return apiRequest(`/api/knowledge-bases/${kbId}/url`, {
    method: "POST",
    body: JSON.stringify({ url, crawl, use_browser: useBrowser }),
  });
}

// Check if a saved browser login session exists for this URL's domain
export function checkWebSession(url) {
  return apiRequest(`/api/knowledge-bases/web-session?url=${encodeURIComponent(url)}`);
}

// Open a browser window on the backend for manual login and save the session
export function loginToWebsite(url) {
  return apiRequest("/api/knowledge-bases/web-login", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}


// check the LLM setup test
export function testLlmSetup(provider, model, apiKey) {
  return apiRequest("/api/setup/test", {
    method: "POST",
    body: JSON.stringify({
      provider,
      model: model || null,
      api_key: apiKey || null,
    }),
  });
}

// Chat History management

// retrieve all chatSessions based on the particular knowledge base id
export function listChatSessions(kbId) {
  return apiRequest(`/api/chat/sessions/${kbId}`);
}

// retrive the all chat messages from one pwerticular chat session
export function listChatMessages(sessionId) {
  return apiRequest(`/api/chat/sessions/${sessionId}/messages`);
}

// function to create the  new chagt seassion 

export async function streamChat(payload, { onSession, onToken, onDone }) {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(`Chat request failed (${response.status})`);
  }
 // read the data from the api 
  const reader  =  response.body.getReader();
  const decoder =  new TextDecoder()  // it help to decode the byts code that come from the getreader 
  

  // create the  buffer that hold the value 
  let buffer = "";

  while(true){
    const  {value ,  done } =  await reader.read()
    if(done) break ;
    buffer += decoder.decode(value , {stream:true}  )

    // This hold the  complate lins 
    const lines  =  buffer.split("\n")

    //here we remove the lsat  line  just beacuse  if  the line  is  incomplated then  so  
    buffer = lines.pop() || ""

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;


      // now  convert the event into json object  
     const event = JSON.parse(trimmed.slice(6));
      if (event.type === "session" && onSession) onSession(event.session_id);
      if (event.type === "token" && onToken) onToken(event.content);
      if (event.type === "done" && onDone) onDone();


    }
  }
}

export function stopSourceProcessing(kbId, sourceId) {
  return apiRequest(`/api/knowledge-bases/${kbId}/sources/${sourceId}/stop`, {
    method: "POST",
  });
}

export function getSetupStatus() {
  return apiRequest("/api/setup/status");
}
// Save the llm local setup  
export function saveLocalSetup({ provider, model, api_key }) {
  return apiRequest("/api/setup/save", {
    method: "POST",
    body: JSON.stringify({ provider, model: model || null, api_key }),
  });
}

// list all api keys 
export function listApiKeys(kbId) {
  return apiRequest(`/api/keys?kb_id=${encodeURIComponent(kbId)}`);
}

// create the Apikeys  
export function createApiKey(kbId, label) {
  return apiRequest("/api/keys", {
    method: "POST",
    body: JSON.stringify({ knowledge_base_id: kbId, label }),
  });
}

// delete API keys  raw_keys
export function deleteApiKey(keyId) {
  return apiRequest(`/api/keys/${keyId}`, {
    method: "DELETE",
  });
}