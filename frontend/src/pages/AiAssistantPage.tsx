import React, { useEffect, useRef, useState } from "react";
import { Bot, MessageSquarePlus, Send, Trash2, User as UserIcon } from "lucide-react";
import { assistantApi, projectsApi } from "../api/services";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type { AssistantStatus, ChatMessage, ChatSessionSummary, Project } from "../types";
import { formatDate } from "../utils/formatters";

const STARTER_PROMPTS = [
  "What is the proper curing duration for an RCC roof slab and foundation concrete?",
  "Compare AAC blocks vs. red clay bricks for a two-storey residential home.",
  "How should I sequence foundation, plinth beam, brickwork, and MEP rough-ins?",
  "What contingency percentage should I reserve for residential construction?",
];

export const AiAssistantPage: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | undefined>(undefined);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [assistantStatus, setAssistantStatus] = useState<AssistantStatus | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadSessions = async () => {
    setLoading(true);
    try {
      const [projList, sessionList, statusRes] = await Promise.all([
        projectsApi.list(),
        assistantApi.sessions(),
        assistantApi.status(),
      ]);
      setProjects(projList);
      setSessions(sessionList);
      setAssistantStatus(statusRes);
      if (sessionList.length > 0 && !activeSessionId) {
        const firstId = sessionList[0].session_id;
        setActiveSessionId(firstId);
        setMessages(await assistantApi.messages(firstId));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI assistant.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadSessions();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSelectSession = async (sessionId: string, projectId?: string | null) => {
    setActiveSessionId(sessionId);
    if (projectId !== undefined) {
      setSelectedProjectId(projectId ?? "");
    }
    setError(null);
    try {
      setMessages(await assistantApi.messages(sessionId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveSessionId(undefined);
    setMessages([]);
    setError(null);
  };

  const handleSend = async (textOverride?: string) => {
    const prompt = (textOverride ?? input).trim();
    if (!prompt || sending) return;
    setError(null);
    setSending(true);
    if (!textOverride) setInput("");

    try {
      const res = await assistantApi.chat({
        message: prompt,
        session_id: activeSessionId,
        project_id: selectedProjectId || null,
      });
      setActiveSessionId(res.session_id);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setSessions(await assistantApi.sessions());
    } catch (err) {
      if (!textOverride) setInput(prompt);
      setError(err instanceof Error ? err.message : "Assistant request failed.");
    } finally {
      setSending(false);
    }
  };

  if (loading) return <LoadingSpinner label="Initializing BuildWise AI Assistant..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="BuildWise AI Assistant"
        badge="Project-Aware Advisor"
        subtitle="Ask about construction stages, materials, structural concepts, and budgeting."
        actions={
          assistantStatus && (
            <Badge variant={assistantStatus.configured ? "emerald" : "amber"}>
              {assistantStatus.configured
                ? `LLM Ready (${assistantStatus.provider}: ${assistantStatus.model})`
                : "LLM API Key Not Set in .env"}
            </Badge>
          )
        }
      />

      {assistantStatus && !assistantStatus.configured && (
        <StatusAlert
          type="warning"
          message="Gemini API key is not configured yet. Add LLM_PROVIDER=gemini, LLM_API_KEY=your_key, and LLM_MODEL=gemini-2.5-flash to backend/.env (or root .env) and restart the backend server."
        />
      )}

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Sessions Sidebar */}
        <div className="bw-card flex flex-col p-4 lg:col-span-4">
          <button type="button" onClick={handleNewChat} className="bw-btn-primary mb-4 w-full">
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </button>

          <div className="mb-4">
            <label className="mb-1 block text-xs font-semibold text-slate-600">
              Project Context (Personalizes Replies)
            </label>
            <select
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
              className="bw-input"
            >
              <option value="">General Construction Advisory</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.quality_tier})
                </option>
              ))}
            </select>
          </div>

          <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
            Recent Conversations
          </div>
          <div className="mt-2 flex-1 space-y-2 overflow-y-auto">
            {sessions.length > 0 ? (
              sessions.map((s) => (
                <div
                  key={s.session_id}
                  className={`flex items-center justify-between rounded-xl border p-3 transition ${
                    activeSessionId === s.session_id
                      ? "border-accent-500 bg-accent-50/50"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => void handleSelectSession(s.session_id, s.project_id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <div className="truncate text-xs font-semibold text-navy-900">
                      {s.last_message}
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-400">
                      {s.message_count} messages • {formatDate(s.updated_at)}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await assistantApi.deleteSession(s.session_id);
                      setSessions((prev) => prev.filter((x) => x.session_id !== s.session_id));
                      if (activeSessionId === s.session_id) handleNewChat();
                    }}
                    className="ml-2 rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    title="Delete session"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            ) : (
              <p className="py-4 text-xs text-slate-500">No saved conversations yet.</p>
            )}
          </div>
        </div>

        {/* Chat Window */}
        <div className="bw-card flex h-[620px] flex-col overflow-hidden lg:col-span-8">
          <div className="flex items-center justify-between border-b border-slate-200 bg-navy-900 px-5 py-3.5 text-white">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-500">
                <Bot className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-bold">BuildWise Engineering Companion</div>
                <div className="text-[11px] text-slate-300">
                  Backend-proxied LLM with persisted conversation context
                </div>
              </div>
            </div>
            {selectedProjectId && <Badge variant="orange">Project Linked</Badge>}
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/70 p-5">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <Bot className="mb-3 h-10 w-10 text-accent-500" />
                <h3 className="text-base font-bold text-navy-900">How can I help with your build?</h3>
                <p className="mt-1 max-w-md text-xs text-slate-500">
                  Select a project on the left for tailored recommendations, or ask a question below.
                </p>
                <div className="mt-5 grid max-w-xl gap-2 sm:grid-cols-2">
                  {STARTER_PROMPTS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void handleSend(q)}
                      className="rounded-xl border border-slate-200 bg-white p-3 text-left text-xs font-medium text-navy-900 transition hover:border-accent-500 hover:bg-accent-50/30"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {msg.role === "assistant" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-white">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      msg.role === "user"
                        ? "bg-accent-500 text-white"
                        : "border border-slate-200 bg-white text-slate-800 shadow-sm"
                    }`}
                  >
                    {msg.content}
                  </div>
                  {msg.role === "user" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-navy-900">
                      <UserIcon className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}
            {sending && (
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                <Bot className="h-4 w-4 animate-pulse text-accent-500" />
                <span>BuildWise AI is preparing a response...</span>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSend();
            }}
            className="flex items-center gap-2.5 border-t border-slate-200 bg-white p-4"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about foundation curing, concrete grades, cost control, or material trade-offs..."
              className="bw-input flex-1"
              disabled={sending}
            />
            <button type="submit" disabled={sending || !input.trim()} className="bw-btn-primary">
              <Send className="h-4 w-4" />
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
