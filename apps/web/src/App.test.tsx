import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
import { useSession } from "./store/session";

function renderApp() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

describe("workspace RAG AI-First", () => {
  beforeEach(() => {
    localStorage.clear();
    useSession.getState().clearSession();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) return Response.json({ status: "ok", components: [] });
        if (url.endsWith("/api/v1/auth/dev-token")) {
          return Response.json({ access_token: "token", token_type: "bearer" });
        }
        return Response.json({ hits: [] });
      }),
    );
  });

  it("GIVEN visitante WHEN autentica no modo local THEN abre o workspace", async () => {
    renderApp();
    await userEvent.click(await screen.findByRole("button", { name: /acessar workspace/i }));
    expect(await screen.findByRole("heading", { name: /o que você quer descobrir hoje/i }))
      .toBeInTheDocument();
  });

  it("GIVEN uma pergunta WHEN recebe eventos SSE THEN mostra os tokens", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).endsWith("/health")) {
          return Response.json({ status: "ok", components: [] });
        }
        return new Response('data: {"token":"Olá!"}\n\ndata: {"token":null,"done":true}\n\n', {
          headers: { "Content-Type": "text/event-stream" },
        });
      }),
    );
    renderApp();
    const prompt = await screen.findByLabelText(/escreva sua pergunta/i);
    await userEvent.type(prompt, "O que dizem meus documentos?");
    fireEvent.submit(prompt.closest("form")!);
    expect(await screen.findByText("Olá!")).toBeInTheDocument();
  });

  it("GIVEN serviço degradado WHEN abre a tela THEN informa estado e mantém o login acessível", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ status: "degraded", components: [] })));
    renderApp();
    expect(await screen.findByText(/serviços parcialmente indisponíveis/i)).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /acessar workspace/i })).toBeEnabled();
  });

  it("GIVEN documento TXT WHEN envia arquivo THEN acompanha o processamento até pronto", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    const documentId = "00000000-0000-4000-8000-000000000001";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/health")) return Response.json({ status: "ok", components: [] });
        if (url.endsWith("/api/v1/documents") && init?.method === "POST") {
          return Response.json({
            id: documentId,
            filename: "brief.txt",
            status: "pending",
            detail: "Aceito",
          });
        }
        if (url.endsWith(`/api/v1/documents/${documentId}`)) {
          return Response.json({
            id: documentId,
            filename: "brief.txt",
            status: "ready",
            tenant_id: "demo",
            user_id: "demo-user",
            error_message: null,
            created_at: "2026-01-01T00:00:00Z",
          });
        }
        return Response.json({ hits: [] });
      }),
    );
    renderApp();
    const file = new File(["conteudo"], "brief.txt", { type: "text/plain" });
    await userEvent.upload(screen.getByLabelText(/selecionar documento/i), file);
    expect(await screen.findByText(/brief\.txt.*pronto para consulta/i)).toBeInTheDocument();
  });

  it("GIVEN autenticação local WHEN solicita token THEN envia os IDs do formulário", async () => {
    renderApp();
    await userEvent.click(await screen.findByRole("button", { name: /acessar workspace/i }));
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        "/api/v1/auth/dev-token",
        expect.objectContaining({ method: "POST" }),
      );
    });
  });
});
