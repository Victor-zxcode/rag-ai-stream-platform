import {
  devTokenResponseSchema,
  documentAcceptedSchema,
  documentStatusSchema,
  healthSchema,
  problemSchema,
  vectorResponseSchema,
} from "./schemas";
import type {
  DevTokenRequest,
  DevTokenResponse,
  DocumentStatusResponse,
  DocumentUploadAccepted,
  HealthResponse,
  VectorQueryResponse,
  VectorQuerySchema,
} from "@rag/sdk";
import { chatEventSchema, type ChatEvent } from "./schemas";

const apiBase = import.meta.env.VITE_API_BASE_URL ?? "";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly problem?: import("@rag/sdk").ProblemDetails,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  schema: { parse: (data: unknown) => T },
  init: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${apiBase}${path}`, { ...init, headers });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const parsed = problemSchema.safeParse(body);
    throw new ApiError(
      parsed.success ? parsed.data.detail : `Falha na requisição (${response.status}).`,
      response.status,
      parsed.success ? parsed.data : undefined,
    );
  }
  return schema.parse(await response.json());
}

export function getDevToken(input: DevTokenRequest): Promise<DevTokenResponse> {
  return request("/api/v1/auth/dev-token", devTokenResponseSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function getHealth(): Promise<HealthResponse> {
  return request("/health", healthSchema);
}

export function uploadDocument(file: File, token: string): Promise<DocumentUploadAccepted> {
  const body = new FormData();
  body.set("file", file);
  return request("/api/v1/documents", documentAcceptedSchema, { method: "POST", body }, token);
}

export function getDocument(id: string, token: string): Promise<DocumentStatusResponse> {
  return request(`/api/v1/documents/${encodeURIComponent(id)}`, documentStatusSchema, {}, token);
}

export function searchDocuments(
  input: VectorQuerySchema,
  token: string,
): Promise<VectorQueryResponse> {
  return request(
    "/api/v1/search",
    vectorResponseSchema,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    token,
  );
}

export async function* streamChat(
  prompt: string,
  token: string,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await fetch(`${apiBase}/api/v1/chat/stream`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({ prompt, stream: true }),
    signal,
  });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const parsed = problemSchema.safeParse(body);
    throw new ApiError(
      parsed.success ? parsed.data.detail : `Falha na requisição (${response.status}).`,
      response.status,
      parsed.success ? parsed.data : undefined,
    );
  }
  if (!response.body) throw new ApiError("A resposta não contém um fluxo de dados.", response.status);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const event = parseSseFrame(frame);
        if (event) yield event;
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

function parseSseFrame(frame: string): ChatEvent | null {
  const eventName = frame.split(/\r?\n/).find((line) => line.startsWith("event:"))?.slice(6).trim();
  const data = frame
    .split(/\r?\n/)
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).trimStart())
    .join("\n");
  if (!data) return null;
  let payload: unknown;
  try {
    payload = JSON.parse(data);
  } catch {
    return null;
  }
  if (eventName === "error") {
    const problem = problemSchema.safeParse(payload);
    return problem.success ? { kind: "error", problem: problem.data } : null;
  }
  if (typeof payload === "object" && payload !== null && "token" in payload) {
    const tokenValue = payload.token;
    if (typeof tokenValue === "string") {
      return chatEventSchema.parse({ kind: "token", token: tokenValue });
    }
    if (tokenValue === null || ("done" in payload && payload.done === true)) {
      return chatEventSchema.parse({ kind: "done" });
    }
  }
  return null;
}
