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

export function registerUser(name, email, password) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
}

export function loginUser(email, password) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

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

export function ingestUrl(kbId, url) {
  return apiRequest(`/api/knowledge-bases/${kbId}/url`, {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}