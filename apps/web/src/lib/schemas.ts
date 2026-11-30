import { z } from "zod";
import type {
  DevTokenResponse,
  DocumentStatusResponse,
  DocumentUploadAccepted,
  HealthResponse,
  ProblemDetails,
  VectorQueryResponse,
} from "@rag/sdk";

export const devTokenResponseSchema: z.ZodType<DevTokenResponse> = z.object({
  access_token: z.string().min(1),
  token_type: z.string(),
});

export const documentAcceptedSchema: z.ZodType<DocumentUploadAccepted> = z.object({
  id: z.string().uuid(),
  filename: z.string(),
  status: z.enum(["pending", "processing", "ready", "failed"]),
  detail: z.string(),
});

export const documentStatusSchema: z.ZodType<DocumentStatusResponse> = z.object({
  id: z.string().uuid(),
  filename: z.string(),
  status: z.enum(["pending", "processing", "ready", "failed"]),
  tenant_id: z.string(),
  user_id: z.string(),
  error_message: z.string().nullable(),
  created_at: z.string(),
});

export const vectorResponseSchema: z.ZodType<VectorQueryResponse> = z.object({
  hits: z.array(
    z.object({
      chunk_id: z.string().uuid(),
      document_id: z.string().uuid(),
      content: z.string(),
      score: z.number(),
    }),
  ),
});

export const healthSchema: z.ZodType<HealthResponse> = z.object({
  status: z.string(),
  components: z.array(
    z.object({ name: z.string(), ok: z.boolean(), detail: z.string().nullable() }),
  ),
});

export const problemSchema: z.ZodType<ProblemDetails> = z.object({
  type: z.string(),
  title: z.string(),
  status: z.number(),
  detail: z.string(),
  instance: z.string(),
});

export const chatEventSchema = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("token"), token: z.string() }),
  z.object({ kind: z.literal("done") }),
  z.object({ kind: z.literal("error"), problem: problemSchema }),
]);

export type ChatEvent = z.infer<typeof chatEventSchema>;
