import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Bot,
  Calculator,
  Database,
  Loader2,
  MessageSquarePlus,
  Search,
  Send,
  ShieldAlert,
  Trash2,
  User as UserIcon,
} from "lucide-react";
import { assistantApi, knowledgeApi, projectsApi } from "../api/services";
import { Badge, LoadingSpinner, PageHeader, StatusAlert } from "../components/ui/Common";
import type {
  AssistantStatus,
  ChatMessage,
  ChatSessionSummary,
  KnowledgeCategoriesResponse,
  KnowledgeSearchResponse,
  Project,
} from "../types";
import { formatDate } from "../utils/formatters";

const STARTER_PROMPTS = [
  "How should I cure an RCC roof slab and foundation concrete?",
  "Estimate cost for 1800 sq ft standard house in Hyderabad with 25 lakh budget",
  "Compare AAC blocks vs bricks or cement tiers for 1500 sq ft",
  "Plan a 3 BHK G+1 house on a 30x40 plot facing north",
];

function getSourceBadge(sourceMode?: string): {
  label: string;
  variant: "emerald" | "orange" | "navy" | "amber" | "slate";
} {
  switch (sourceMode) {
    case "deterministic_calculation":
      return { label: "Deterministic Calculation", variant: "emerald" };
    case "database_retrieval":
      return { label: "PostgreSQL Knowledge Retrieval", variant: "navy" };
    case "rag_internal":
      return { label: "Knowledge Base + Project RAG", variant: "orange" };
    case "insufficient_data":
      return { label: "Needs Missing Inputs", variant: "amber" };
    default:
      return { label: "Internal Rule Engine", variant: "slate" };
  }
}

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
  const [deletingSessionId, setDeletingSessionId] = useState<string | null>(null);
  const [clearingAll, setClearingAll] = useState(false);
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Knowledge Explorer drawer/tab state
  const [activePanel, setActivePanel] = useState<"chat" | "knowledge">("chat");
  const [kbCategories, setKbCategories] = useState<KnowledgeCategoriesResponse | null>(null);
  const [kbQuery, setKbQuery] = useState("");
  const [kbCategoryFilter, setKbCategoryFilter] = useState("");
  const [kbSearching, setKbSearching] = useState(false);
  const [kbResults, setKbResults] = useState<KnowledgeSearchResponse | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadSessions = async () => {
    setLoading(true);
    try {
      const [projList, sessionList, statusRes, catRes] = await Promise.all([
        projectsApi.list(),
        assistantApi.sessions(),
        assistantApi.status(),
        knowledgeApi.categories(),
      ]);
      setProjects(projList);
      setSessions(sessionList);
      setAssistantStatus(statusRes);
      setKbCategories(catRes);
      if (sessionList.length > 0 && !activeSessionId) {
        const firstId = sessionList[0].session_id;
        setActiveSessionId(firstId);
        setMessages(await assistantApi.messages(firstId));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load BuildWise advisor.");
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
    setActivePanel("chat");
    setError(null);
    setSuccessMessage(null);
    try {
      setMessages(await assistantApi.messages(sessionId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveSessionId(undefined);
    setMessages([]);
    setActivePanel("chat");
    setError(null);
    setSuccessMessage(null);
  };

  const handleDeleteSession = async (sessionId: string) => {
    if (deletingSessionId || clearingAll) return;
    setError(null);
    setSuccessMessage(null);
    setDeletingSessionId(sessionId);
    try {
      await assistantApi.deleteSession(sessionId);
      setSessions((prev) => prev.filter((x) => x.session_id !== sessionId));
      if (activeSessionId === sessionId) {
        setActiveSessionId(undefined);
        setMessages([]);
      }
      setConfirmClearAll(false);
      setSuccessMessage("Conversation deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete conversation.");
    } finally {
      setDeletingSessionId(null);
    }
  };

  const handleClearAllSessions = async () => {
    if (clearingAll || deletingSessionId || sessions.length === 0) return;
    setError(null);
    setSuccessMessage(null);
    setClearingAll(true);
    try {
      const res = await assistantApi.deleteAllSessions();
      setSessions([]);
      setActiveSessionId(undefined);
      setMessages([]);
      setConfirmClearAll(false);
      setSuccessMessage(
        res.deleted_sessions > 0
          ? `Deleted ${res.deleted_sessions} conversation(s).`
          : "All conversations cleared."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear conversations.");
    } finally {
      setClearingAll(false);
    }
  };

  const handleSend = async (textOverride?: string) => {
    const prompt = (textOverride ?? input).trim();
    if (!prompt || sending) return;
    setError(null);
    setSuccessMessage(null);
    setSending(true);
    setActivePanel("chat");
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

  const handleKnowledgeSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!kbQuery.trim() && !kbCategoryFilter) return;
    setKbSearching(true);
    setError(null);
    try {
      const res = await knowledgeApi.search({
        q: kbQuery.trim(),
        category: kbCategoryFilter || undefined,
        limit: 8,
        project_id: selectedProjectId || undefined,
      });
      setKbResults(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Knowledge search failed.");
    } finally {
      setKbSearching(false);
    }
  };

  if (loading) return <LoadingSpinner label="Initializing BuildWise Knowledge & Rule Engine..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="BuildWise Engineering Assistant"
        badge="Knowledge Base + Deterministic Engines"
        subtitle="Rule-based NLP, PostgreSQL Full-Text Knowledge Search, and deterministic BOQ/planning/material engines (Zero External LLMs)."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {assistantStatus && (
              <Badge variant="emerald">
                LLM-Free Mode · {assistantStatus.model}
              </Badge>
            )}
            <button
              type="button"
              onClick={() => setActivePanel(activePanel === "chat" ? "knowledge" : "chat")}
              className="bw-btn-secondary text-xs"
            >
              <BookOpen className="h-3.5 w-3.5" />
              {activePanel === "chat" ? "Browse Knowledge Base" : "Back to Assistant Chat"}
            </button>
          </div>
        }
      />

      {error && <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />}
      {successMessage && (
        <StatusAlert
          type="success"
          message={successMessage}
          onDismiss={() => setSuccessMessage(null)}
        />
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Sessions & Capabilities Sidebar */}
        <div className="bw-card flex flex-col p-4 lg:col-span-4 lg:h-[620px]">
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
              <option value="">General Construction Knowledge</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.quality_tier})
                </option>
              ))}
            </select>
          </div>

          <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600">
            <div className="mb-1.5 flex items-center gap-1.5 font-bold text-navy-900">
              <Database className="h-3.5 w-3.5 text-accent-500" />
              Active Independent Capabilities
            </div>
            <ul className="space-y-1">
              <li className="flex items-center gap-1.5">
                <Calculator className="h-3 w-3 text-emerald-600" />
                BOQ Cost, Material & Floor Plan Engines
              </li>
              <li className="flex items-center gap-1.5">
                <BookOpen className="h-3 w-3 text-navy-700" />
                PostgreSQL FTS Knowledge Base ({kbCategories?.categories.length ?? 6} categories)
              </li>
            </ul>
          </div>

          <div className="flex items-center justify-between gap-2">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Recent Conversations
            </div>
            {sessions.length > 0 && (
              confirmClearAll ? (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={clearingAll}
                    onClick={() => void handleClearAllSessions()}
                    className="rounded-md bg-red-600 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                  >
                    {clearingAll ? "Clearing..." : "Confirm"}
                  </button>
                  <button
                    type="button"
                    disabled={clearingAll}
                    onClick={() => setConfirmClearAll(false)}
                    className="rounded-md border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  disabled={clearingAll || deletingSessionId !== null}
                  onClick={() => setConfirmClearAll(true)}
                  className="text-[11px] font-semibold text-red-600 hover:text-red-700 disabled:opacity-50"
                >
                  Clear All
                </button>
              )
            )}
          </div>
          <div className="mt-2 min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
            {sessions.length > 0 ? (
              sessions.map((s) => {
                const isDeleting = deletingSessionId === s.session_id;
                return (
                  <div
                    key={s.session_id}
                    className={`flex items-center justify-between rounded-xl border p-3 transition ${
                      activeSessionId === s.session_id && activePanel === "chat"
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
                      disabled={isDeleting || clearingAll}
                      onClick={(e) => {
                        e.stopPropagation();
                        void handleDeleteSession(s.session_id);
                      }}
                      className="ml-2 shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:cursor-not-allowed disabled:opacity-50"
                      title="Delete conversation"
                      aria-label="Delete conversation"
                    >
                      {isDeleting ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-red-600" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                );
              })
            ) : (
              <p className="py-4 text-xs text-slate-500">No saved conversations yet.</p>
            )}
          </div>
        </div>

        {/* Right Panel: Chat Window OR PostgreSQL Knowledge Explorer */}
        {activePanel === "knowledge" ? (
          <div className="bw-card flex h-[620px] flex-col overflow-hidden lg:col-span-8">
            <div className="flex items-center justify-between border-b border-slate-200 bg-navy-900 px-5 py-3.5 text-white">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-500">
                  <BookOpen className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-sm font-bold">PostgreSQL Construction Knowledge Base</div>
                  <div className="text-[11px] text-slate-300">
                    Full-text indexed engineering guidance, stage checklists & cost/material assumptions
                  </div>
                </div>
              </div>
              <Badge variant="emerald">GIN FTS Active</Badge>
            </div>

            <form
              onSubmit={handleKnowledgeSearch}
              className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-slate-50 p-4"
            >
              <input
                value={kbQuery}
                onChange={(e) => setKbQuery(e.target.value)}
                placeholder="Search stages, curing, rebar, masonry, waterproofing, Hyderabad baseline..."
                className="bw-input min-w-[200px] flex-1"
              />
              <select
                value={kbCategoryFilter}
                onChange={(e) => setKbCategoryFilter(e.target.value)}
                className="bw-input w-48"
              >
                <option value="">All Categories</option>
                {(kbCategories?.categories ?? []).map((cat) => (
                  <option key={cat.category} value={cat.category}>
                    {cat.category.replace(/_/g, " ")} ({cat.entry_count})
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={kbSearching || (!kbQuery.trim() && !kbCategoryFilter)}
                className="bw-btn-primary"
              >
                <Search className="h-4 w-4" />
                Search
              </button>
            </form>

            <div className="flex-1 space-y-3 overflow-y-auto p-5">
              {kbResults ? (
                <>
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>
                      Mode: <strong className="text-navy-900">{kbResults.retrieval_mode}</strong> ·{" "}
                      {kbResults.total_matches} match(es)
                    </span>
                    <Badge variant={kbResults.sufficient ? "emerald" : "amber"}>
                      {kbResults.sufficient ? "Verified Match" : "Insufficient Match"}
                    </Badge>
                  </div>
                  {kbResults.missing_information_note && (
                    <StatusAlert type="warning" message={kbResults.missing_information_note} />
                  )}
                  {kbResults.results.map((entry) => (
                    <div
                      key={entry.id}
                      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <h4 className="text-sm font-bold text-navy-900">{entry.topic}</h4>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant="navy">{entry.category.replace(/_/g, " ")}</Badge>
                          <Badge
                            variant={
                              entry.verification_status === "application_baseline"
                                ? "emerald"
                                : "amber"
                            }
                          >
                            {entry.verification_status.replace(/_/g, " ")}
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-700">
                        {entry.detailed_guidance}
                      </p>
                      {entry.checklist_items_json.length > 0 && (
                        <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-600">
                          {entry.checklist_items_json.map((item) => (
                            <li key={item}>{item}</li>
                          ))}
                        </ul>
                      )}
                      <div className="mt-3 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
                        <strong>Source:</strong> {entry.source_reference} ·{" "}
                        <strong>Region:</strong> {entry.applicable_region}
                      </div>
                    </div>
                  ))}
                </>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {(kbCategories?.categories ?? []).map((cat) => (
                    <button
                      key={cat.category}
                      type="button"
                      onClick={() => {
                        setKbCategoryFilter(cat.category);
                        void knowledgeApi
                          .search({ category: cat.category, limit: 8 })
                          .then(setKbResults);
                      }}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-left transition hover:border-accent-500 hover:bg-accent-50/30"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-bold capitalize text-navy-900">
                          {cat.category.replace(/_/g, " ")}
                        </span>
                        <Badge variant="navy">{cat.entry_count}</Badge>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-600">
                        {cat.sample_topics.slice(0, 2).join(" • ")}
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="bw-card flex h-[620px] flex-col overflow-hidden lg:col-span-8">
            <div className="flex items-center justify-between border-b border-slate-200 bg-navy-900 px-5 py-3.5 text-white">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-500">
                  <Bot className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-sm font-bold">BuildWise Knowledge & Rule Companion</div>
                  <div className="text-[11px] text-slate-300">
                    PostgreSQL FTS Knowledge Base + deterministic engineering calculators (0 external LLMs)
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {selectedProjectId && <Badge variant="orange">Project Linked</Badge>}
                {activeSessionId && (
                  <button
                    type="button"
                    disabled={deletingSessionId === activeSessionId || clearingAll}
                    onClick={() => void handleDeleteSession(activeSessionId)}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/20 bg-white/10 px-2.5 py-1 text-xs font-medium text-white transition hover:bg-red-500/80 disabled:opacity-50"
                    title="Delete current conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete Chat
                  </button>
                )}
              </div>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/70 p-5">
              {messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center">
                  <Bot className="mb-3 h-10 w-10 text-accent-500" />
                  <h3 className="text-base font-bold text-navy-900">
                    How can I assist your construction project?
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-slate-500">
                    Ask for BOQ estimates, material comparisons, house layouts, project stage status,
                    or verified construction stage guidance from our PostgreSQL Knowledge Base.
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
                messages.map((msg) => {
                  const meta = msg.metadata_json ?? {};
                  const badge =
                    msg.role === "assistant" ? getSourceBadge(meta.source_mode) : null;
                  const sources = Array.isArray(meta.knowledge_sources)
                    ? meta.knowledge_sources
                    : [];
                  return (
                    <div
                      key={msg.id}
                      className={`flex gap-3 ${
                        msg.role === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      {msg.role === "assistant" && (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-white">
                          <Bot className="h-4 w-4" />
                        </div>
                      )}
                      <div
                        className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                          msg.role === "user"
                            ? "whitespace-pre-wrap bg-accent-500 text-white"
                            : "border border-slate-200 bg-white text-slate-800 shadow-sm"
                        }`}
                      >
                        {msg.role === "assistant" && badge && (
                          <div className="mb-2 flex flex-wrap items-center gap-1.5 border-b border-slate-100 pb-2">
                            <Badge variant={badge.variant}>{badge.label}</Badge>
                            {meta.source_mode === "insufficient_data" && (
                              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-amber-700">
                                <ShieldAlert className="h-3 w-3" />
                                Clarification required
                              </span>
                            )}
                          </div>
                        )}
                        <div className="whitespace-pre-wrap">{msg.content}</div>
                        {msg.role === "assistant" && sources.length > 0 && (
                          <div className="mt-3 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-[11px] text-slate-600">
                            <div className="font-semibold text-navy-900">
                              Knowledge Sources Cited:
                            </div>
                            <ul className="mt-1 space-y-0.5">
                              {sources.map((src) => (
                                <li key={src.slug}>
                                  • <strong>{src.topic}</strong> ({src.verification_status})
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                      {msg.role === "user" && (
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-navy-900">
                          <UserIcon className="h-4 w-4" />
                        </div>
                      )}
                    </div>
                  );
                })
              )}
              {sending && (
                <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                  <Bot className="h-4 w-4 animate-pulse text-accent-500" />
                  <span>Querying PostgreSQL Knowledge Base & deterministic engines...</span>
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
                placeholder="Ask for estimates, material options, house plans, curing, or construction stages..."
                className="bw-input flex-1"
                disabled={sending}
              />
              <button type="submit" disabled={sending || !input.trim()} className="bw-btn-primary">
                <Send className="h-4 w-4" />
                Send
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
