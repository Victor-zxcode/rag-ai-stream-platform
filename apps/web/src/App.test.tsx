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

function devTokenResponse() {
  return Response.json({ access_token: "token", token_type: "bearer" });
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
        if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
        return Response.json({ hits: [] });
      }),
    );
  });

  it("GIVEN visitante WHEN abre o app THEN entra direto no estudo do CDC", async () => {
    renderApp();
    expect(await screen.findByRole("heading", { name: "Código de Defesa do Consumidor" }))
      .toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /entrar no workspace/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /comparar documento com o cdc \(opcional\)/i }))
      .toBeInTheDocument();
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        "/api/v1/auth/dev-token",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            user_id: "demo-user",
            tenant_id: "demonstracao-cdc",
          }),
        }),
      );
    });
    await userEvent.click(screen.getByRole("button", { name: /direitos básicos/i }));
    expect(screen.getByLabelText(/escreva sua pergunta/i)).toHaveValue(
      "Quais são os direitos básicos do consumidor no Art. 6º do CDC?",
    );
  });

  it("GIVEN uma pergunta WHEN recebe eventos SSE THEN mostra os tokens", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) {
          return Response.json({ status: "ok", components: [] });
        }
        if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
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

  it("GIVEN serviço degradado WHEN abre o app THEN mantém o chat e informa a atividade", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health")) return Response.json({ status: "degraded", components: [] });
      if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
      return Response.json({});
    }));
    renderApp();
    expect(await screen.findByRole("heading", { name: "Código de Defesa do Consumidor" }))
      .toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Atividade" }));
    expect(await screen.findByText(/API indisponível ou verificando/i)).toBeInTheDocument();
    expect(screen.queryByText(/Sistemas operacionais/i)).not.toBeInTheDocument();
  });

  it("GIVEN documento TXT WHEN envia arquivo THEN acompanha o processamento até pronto", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    const documentId = "00000000-0000-4000-8000-000000000001";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/health")) return Response.json({ status: "ok", components: [] });
        if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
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

  it("GIVEN uma sessão local WHEN abre o app THEN preserva a identidade ao renovar o token", async () => {
    useSession.getState().setSession("expired-token", "study-user", "study-tenant");
    renderApp();
    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        "/api/v1/auth/dev-token",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            user_id: "study-user",
            tenant_id: "study-tenant",
          }),
        }),
      );
    });
    expect(screen.queryByRole("button", { name: "Sair" })).not.toBeInTheDocument();
  });


  it("GIVEN workspace WHEN busca trechos THEN mostra resultado e atividade", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health")) return Response.json({ status: "ok", components: [] });
      if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
      if (url.endsWith("/api/v1/search")) return Response.json({ hits: [{
        chunk_id: "00000000-0000-4000-8000-000000000002",
        document_id: "00000000-0000-4000-8000-000000000001",
        content: "CDC test result", score: 0.91,
      }] });
      return Response.json({});
    }));
    renderApp();
    await userEvent.click(await screen.findByRole("button", { name: "Ajuda" }));
    expect(await screen.findByText(/envie um PDF ou TXT/i)).toBeInTheDocument();
    const prompt = screen.getByLabelText(/escreva sua pergunta/i);
    await userEvent.type(prompt, "clausula abusiva");
    await userEvent.click(screen.getByRole("button", { name: "Busca" }));
    await userEvent.click(screen.getByRole("button", { name: "Buscar trechos" }));
    expect(await screen.findByText(/CDC test result/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Atividade" }));
    expect(await screen.findByText(/API online/)).toBeInTheDocument();
  });

  it("GIVEN workspace WHEN usa atalho e nova conversa THEN foca e limpa o rascunho", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    renderApp();
    const prompt = await screen.findByLabelText(/escreva sua pergunta/i);
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    expect(prompt).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: /meus documentos/i }));
    expect(screen.getByRole("button", { name: /adicionar documento/i })).toBeInTheDocument();
    await userEvent.type(prompt, "draft");
    await userEvent.click(screen.getByRole("button", { name: /nova conversa/i }));
    expect(prompt).toHaveValue("");
  });

  it("GIVEN arquivo de tipo nao aceito WHEN selecionado THEN informa erro sem fazer upload", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    renderApp();
    const file = new File(["not a pdf"], "invalid.exe", { type: "application/octet-stream" });
    const files = { 0: file, length: 1, item: (index: number) => index === 0 ? file : null };
    fireEvent.change(screen.getByLabelText(/selecionar documento/i), { target: { files } });
    expect(await screen.findByText(/escolha um arquivo PDF ou TXT/i)).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalledWith("/api/v1/documents", expect.anything());
  });


  it("GIVEN a API retorna erro SSE WHEN envia pergunta THEN exibe detalhe e libera composer", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health")) return Response.json({ status: "ok", components: [] });
      if (url.endsWith("/api/v1/auth/dev-token")) return devTokenResponse();
      return new Response('event: error\ndata: {"type":"about:blank","title":"Indisponivel","status":503,"detail":"Gemini offline","instance":"/api/v1/chat/stream"}\n\n', {
        headers: { "Content-Type": "text/event-stream" },
      });
    }));
    renderApp();
    const prompt = await screen.findByLabelText(/escreva sua pergunta/i);
    await userEvent.type(prompt, "pergunta teste");
    fireEvent.submit(prompt.closest("form")!);
    expect(await screen.findByText("Gemini offline")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /enviar pergunta/i })).toBeDisabled();
  });

  it("GIVEN conversa ativa WHEN cancela streaming THEN aborta pedido e habilita envio", async () => {
    useSession.getState().setSession("token", "demo-user", "demo");
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/health")) return Promise.resolve(Response.json({ status: "ok", components: [] }));
      if (String(input).endsWith("/api/v1/auth/dev-token")) return Promise.resolve(devTokenResponse());
      return new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
      });
    }));
    renderApp();
    const prompt = await screen.findByLabelText(/escreva sua pergunta/i);
    await userEvent.type(prompt, "cancelar teste");
    fireEvent.submit(prompt.closest("form")!);
    const stop = await screen.findByRole("button", { name: /parar gera/i });
    await userEvent.click(stop);
    expect(await screen.findByRole("button", { name: /enviar pergunta/i })).toBeDisabled();
  });

});
