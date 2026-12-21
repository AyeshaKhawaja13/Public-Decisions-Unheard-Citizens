// Thin fetch wrapper. Errors carry an `errorKey` that maps to a translation key.
export class ApiError extends Error {
  constructor(errorKey, detail = "") {
    super(detail || errorKey);
    this.errorKey = errorKey;
    this.detail = detail;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError("backend_offline");
  }
  let data = null;
  try {
    data = await response.json();
  } catch {
    /* empty body */
  }
  if (!response.ok) {
    throw new ApiError(data?.error_key || "process_failed", data?.detail || "");
  }
  return data;
}

const json = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  translations: () => request("/api/i18n"),
  status: () => request("/api/status"),
  samples: () => request("/api/samples"),
  conversations: () => request("/api/conversations"),
  openDocument: ({ file, sample, language }) => {
    const form = new FormData();
    form.append("language", language);
    if (file) form.append("file", file);
    if (sample) form.append("sample", sample);
    return request("/api/documents", { method: "POST", body: form });
  },
  openConversation: (id, language) =>
    request(`/api/conversations/${encodeURIComponent(id)}/open?language=${encodeURIComponent(language)}`, {
      method: "POST",
    }),
  newConversation: (sourceId) => request("/api/conversations", json("POST", { source_id: sourceId })),
  deleteConversation: (id) => request(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" }),
  sendMessage: (id, body) =>
    request(`/api/conversations/${encodeURIComponent(id)}/messages`, json("POST", body)),
  summary: (sourceId, body) => request(`/api/documents/${encodeURIComponent(sourceId)}/summary`, json("POST", body)),
  impact: (sourceId, body) => request(`/api/documents/${encodeURIComponent(sourceId)}/impact`, json("POST", body)),
  procedure: (sourceId, language) =>
    request(`/api/documents/${encodeURIComponent(sourceId)}/procedure?language=${encodeURIComponent(language)}`),
  feedback: (sourceId, body) => request(`/api/documents/${encodeURIComponent(sourceId)}/feedback`, json("POST", body)),
};
