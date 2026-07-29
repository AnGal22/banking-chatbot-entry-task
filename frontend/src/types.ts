export type ConversationStatus = "active" | "handoff_requested" | "closed";

export type MessageRole = "user" | "assistant";

export type RetrievedDocument = {
  source: string;
  chunk_index: number | string | null;
  preview: string | null;
};

export type UserDto = {
  id: string;
  external_user_id: string | null;
  username: string | null;
};

export type MessageDto = {
  id: string;
  role: MessageRole;
  content: string;

  detected_route_id: string | null;
  detected_route_name: string | null;

  retrieved_documents: RetrievedDocument[];

  action_result: Record<string, unknown> | null;

  user_rating: number | null;

  handoff_requested: boolean;
  handed_to_agent: boolean;

  created_at: string;
};

export type ConversationDto = {
  id: string;
  status: ConversationStatus;
  user: UserDto | null;
  created_at: string;
  updated_at: string;
  messages: MessageDto[];
};

export type ConversationCreateRequest = {
  user_id?: string | null;
  username?: string | null;
};

export type ConversationCreateResponse = {
  conversation_id: string;
  status: ConversationStatus;
  user: UserDto | null;
  welcome_message: MessageDto;
};

export type SendMessageResponse = {
  conversation_id: string;
  user_message: MessageDto;
  assistant_message: MessageDto;
  handoff_requested: boolean;
};