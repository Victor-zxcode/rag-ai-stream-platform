import { useEffect, useRef, useState, type FormEvent } from "react";
import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity, ArrowDown, ArrowUp, ChevronDown, CircleHelp, FileText,
  Files, LoaderCircle, LockKeyhole, LogOut, MessageSquareText, Plus, ShieldCheck,
  Sparkles, Upload, X,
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
  const userId = useSession((state) => state.userId);
  const tenantId = useSession((state) => state.tenantId);
  const clearSession = useSession((state) => state.clearSession);
  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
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

  const login = useMutation({
    mutationFn: getDevToken,
    onSuccess: (result, values) => {
      useSession.getState().setSession(result.access_token, values.user_id, values.tenant_id);
      setNotice(null);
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

  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => {
    if (documentStatus.data?.status === "ready") {
      setNotice(`“${documentStatus.data.filename}” está pronto para consulta.`);
    } else if (documentStatus.data?.status === "failed") {
      setNotice(documentStatus.data.error_message ?? "Não foi possível processar esse documento.");
    }
  }, [documentStatus.data]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
    if (!token || !prompt.trim()) return;
    try {
      const result = await searchDocuments({ query: prompt.trim(), top_k: 5 }, token);
      setMessages((current) => [...current, {
        id: crypto.randomUUID(), role: "assistant",
        content: result.hits.length
          ? result.hits.map((hit, index) => `Trecho ${index + 1} · ${Math.round(hit.score * 100)}%\n${hit.content}`).join("\n\n")
          : "Não encontrei trechos relevantes nos seus documentos.",
      }]);
      setPrompt("");
    } catch (error) {
      setNotice(messageForError(error));
    }
  }

  function chooseFile(file?: File) {
    if (!file || !token) return;
    if (!/^(application\/pdf|text\/plain)$/.test(file.type) && !/\.(pdf|txt)$/i.test(file.name)) {
      setNotice("Escolha um arquivo PDF ou TXT.");
      return;
    }
    upload.mutate(file);
  }

  const serviceOnline = health.data?.status === "ok";

  return (
    <div className="app-shell min-h-screen bg-canvas text-ink">
      <aside className="sidebar fixed inset-y-0 left-0 z-20 hidden w-[254px] flex-col border-r border-[#e9ecef] bg-white px-4 pb-4 pt-5 md:flex">
        <a className="brand flex items-center gap-3 px-2" href="#inicio" aria-label="RAG AI-First início">
          <span className="brand-mark grid size-10 place-items-center rounded-[14px] bg-moss text-white"><Sparkles size={20} /></span>
          <span className="flex flex-col"><strong className="text-[15px] tracking-[-0.04em]">RAG AI-First</strong><small className="mt-0.5 text-[10px] font-medium tracking-[0.12em] text-slate-400">DOCS ASSISTANT</small></span>
        </a>

        <button className="new-chat mt-9 flex h-11 items-center justify-center gap-2 rounded-xl bg-ink text-sm font-semibold text-white transition hover:bg-[#2b3935]" onClick={() => { setMessages([]); setNotice(null); }}>
          <Plus size={17} /> Nova conversa <kbd className="ml-auto mr-2 hidden rounded border border-white/20 px-1.5 py-0.5 text-[10px] text-white/70 lg:inline">⌘ K</kbd>
        </button>

        <div className="mt-9 px-2 text-[10px] font-bold uppercase tracking-[0.15em] text-slate-400">Workspace</div>
        <nav className="mt-3 flex flex-col gap-1" aria-label="Navegação principal">
          <a href="#conversa" className="nav-item active flex h-10 items-center gap-3 rounded-lg px-3 text-[13px] font-semibold"><MessageSquareText size={16} /> Assistente</a>
          <button className="nav-item flex h-10 items-center gap-3 rounded-lg px-3 text-left text-[13px] font-medium text-slate-500 hover:bg-slate-50"><Files size={16} /> Meus documentos <span className="ml-auto rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500">{activeDocumentId ? "1" : "0"}</span></button>
        </nav>

        <div className="mt-9 flex items-center justify-between px-2 text-[10px] font-bold uppercase tracking-[0.15em] text-slate-400">
          <span>Fontes recentes</span>
          <button onClick={() => inputRef.current?.click()} className="text-slate-400 hover:text-ink" aria-label="Adicionar documento"><Plus size={14} /></button>
        </div>
        <div className="mt-3 space-y-1">
          {documentStatus.data ? (
            <div className="flex items-start gap-2.5 rounded-lg px-2.5 py-2.5">
              <FileText className="mt-0.5 shrink-0 text-[#cf5b55]" size={15} />
              <span className="min-w-0"><span className="block truncate text-[12px] font-medium">{documentStatus.data.filename}</span><span className="mt-1 block text-[10px] capitalize text-slate-400">{statusLabel(documentStatus.data.status)}</span></span>
            </div>
          ) : <p className="px-2.5 py-2 text-[11px] text-slate-400">Seus arquivos aparecerão aqui.</p>}
        </div>

        <div className="mt-auto rounded-xl border border-[#e8efec] bg-[#f6faf8] p-3.5">
          <div className="flex items-center gap-2 text-[11px] font-semibold"><ShieldCheck size={15} className="text-moss" /> Seus dados estão isolados</div>
          <p className="mb-0 mt-1.5 text-[10px] leading-relaxed text-slate-500">Cada busca respeita as permissões da sua conta.</p>
        </div>
        <div className="mt-4 flex items-center gap-2.5 border-t border-slate-100 px-1 pt-4">
          <div className="grid size-8 shrink-0 place-items-center rounded-full bg-[#dcebe5] text-[11px] font-bold text-moss">{userId.slice(0, 1).toUpperCase() || "V"}</div>
          <div className="min-w-0 flex-1"><div className="truncate text-[11px] font-semibold">{userId || "Visitante"}</div><div className="truncate text-[10px] text-slate-400">{tenantId || "Ambiente local"}</div></div>
          {token && <button className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-ink" aria-label="Sair" onClick={() => { abortRef.current?.abort(); clearSession(); setMessages([]); }}><LogOut size={15} /></button>}
        </div>
      </aside>

      <main className="main-area flex min-h-screen flex-col md:ml-[254px]">
        <header className="topbar sticky top-0 z-10 flex h-[62px] items-center justify-between border-b border-[#eaedf0] bg-white/90 px-5 backdrop-blur md:px-9">
          <div className="flex items-center gap-2 text-[12px] text-slate-400"><span className="font-medium text-ink">Workspace</span><span>/</span><span>Assistente</span></div>
          <div className="flex items-center gap-4">
            <div className="hidden items-center gap-1.5 text-[10px] font-medium text-slate-500 sm:flex"><span className={`size-1.5 rounded-full ${serviceOnline ? "bg-emerald-500" : "bg-amber-400"}`} />{health.isLoading ? "Verificando serviços" : serviceOnline ? "Sistemas operacionais" : "Serviços parcialmente indisponíveis"}</div>
            <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Ajuda"><CircleHelp size={17} /></button>
            <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Atividade"><Activity size={17} /></button>
          </div>
        </header>

        {!token ? (
          <section className="flex flex-1 items-center justify-center px-5 py-12">
            <form className="login-card w-full max-w-[420px] rounded-2xl border border-slate-200 bg-white p-7 shadow-soft" onSubmit={(event) => { event.preventDefault(); const data = new FormData(event.currentTarget); login.mutate({ user_id: String(data.get("user")), tenant_id: String(data.get("tenant")) }); }}>
              <div className="grid size-12 place-items-center rounded-2xl bg-[#e8f3ef] text-moss"><LockKeyhole size={21} /></div>
              <h1 className="mt-5 text-2xl font-bold tracking-tight">Entre no seu espaço</h1>
              <p className="mt-2 text-sm leading-relaxed text-slate-500">Use a autenticação de desenvolvimento para experimentar o assistente com seus documentos.</p>
              <label className="mt-6 block text-xs font-semibold text-slate-600" htmlFor="user-id">ID de usuário</label>
              <input className="form-input mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none transition focus:border-moss focus:ring-2 focus:ring-moss/10" id="user-id" name="user" defaultValue="demo-user" required minLength={1} maxLength={64} />
              <label className="mt-4 block text-xs font-semibold text-slate-600" htmlFor="tenant-id">ID do workspace</label>
              <input className="form-input mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none transition focus:border-moss focus:ring-2 focus:ring-moss/10" id="tenant-id" name="tenant" defaultValue="demo" required minLength={1} maxLength={64} />
              {notice && <p className="mt-4 rounded-lg bg-red-50 px-3 py-2.5 text-xs text-red-700" role="alert">{notice}</p>}
              <button className="mt-6 flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-moss text-sm font-semibold text-white transition hover:bg-[#145b48] disabled:opacity-60" disabled={login.isPending}>
                {login.isPending ? <LoaderCircle className="animate-spin" size={16} /> : null} Acessar workspace <ArrowDown size={15} />
              </button>
              <p className="mt-4 text-center text-[10px] leading-relaxed text-slate-400">Esta opção usa o endpoint de token de desenvolvimento e deve permanecer desativada em produção.</p>
            </form>
          </section>
        ) : (
          <>
            <div className="conversation-scroll mx-auto flex w-full max-w-[910px] flex-1 flex-col px-5 pb-5 pt-10 md:px-10 md:pt-12">
              {messages.length === 0 ? (
                <section className="welcome-block flex flex-1 flex-col items-center justify-center pb-12 text-center">
                  <div className="hero-icon relative grid size-[62px] place-items-center rounded-[21px] bg-[#e6f2ed] text-moss"><Sparkles size={27} /><span className="absolute -right-1 -top-1 size-3 rounded-full border-2 border-canvas bg-[#79b99f]" /></div>
                  <div className="mt-6 text-[10px] font-bold uppercase tracking-[0.19em] text-moss">Assistente de conhecimento</div>
                  <h1 className="mt-3 max-w-[570px] text-[32px] font-semibold leading-[1.15] tracking-[-0.055em] text-ink md:text-[42px]">O que você quer <span className="text-moss">descobrir</span> hoje?</h1>
                  <p className="mt-4 max-w-[490px] text-[13px] leading-[1.8] text-slate-500 md:text-sm">Converse com seus documentos e encontre as respostas que importam. Suas fontes permanecem privadas e protegidas.</p>

                  <div className="mt-8 grid w-full max-w-[650px] grid-cols-1 gap-3 sm:grid-cols-3">
                    <Suggestion icon={<FileText size={15} />} title="Resuma um documento" text="Destaque os pontos principais" onClick={() => setPrompt("Resuma os pontos principais dos meus documentos.")} />
                    <Suggestion icon={<Activity size={15} />} title="Encontre uma informação" text="Pesquise nas suas fontes" onClick={() => setPrompt("Encontre as informações mais importantes nos meus documentos.")} />
                    <Suggestion icon={<ShieldCheck size={15} />} title="Compare conteúdos" text="Cruze detalhes entre arquivos" onClick={() => setPrompt("Compare os principais pontos dos documentos enviados.")} />
                  </div>

                  <button className={`upload-zone mt-5 flex w-full max-w-[650px] items-center gap-3 rounded-xl border border-dashed px-4 py-3 text-left transition ${dragging ? "border-moss bg-[#f0f8f4]" : "border-[#dce2e6] bg-white/70 hover:border-[#a8c8bb] hover:bg-white"}`}
                    onClick={() => inputRef.current?.click()}
                    onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files.item(0) ?? undefined); }}
                    disabled={upload.isPending}>
                    <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-[#eef4f1] text-moss">{upload.isPending ? <LoaderCircle className="animate-spin" size={17} /> : <Upload size={17} />}</span>
                    <span className="min-w-0 flex-1"><span className="block text-[12px] font-semibold text-ink">{upload.isPending ? "Enviando documento…" : "Adicione documentos ao seu workspace"}</span><span className="mt-1 block text-[10px] text-slate-400">PDF ou TXT · arraste um arquivo ou procure no dispositivo</span></span>
                    <span className="hidden rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px] font-semibold text-slate-500 sm:inline-flex">Procurar</span>
                  </button>
                  {documentStatus.data && <div className="mt-2 flex items-center gap-2 text-[10px] text-slate-500"><span className={`size-1.5 rounded-full ${documentStatus.data.status === "ready" ? "bg-emerald-500" : documentStatus.data.status === "failed" ? "bg-red-500" : "animate-pulse bg-amber-400"}`} />{documentStatus.data.filename}: {statusLabel(documentStatus.data.status)}</div>}
                </section>
              ) : (
                <section className="messages space-y-7 pb-8" aria-label="Mensagens da conversa" aria-live="polite">
                  <div className="mb-7 flex items-center justify-between border-b border-slate-200 pb-4"><div><h1 className="text-sm font-semibold">Conversa com seus documentos</h1><p className="mt-1 text-[11px] text-slate-400">As respostas usam apenas fontes autorizadas para seu workspace.</p></div><button className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100" aria-label="Limpar conversa" onClick={() => setMessages([])}><X size={15} /></button></div>
                  {messages.map((message) => <article key={message.id} className={`flex gap-3 ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                    {message.role === "assistant" && <div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#e6f2ed] text-moss"><Sparkles size={15} /></div>}
                    <div className={`max-w-[82%] rounded-2xl px-4 py-3 text-[13px] leading-[1.75] ${message.role === "user" ? "rounded-br-md bg-ink text-white" : "rounded-tl-md border border-slate-100 bg-white text-slate-700 shadow-sm"}`}>
                      {message.content.split("\n").map((part, index) => <p key={`${message.id}-${index}`} className={index ? "mt-2 whitespace-pre-wrap" : "whitespace-pre-wrap"}>{part}</p>)}
                      {message.pending && <span className="mt-1 inline-flex items-center gap-2 text-[11px] text-slate-400"><span className="typing-dot" /> Escrevendo</span>}
                    </div>
                  </article>)}
                </section>
              )}
              {notice && <div className="notice-row mb-2 flex items-start justify-between gap-3 rounded-lg border border-[#e7ece9] bg-white px-3.5 py-3 text-[11px] text-slate-600 shadow-sm" role="status"><span>{notice}</span><button aria-label="Fechar aviso" onClick={() => setNotice(null)}><X size={14} /></button></div>}
            </div>

            <div className="composer-wrap sticky bottom-0 mx-auto w-full max-w-[910px] bg-gradient-to-t from-canvas via-canvas to-transparent px-5 pb-5 pt-3 md:px-10 md:pb-6">
              <form className="composer relative rounded-2xl border border-[#dfe5e7] bg-white p-2 shadow-[0_8px_30px_rgba(20,35,31,0.07)] focus-within:border-[#a8c8bb]" onSubmit={sendMessage}>
                <label className="sr-only" htmlFor="chat-prompt">Escreva sua pergunta</label>
                <textarea id="chat-prompt" rows={2} value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder="Pergunte algo sobre seus documentos…" className="max-h-32 min-h-[55px] w-full resize-y bg-transparent px-2.5 py-2 text-[13px] text-ink outline-none placeholder:text-slate-400" onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
                <div className="flex items-center justify-between px-1 pb-0.5">
                  <div className="flex items-center gap-1.5"><button className="flex h-7 items-center gap-1 rounded-md px-2 text-[10px] font-medium text-slate-500 hover:bg-slate-50" type="button" onClick={() => inputRef.current?.click()}><Plus size={14} /> Adicionar fonte</button><span className="hidden text-[10px] text-slate-300 sm:inline">·</span><button className="hidden h-7 items-center gap-1 rounded-md px-2 text-[10px] font-medium text-slate-500 hover:bg-slate-50 sm:flex" type="button" onClick={runSearch}><Files size={13} /> Buscar trechos</button></div>
                  <div className="flex items-center gap-2"><span className="hidden text-[9px] text-slate-400 sm:inline">Enter para enviar · Shift + Enter para nova linha</span>{busy ? <button type="button" className="grid size-8 place-items-center rounded-lg bg-red-50 text-red-600 hover:bg-red-100" aria-label="Parar geração" onClick={() => abortRef.current?.abort()}><X size={16} /></button> : <button type="submit" className="grid size-8 place-items-center rounded-lg bg-moss text-white transition hover:bg-[#145b48] disabled:cursor-not-allowed disabled:bg-slate-200" aria-label="Enviar pergunta" disabled={!prompt.trim()}><ArrowUp size={17} /></button>}</div>
                </div>
              </form>
              <p className="mt-3 text-center text-[9px] text-slate-400">As respostas são geradas por IA e podem conter imprecisões. Confira as informações nas fontes.</p>
            </div>
          </>
        )}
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
