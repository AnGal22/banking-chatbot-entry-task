import type {
  ConversationCreateRequest,
  ConversationCreateResponse,
  ConversationDto,
  SendMessageResponse,
} from "./types";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with status ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export async function createConversation(
  payload: ConversationCreateRequest | null,
): Promise<ConversationCreateResponse> {
  return requestJson<ConversationCreateResponse>("/api/conversations", {
    method: "POST",
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

export async function sendMessage(
  conversationId: string,
  message: string,
): Promise<SendMessageResponse> {
  return requestJson<SendMessageResponse>(
    `/api/conversations/${conversationId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({ message }),
    },
  );
}

export async function listConversations(): Promise<ConversationDto[]> {
  return requestJson<ConversationDto[]>("/api/conversations");
}

export async function getConversation(
  conversationId: string,
): Promise<ConversationDto> {
  return requestJson<ConversationDto>(`/api/conversations/${conversationId}`);
}

export async function exportConversations(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/exports/conversations.xlsx`);

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Export failed with status ${response.status}`);
  }

  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filenameMatch = disposition.match(/filename="?([^";]+)"?/i);
  const filename = filenameMatch?.[1] ?? "chatbot-conversations.xlsx";
  const blob = await response.blob();
  const downloadUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = downloadUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(downloadUrl);
}

export async function rateMessage(
  messageId: string,
  rating: 0 | 1,
): Promise<void> {
  await requestJson(`/api/messages/${messageId}/rating`, {
    method: "PATCH",
    body: JSON.stringify({ rating }),
  });
}
