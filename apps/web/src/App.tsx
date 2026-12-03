import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity, ArrowUp, ChevronDown, CircleHelp, FileText,
  Files, LoaderCircle, Menu, MessageSquareText, PanelLeftClose, PanelLeftOpen, Plus, ShieldCheck,
  Upload, X,
} from "lucide-react";
import { ApiError, getDevToken, getDocument, getHealth, searchDocuments, streamChat, uploadDocument } from "./lib/api";
import { useSession } from "./store/session";

interface Message {
  id: string;
  role: "assistant" | "user";
  content: string;
  pending?: boolean;
}

export default function App() {
  const token = useSession((state) => state.token);
  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [searching, setSearching] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
  const [mode, setMode] = useState<"chat" | "search">("chat");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [processingNoticeVisible, setProcessingNoticeVisible] = useState(true);
  const inputRef = useRef<HTMLInputElement>(null);
  const promptRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const sessionBootstrapStarted = useRef(false);
  const health = useQuery({ queryKey: ["health"], queryFn: getHealth, refetchInterval: 30_000 });
  const documentStatus = useQuery({
    queryKey: ["document", activeDocumentId],
    queryFn: () => getDocument(activeDocumentId!, token!),
    enabled: Boolean(activeDocumentId && token),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "ready" || status === "failed" ? false : 1500;
    },
  });

  const localSession = useMutation({
    mutationFn: getDevToken,
    onSuccess: (result, values) => {
      useSession.getState().setSession(result.access_token, values.user_id, values.tenant_id);
    },
    onError: (error) => setNotice(messageForError(error)),
  });
  const upload = useMutation({
    mutationFn: (file: File) => uploadDocument(file, token!),
    onSuccess: (document) => {
      setActiveDocumentId(document.id);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setNotice(`“${document.filename}” foi enviado. Estou preparando os trechos para busca.`);
    },
    onError: (error) => setNotice(messageForError(error)),
  });
  const requestDemoSession = useCallback(() => {
    const currentSession = useSession.getState();
    setNotice(null);
    localSession.mutate({
      user_id: currentSession.userId || "demo-user",
      tenant_id: currentSession.tenantId || "demonstracao-cdc",
    });
  }, [localSession.mutate]);

  useEffect(() => {
    if (sessionBootstrapStarted.current) return;
    sessionBootstrapStarted.current = true;
    requestDemoSession();
  }, [requestDemoSession]);
  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => {
    function focusPrompt(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        promptRef.current?.focus();
      }
    }
    window.addEventListener("keydown", focusPrompt);
    return () => window.removeEventListener("keydown", focusPrompt);
  }, []);
  useEffect(() => {
    if (documentStatus.data?.status === "ready") {
      setNotice(`“${documentStatus.data.filename}” está pronto para consulta.`);
    } else if (documentStatus.data?.status === "failed") {
      setNotice(documentStatus.data.error_message ?? "Não foi possível processar esse documento.");
    }
  }, [documentStatus.data]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (mode === "search") {
      void runSearch();
      return;
    }
    const question = prompt.trim();
    if (!token || !question || busy) return;
    const userMessage: Message = { id: crypto.randomUUID(), role: "user", content: question };
    const assistantMessage: Message = { id: crypto.randomUUID(), role: "assistant", content: "", pending: true };
    setMessages((current) => [...current, userMessage, assistantMessage]);
    setPrompt("");
    setNotice(null);
    setBusy(true);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      for await (const event of streamChat(question, token, controller.signal)) {
        if (event.kind === "token") {
          setMessages((current) => current.map((message) =>
            message.id === assistantMessage.id
              ? { ...message, content: message.content + event.token, pending: false }
              : message,
          ));
        } else if (event.kind === "done") {
          setMessages((current) => current.map((message) =>
            message.id === assistantMessage.id ? { ...message, pending: false } : message,
          ));
        } else {
          setMessages((current) => current.filter((message) => message.id !== assistantMessage.id));
          setNotice(event.problem.detail);
        }
      }
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) {
        setMessages((current) => current.filter((message) => message.id !== assistantMessage.id));
        setNotice(messageForError(error));
      }
    } finally {
      setMessages((current) => current.map((message) =>
        message.id === assistantMessage.id ? { ...message, pending: false } : message,
      ));
      setBusy(false);
      abortRef.current = null;
    }
  }

  async function runSearch() {
    if (!token || !prompt.trim() || searching) return;
    setSearching(true);
    try {
      const result = await searchDocuments({ query: prompt.trim(), top_k: 5 }, token);
      setMessages((current) => [...current, {
        id: crypto.randomUUID(), role: "assistant",
        content: result.hits.length
          ? result.hits.map((hit, index) => `Trecho ${index + 1} · ${Math.round(hit.score * 100)}%\n${hit.content}`).join("\n\n")
          : "Não encontrei trechos relevantes no CDC nem nos documentos enviados.",
      }]);
      setPrompt("");
    } catch (error) {
      setNotice(messageForError(error));
    } finally {
      setSearching(false);
    }
  }

  function showHelp() {
    setNotice("Faça perguntas sobre o CDC sem enviar arquivos. Opcionalmente, envie um PDF ou TXT relacionado ao consumo para comparar com a lei. Buscar trechos mostra as fontes sem gerar resposta.");
  }

  function showActivity() {
    const apiState = health.data?.status === "ok" ? "API online" : "API indisponível ou verificando";
    const fileState = documentStatus.data
      ? `${documentStatus.data.filename}: ${statusLabel(documentStatus.data.status)}`
      : "nenhum documento enviado nesta sessão";
    setNotice(`${apiState}; ${fileState}.`);
  }

  function chooseFile(file?: File) {
    if (!file || !token) return;
    if (!/^(application\/pdf|text\/plain)$/.test(file.type) && !/\.(pdf|txt)$/i.test(file.name)) {
      setNotice("Escolha um arquivo PDF ou TXT.");
      return;
    }
    upload.mutate(file);
    setProcessingNoticeVisible(true);
  }

  return (
      <div id="inicio" className="app-shell min-h-screen bg-canvas text-ink">
      {sidebarOpen && <button aria-label="Fechar navegação" className="fixed inset-0 z-30 bg-ink/30 md:hidden" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar fixed inset-y-0 left-0 z-40 w-[296px] flex-col border-r border-outline-variant bg-white p-4 transition-transform duration-surface-enter md:flex ${sidebarOpen ? "flex" : "hidden"} ${sidebarCollapsed ? "md:hidden" : ""}`}>
        <a className="brand flex items-center gap-3 px-2" href="#inicio" aria-label="RAG AI-First início">
          <span className="flex flex-col"><strong className="text-[15px] tracking-[-0.04em]">RAG AI-First</strong><small className="mt-0.5 text-[10px] font-medium tracking-[0.12em] text-slate-400">DOCS ASSISTANT</small></span>
        </a>
        <button type="button" className="absolute right-3 top-5 hidden rounded-md p-2 text-variant hover:bg-active-tint hover:text-moss md:block" title="Esconder menu lateral" aria-label="Esconder menu lateral" onClick={() => setSidebarCollapsed(true)}><PanelLeftClose size={18} /></button>

        <button className="new-chat mt-9 flex h-11 items-center justify-center gap-2 rounded-xl bg-ink text-sm font-semibold text-white transition hover:bg-[#2b3935]" onClick={() => { abortRef.current?.abort(); setMessages([]); setPrompt(""); setNotice(null); setMode("chat"); }}>
          <Plus size={17} /> Nova conversa <kbd className="ml-auto mr-2 hidden rounded border border-white/20 px-1.5 py-0.5 text-[10px] text-white/70 lg:inline">⌘ K</kbd>
        </button>

        <div className="mt-8 flex flex-col gap-1 px-2"><span className="text-xs font-medium text-variant">Workspace</span><span className="truncate text-sm font-semibold">Estudo do CDC</span></div>
        <nav className="mt-3 flex flex-col gap-1" aria-label="Navegação principal">
          <a href="#conversa" className="nav-item active flex h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-semibold"><MessageSquareText size={16} /> Assistente</a>
          <button onClick={() => { setSidebarOpen(false); document.getElementById("fontes")?.scrollIntoView?.({ behavior: "smooth", block: "center" }); }} className="nav-item flex h-10 items-center gap-3 rounded-lg px-3 text-left text-[13px] font-medium text-slate-500 hover:bg-slate-50"><Files size={16} /> Meus documentos <span className="ml-auto rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">{activeDocumentId ? "2" : "1"}</span></button>
        </nav>

        <div className="mt-9 flex items-center justify-between px-2 text-[10px] font-bold uppercase tracking-[0.15em] text-slate-400">
          <span>Fontes recentes</span>
          <button onClick={() => inputRef.current?.click()} className="text-slate-400 hover:text-ink" aria-label="Adicionar documento"><Plus size={14} /></button>
        </div>
        <div className="mt-3 space-y-1">
          <div className="flex flex-col gap-1 rounded-lg border border-outline-variant bg-active-tint p-2.5">
            <span className="flex items-center gap-2 text-sm font-semibold"><ShieldCheck size={15} className="text-moss" /> Código de Defesa do Consumidor</span>
            <span className="flex items-center justify-between pl-6 font-mono text-xs text-variant"><span>Lei 8.078/90</span><span className="rounded-full bg-highlight-tint px-2 py-0.5 font-sans text-on-success-container">Pronto</span></span>
          </div>
          {documentStatus.data ? <div className="flex flex-col gap-1 rounded-lg border border-outline-variant bg-white p-2.5">
            <span className="flex min-w-0 items-center gap-2 text-sm font-medium"><FileText size={15} className="shrink-0 text-moss" /><span className="truncate">{documentStatus.data.filename}</span></span>
            <span className="flex justify-end pl-6 text-xs text-variant"><span className="rounded-full bg-active-tint px-2 py-0.5">{statusLabel(documentStatus.data.status)}</span></span>
          </div> : <p className="px-2.5 py-2 text-xs text-variant">Seus documentos enviados aparecer?o aqui.</p>}
        </div>

        <div className="mt-auto rounded-xl border border-[#e8efec] bg-[#f6faf8] p-3.5">
          <div className="flex items-center gap-2 text-[11px] font-semibold"><ShieldCheck size={15} className="text-moss" /> Workspace local de estudo</div>
          <p className="mb-0 mt-1.5 text-[10px] leading-relaxed text-slate-500">Arquivos enviados ficam vinculados a este ambiente.</p>
        </div>
      </aside>

      <main className={`main-area flex min-h-screen flex-col transition-[margin] ${sidebarCollapsed ? "md:ml-0" : "md:ml-[296px]"}`}>
        <header className="topbar sticky top-0 z-10 flex h-[62px] items-center justify-between border-b border-[#eaedf0] bg-white/90 px-5 backdrop-blur md:px-9">
          <div className="flex min-w-0 items-center gap-2 text-xs text-variant">{sidebarCollapsed && <button className="grid size-9 shrink-0 place-items-center rounded-lg text-variant hover:bg-active-tint md:flex" aria-label="Abrir menu lateral" title="Abrir menu lateral" onClick={() => setSidebarCollapsed(false)}><PanelLeftOpen size={19} /></button>}<button className="grid size-9 shrink-0 place-items-center rounded-lg text-variant hover:bg-active-tint md:hidden" aria-label="Abrir navegação" onClick={() => setSidebarOpen(true)}><Menu size={19} /></button><span className="truncate font-semibold text-ink">Código de Defesa do Consumidor</span><span>/</span><span className="truncate">Assistente</span></div>
          <div className="flex items-center gap-4">
            <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Ajuda" onClick={showHelp}><CircleHelp size={17} /></button>
            <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Atividade" onClick={showActivity}><Activity size={17} /></button>
          </div>
        </header>

        <>
            {processingNoticeVisible && (documentStatus.data?.status === "pending" || documentStatus.data?.status === "processing") && <div role="status" className="mx-auto mt-4 flex w-full max-w-[768px] items-center justify-between gap-3 rounded-lg border border-outline-variant bg-active-tint px-4 py-3 text-sm text-ink"><span className="flex items-center gap-2"><LoaderCircle size={16} className="animate-spin text-moss" />Processando {documentStatus.data.filename} para busca?</span><button aria-label="Fechar aviso de processamento" onClick={() => setProcessingNoticeVisible(false)} className="rounded p-1 text-variant hover:bg-white"><X size={16} /></button></div>}
            <div id="conversa" className="conversation-scroll mx-auto flex w-full max-w-[768px] flex-1 flex-col px-5 pb-5 pt-10 md:px-10 md:pt-12">
              {messages.length === 0 ? (
                <section className="welcome-block flex flex-1 flex-col items-center justify-center pb-12 text-center">
                  <h1 className="mt-3 max-w-[570px] text-[32px] font-semibold leading-[1.15] tracking-[-0.055em] text-ink md:text-[42px]">Código de Defesa do Consumidor</h1>
                  <p className="mt-4 max-w-[490px] text-[13px] leading-[1.8] text-slate-500 md:text-sm">Faça perguntas sobre artigos e direitos do consumidor sem enviar arquivos. Se quiser, compare contratos, termos ou garantias com o CDC.</p>

                  <div className="mt-8 grid w-full max-w-[680px] grid-cols-1 gap-3 sm:grid-cols-3">
                    <Suggestion icon={<ShieldCheck size={15} />} title="Direitos básicos" text="Entenda o Art. 6º do CDC" onClick={() => setPrompt("Quais são os direitos básicos do consumidor no Art. 6º do CDC?")} />
                    <Suggestion icon={<FileText size={15} />} title="Compra pela internet" text="Consulte o prazo do Art. 49" onClick={() => setPrompt("Qual é o prazo para desistir de uma compra pela internet segundo o Art. 49 do CDC?")} />
                    <Suggestion icon={<Activity size={15} />} title="Artigo vetado" text="Entenda o Art. 11 do CDC" onClick={() => setPrompt("O que significa o Art. 11 do CDC estar vetado?")} />
                  </div>

                  <button id="fontes" className={`upload-zone mt-5 flex w-full max-w-[650px] items-center gap-3 rounded-xl border border-dashed px-4 py-3 text-left transition ${dragging ? "border-moss bg-[#f0f8f4]" : "border-[#dce2e6] bg-white/70 hover:border-[#a8c8bb] hover:bg-white"}`}
                    onClick={() => inputRef.current?.click()}
                    onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files.item(0) ?? undefined); }}
                    disabled={upload.isPending}>
                    <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-[#eef4f1] text-moss">{upload.isPending ? <LoaderCircle className="animate-spin" size={17} /> : <Upload size={17} />}</span>
                    <span className="min-w-0 flex-1"><span className="block text-[12px] font-semibold text-ink">{upload.isPending ? "Enviando documento…" : "Comparar documento com o CDC (opcional)"}</span><span className="mt-1 block text-[10px] text-slate-400">Contrato, termo ou garantia · PDF ou TXT · arraste ou procure no dispositivo</span></span>
                    <span className="hidden rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px] font-semibold text-slate-500 sm:inline-flex">Procurar</span>
                  </button>
                  {documentStatus.data && <div className="mt-2 flex items-center gap-2 text-[10px] text-slate-500"><span className={`size-1.5 rounded-full ${documentStatus.data.status === "ready" ? "bg-emerald-500" : documentStatus.data.status === "failed" ? "bg-red-500" : "animate-pulse bg-amber-400"}`} />{documentStatus.data.filename}: {statusLabel(documentStatus.data.status)}</div>}
                </section>
              ) : (
                <section className="messages space-y-7 pb-8" aria-label="Mensagens da conversa" aria-live="polite">
                  <div className="mb-7 flex items-center justify-between border-b border-slate-200 pb-4"><div><h1 className="text-sm font-semibold">Conversa sobre o CDC e seus documentos</h1><p className="mt-1 text-[11px] text-slate-400">As respostas usam o CDC interno e, quando enviados, seus documentos autorizados.</p></div><button className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100" aria-label="Limpar conversa" onClick={() => { abortRef.current?.abort(); setMessages([]); }}><X size={15} /></button></div>
                  {messages.map((message) => <article key={message.id} className={`flex gap-3 ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                    {message.role === "assistant" && <div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#e6f2ed] text-moss"><MessageSquareText size={15} /></div>}
                    <div className={`max-w-[82%] rounded-2xl px-4 py-3 text-[13px] leading-[1.75] ${message.role === "user" ? "rounded-br-md bg-ink text-white" : "rounded-tl-md border border-slate-100 bg-white text-slate-700 shadow-sm"}`}>
                      {message.content.split("\n").map((part, index) => <p key={`${message.id}-${index}`} className={index ? "mt-2 whitespace-pre-wrap" : "whitespace-pre-wrap"}>{part}</p>)}
                      {message.pending && <span className="mt-1 inline-flex items-center gap-2 text-[11px] text-slate-400"><span className="typing-dot" /> Escrevendo</span>}
                    </div>
                  </article>)}
                </section>
              )}
              {notice && <div className="notice-row mb-2 flex items-start justify-between gap-3 rounded-lg border border-[#e7ece9] bg-white px-3.5 py-3 text-[11px] text-slate-600 shadow-sm" role="status"><span>{notice}</span>{!token && localSession.isError && <button type="button" className="shrink-0 font-semibold text-moss" onClick={requestDemoSession}>Tentar novamente</button>}<button aria-label="Fechar aviso" onClick={() => setNotice(null)}><X size={14} /></button></div>}
            </div>

            <div className="composer-wrap sticky bottom-0 mx-auto w-full max-w-[768px] bg-gradient-to-t from-canvas via-canvas to-transparent px-5 pb-5 pt-3 md:px-10 md:pb-6">
              <form className="composer relative rounded-2xl border border-[#dfe5e7] bg-white p-2 shadow-[0_8px_30px_rgba(20,35,31,0.07)] focus-within:border-[#a8c8bb]" onSubmit={sendMessage}>
                <label className="sr-only" htmlFor="chat-prompt">Escreva sua pergunta</label>
                <textarea ref={promptRef} id="chat-prompt" rows={2} value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder={token ? "Pergunte sobre o CDC ou um documento…" : localSession.isPending ? "Conectando ao assistente…" : "Aguardando conexão com a API…"} disabled={!token} className="max-h-32 min-h-[55px] w-full resize-y bg-transparent px-2.5 py-2 text-[13px] text-ink outline-none placeholder:text-slate-400 disabled:cursor-wait" onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
                <div className="flex items-center justify-between px-1 pb-0.5">
                  <div className="flex items-center gap-1 rounded-lg bg-canvas p-1" role="group" aria-label="Modo da consulta">
                    <button type="button" aria-pressed={mode === "chat"} onClick={() => setMode("chat")} className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${mode === "chat" ? "bg-active-tint text-moss" : "text-variant hover:bg-white"}`}>Chat</button>
                    <button type="button" aria-pressed={mode === "search"} onClick={() => setMode("search")} className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${mode === "search" ? "bg-active-tint text-moss" : "text-variant hover:bg-white"}`}>Busca</button>
                  </div>
                  <div className="flex items-center gap-2"><span className="hidden text-[9px] text-slate-400 sm:inline">Enter para enviar · Shift + Enter para nova linha</span>{busy ? <button type="button" className="grid size-8 place-items-center rounded-lg bg-red-50 text-red-600 hover:bg-red-100" aria-label="Parar geração" onClick={() => abortRef.current?.abort()}><X size={16} /></button> : <button type="submit" className="grid size-8 place-items-center rounded-lg bg-moss text-white transition hover:bg-[#145b48] disabled:cursor-not-allowed disabled:bg-slate-200" aria-label={mode === "search" ? "Buscar trechos" : "Enviar pergunta"} disabled={!token || !prompt.trim() || searching}><ArrowUp size={17} /></button>}</div>
                </div>
              </form>
              <p className="mt-3 text-center text-[9px] text-slate-400">As respostas são geradas por IA e podem conter imprecisões. Confira as informações nas fontes.</p>
            </div>
        </>
      </main>
      <input ref={inputRef} className="sr-only" type="file" accept="application/pdf,text/plain,.pdf,.txt" aria-label="Selecionar documento" onChange={(event) => { chooseFile(event.currentTarget.files?.item(0) ?? undefined); event.currentTarget.value = ""; }} />
    </div>
  );
}

function Suggestion({ icon, title, text, onClick }: { icon: ReactNode; title: string; text: string; onClick: () => void }) {
  return <button className="suggestion-card flex min-h-[78px] items-start gap-2.5 rounded-xl border border-[#e9edef] bg-white px-3 py-3 text-left transition hover:-translate-y-0.5 hover:border-[#cbded5] hover:shadow-sm" onClick={onClick}>
    <span className="mt-0.5 text-moss">{icon}</span><span><span className="block text-[10px] font-semibold text-ink">{title}</span><span className="mt-1 block text-[9px] leading-relaxed text-slate-400">{text}</span></span><ChevronDown className="ml-auto mt-0.5 rotate-[-90deg] text-slate-300" size={12} />
  </button>;
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = { pending: "na fila", processing: "processando", ready: "pronto para buscar", failed: "falhou" };
  return labels[status] ?? status;
}

function messageForError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : "Ocorreu um erro inesperado. Tente novamente.";
}
