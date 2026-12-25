import type { Core, ElementDefinition } from "cytoscape";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  BadgeCheck,
  BookOpen,
  CircleHelp,
  Compass,
  FileCheck2,
  Fingerprint,
  HeartHandshake,
  Layers3,
  LockKeyhole,
  MessageCircle,
  Network,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

type Coverage = {
  ad_categories: number;
  advertisers: number;
  saved_posts: number;
  source_records: number;
  synthetic_records?: number;
};

type Evidence = {
  record_id: string;
  name?: string | null;
  kind?: string;
  occurred_at?: number | null;
  source_file: string;
  source_locator: string;
  evidence_class?: string;
  payload_digest?: string;
};

type Insight = {
  id: string;
  title: string;
  evidence_class: string;
  count: number;
  method: string;
  evidence: Evidence[];
  limitation: string;
  suggestion_warning?: string;
};

type AdRecord = {
  kind: "advertiser" | "ad_category";
  record_id: string;
  name: string | null;
  relationship: string | null;
  evidence_class: string;
  source_file: string;
  source_locator: string;
  synthetic?: boolean;
};

type Overview = {
  coverage: Coverage;
  ad_profile: AdRecord[];
  insights: Insight[];
  supported_files: string[];
  limitations: string[];
  synthetic_demo?: {
    loaded: boolean;
    record_count: number;
    synthetic_only: boolean;
  };
  synthetic_activity?: ConnectionRecord[];
};

type ConnectionRecord = {
  record_id: string;
  name: string;
  kind: string;
  platform: string;
  occurred_at?: string | number | null;
  evidence_class: string;
  source_file: string;
  source_locator: string;
};

type Connection = {
  id: string;
  origin: "calculated" | "ai_suggested";
  method: string;
  theme?: string;
  confidence: string | number;
  explanation: string;
  activity: ConnectionRecord;
  profile: ConnectionRecord;
  evidence_ids: string[];
  review_status: string;
};

type ConnectionsData = {
  calculated: Connection[];
  ai_suggested: (Connection & {
    source_id: string;
    source_name: string;
    model?: string;
    source_kind?: string;
    source_platform?: string;
    source_date?: string | number | null;
    source_evidence?: string;
    source_file?: string;
    source_locator?: string;
    target_id: string;
    target_name: string;
    target_kind?: string;
    target_platform?: string;
    target_date?: string | number | null;
    target_evidence?: string;
    target_file?: string;
    target_locator?: string;
  })[];
  limitation: string;
  suggestion_warning?: string;
};

type GraphNode = {
  id: string;
  label: string;
  kind: string;
  evidence_class?: string;
};

type GraphEdge = {
  source: string;
  target: string;
  label: string;
  origin?: "explicit" | "calculated" | "ai_suggested";
  method?: string;
  confidence?: string | number;
  review_status?: string;
};
type GraphData = { nodes: GraphNode[]; edges: GraphEdge[] };
type AssistantOptions = {
  cloud_configured: boolean;
  local_model: string;
  cloud_model: string;
};
type Preview = {
  status: string;
  source_file: string;
  format_id: string | null;
  records_seen: number;
  records_ready: number;
  records_skipped: number;
  issues: string[];
  evidence_classes: string[];
};
type Page = "overview" | "ads" | "activity" | "connections" | "ask" | "privacy";

const sourceFiles = [
  "advertisers_using_your_activity_or_information.json",
  "other_categories_used_to_reach_you.json",
  "saved_posts.json",
];

const navigation: { id: Page; label: string; icon: typeof Activity }[] = [
  { id: "overview", label: "Overview", icon: Layers3 },
  { id: "ads", label: "Ad profile", icon: Fingerprint },
  { id: "activity", label: "Activity", icon: Activity },
  { id: "connections", label: "Explore connections", icon: Network },
  { id: "ask", label: "Ask OpenTrace", icon: MessageCircle },
  { id: "privacy", label: "Data & privacy", icon: ShieldCheck },
];

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as {
      detail?: string;
    };
    throw new Error(body.detail ?? "request_failed");
  }
  return (await response.json()) as T;
}

function normalizeConnections(
  value: Partial<ConnectionsData> | null | undefined,
): ConnectionsData {
  return {
    calculated: Array.isArray(value?.calculated) ? value.calculated : [],
    ai_suggested: Array.isArray(value?.ai_suggested) ? value.ai_suggested : [],
    limitation: typeof value?.limitation === "string" ? value.limitation : "",
  };
}

function friendlyError(code: string): string {
  const messages: Record<string, string> = {
    unsupported_file:
      "That file isn't one of the supported Instagram JSON files.",
    file_too_large: "This file is larger than the 16 MiB limit for this demo.",
    invalid_encoding: "The file isn't valid UTF-8 JSON.",
    invalid_json: "OpenTrace couldn't read this as valid JSON.",
    duplicate_json_key:
      "This JSON contains duplicate keys, so its meaning is ambiguous.",
    empty_file: "Choose a JSON file that contains data.",
    request_failed:
      "The local API didn't complete that request. Is it running?",
    ollama_unavailable:
      "The local AI model isn't reachable. Start Ollama and try again; your export stays on this device.",
    ollama_timeout:
      "The local model took too long to answer. Try again, or choose a smaller Ollama model in your local settings.",
    ollama_model_missing:
      "The configured Ollama model isn't available. Pull the model shown in the local setup instructions, then try again.",
    ollama_request_failed:
      "Ollama couldn't complete the local request. Check that the selected model is installed and running.",
    ollama_invalid_response:
      "The local model returned an unreadable response. Try again or select a compatible Ollama model.",
    ollama_response_truncated:
      "The local model's answer was cut off. Try a shorter question or a model with more available memory.",
    cloud_config_missing:
      "Cloud mode needs an OpenAI API key. Enter one in the Cloud panel or choose deterministic/local mode.",
    cloud_invalid_api_key:
      "OpenAI rejected this API key. Check that you copied a valid API key from the OpenAI platform account.",
    cloud_insufficient_quota:
      "OpenAI reports no usable API quota. Check API billing/credits and usage limits; a ChatGPT subscription is separate.",
    cloud_rate_limited:
      "OpenAI rate-limited this request. Wait a moment and retry.",
    cloud_model_not_found:
      "OpenAI rejected this model for the request. Check the model ID and your API account settings, or try a different model ID.",
    cloud_model_access_denied:
      "OpenAI rejected this model for the request. Check the model ID and your API account settings, or try a different model ID.",
    cloud_endpoint_not_found:
      "The configured cloud API endpoint was not found. Check OPENTRACE_CLOUD_BASE_URL.",
    cloud_invalid_request:
      "OpenAI rejected the request format for this model. Check the configured model ID or update the provider endpoint.",
    cloud_provider_error:
      "OpenAI reported a server error. Retry shortly; your local records are unchanged.",
    cloud_timeout:
      "The cloud provider did not respond within 30 seconds. Check your connection or provider status and retry; this is not an Ollama timeout.",
    cloud_network_error:
      "OpenTrace couldn't connect to the cloud provider. Check your internet connection and the configured API endpoint.",
    deterministic_timeout:
      "The local evidence query took unexpectedly long. Restart the backend and retry; if it persists, the imported graph may need optimization.",
    cloud_response_too_large:
      "The cloud provider returned an unexpectedly large response; try again.",
    cloud_request_failed:
      "The configured cloud provider couldn't complete the request. Check the model ID, API account access, network connection, and try again.",
    cloud_invalid_response:
      "The configured cloud provider returned an unreadable answer.",
  };
  return (
    messages[code] ??
    "The local API couldn't process that file. Check its format and try again."
  );
}

function EvidenceBadge({ kind }: { kind: string }) {
  const label =
    kind === "platform_reported"
      ? "Platform-reported"
      : kind === "observed_activity"
        ? "Recorded activity"
        : kind === "observed_saved_activity"
          ? "Saved activity"
          : kind === "observed_watch_activity"
            ? "Watch activity"
            : kind === "observed_public_activity"
              ? "Public activity"
              : kind === "observed_product_view"
                ? "Product view"
                : kind === "observed_purchase"
                  ? "Purchase record"
                  : kind === "calculated"
                    ? "Calculated"
                    : kind === "ai_suggested"
                      ? "AI suggested"
                      : kind === "synthetic"
                        ? "Synthetic"
                        : kind === "source_evidence"
                          ? "Source evidence"
                          : kind;
  return <span className={`evidence-badge ${kind}`}>{label}</span>;
}

function GraphView({
  graph,
  onSelect,
}: {
  graph: GraphData;
  onSelect: (node: GraphNode) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const elements = useMemo<ElementDefinition[]>(() => {
    const nodes = graph.nodes.map((node) => ({
      data: {
        id: node.id,
        label: node.label,
        kind: node.kind,
        evidence: node.evidence_class ?? "",
      },
    }));
    const edges = graph.edges.map((edge, index) => ({
      data: {
        id: `${edge.source}-${edge.label}-${index}`,
        source: edge.source,
        target: edge.target,
        label: edge.label,
        origin: edge.origin ?? "explicit",
      },
    }));
    return [...nodes, ...edges];
  }, [graph]);

  useEffect(() => {
    if (!containerRef.current || elements.length === 0) return;
    cyRef.current?.destroy();
    let cancelled = false;
    let cy: Core | null = null;
    void import("cytoscape").then(({ default: createCytoscape }) => {
      if (cancelled || !containerRef.current) return;
      cy = createCytoscape({
        container: containerRef.current,
        elements,
        layout: {
          name: "breadthfirst",
          roots: ["#local-user"],
          directed: true,
          padding: 36,
          spacingFactor: 1.45,
        },
        style: [
          {
            selector: "node",
            style: {
              label: "data(label)",
              "text-wrap": "wrap",
              "text-max-width": "135px",
              "font-size": 11,
              color: "#20322e",
              "text-valign": "bottom",
              "text-margin-y": 8,
              "background-color": "#d8ebe3",
              "border-width": 1,
              "border-color": "#a9cec0",
              width: 50,
              height: 50,
            },
          },
          {
            selector: 'node[kind = "User"]',
            style: {
              "background-color": "#275c4e",
              "border-color": "#275c4e",
              color: "#fff",
              width: 60,
              height: 60,
            },
          },
          {
            selector: 'node[kind = "SourceRecord"]',
            style: {
              "background-color": "#f4ead3",
              "border-color": "#e2cb94",
              shape: "round-rectangle",
              width: 38,
              height: 30,
            },
          },
          {
            selector: 'node[kind = "AdInterest"]',
            style: { "background-color": "#dce8f4", "border-color": "#aac1dc" },
          },
          {
            selector: 'node[kind = "Advertiser"]',
            style: { "background-color": "#f2e3d8", "border-color": "#dfbea9" },
          },
          {
            selector: "edge",
            style: {
              width: 1.5,
              "line-color": "#bdd0c8",
              "target-arrow-color": "#bdd0c8",
              "target-arrow-shape": "triangle",
              "curve-style": "bezier",
            },
          },
          {
            selector: 'edge[origin = "calculated"]',
            style: {
              width: 2,
              "line-color": "#769b80",
              "target-arrow-color": "#769b80",
              "line-style": "dashed",
            },
          },
          {
            selector: 'edge[origin = "ai_suggested"]',
            style: {
              width: 2,
              "line-color": "#b28e59",
              "target-arrow-color": "#b28e59",
              "line-style": "dotted",
            },
          },
          {
            selector: ":selected",
            style: { "border-width": 3, "border-color": "#d88b60" },
          },
        ],
      });
      cy.on("tap", "node", (event) => {
        const node = event.target.data();
        onSelect({
          id: node.id as string,
          label: node.label as string,
          kind: node.kind as string,
          evidence_class: node.evidence as string,
        });
      });
      cyRef.current = cy;
    });
    return () => {
      cancelled = true;
      cy?.destroy();
      cyRef.current = null;
    };
  }, [elements, onSelect]);

  if (graph.nodes.length === 0) {
    return (
      <EmptyState
        title="Your graph will grow from evidence"
        text="Import a supported JSON file and OpenTrace will connect its records to their source locations."
      />
    );
  }
  return (
    <div
      className="graph-canvas"
      ref={containerRef}
      aria-label="Interactive evidence graph"
    />
  );
}

function EmptyState({
  title,
  text,
  action,
}: {
  title: string;
  text: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">
        <Compass size={21} />
      </div>
      <h3>{title}</h3>
      <p>{text}</p>
      {action}
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [graph, setGraph] = useState<GraphData>({ nodes: [], edges: [] });
  const [connections, setConnections] = useState<ConnectionsData>({
    calculated: [],
    ai_suggested: [],
    limitation: "",
  });
  const [connectionBusy, setConnectionBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [importResult, setImportResult] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [busy, setBusy] = useState<"preview" | "import" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [answer, setAnswer] = useState<Record<string, unknown> | null>(null);
  const [question, setQuestion] = useState("");
  const [rememberCloudKey, setRememberCloudKey] = useState(() => {
    try {
      return localStorage.getItem("opentrace.remember-cloud-key") === "true";
    } catch {
      return false;
    }
  });
  const [cloudApiKey, setCloudApiKey] = useState(() => {
    try {
      if (localStorage.getItem("opentrace.remember-cloud-key") !== "true") {
        return "";
      }
      return localStorage.getItem("opentrace.cloud-api-key") ?? "";
    } catch {
      return "";
    }
  });
  const [cloudModel, setCloudModel] = useState("");
  const [answerMode, setAnswerMode] = useState<
    "deterministic" | "local" | "cloud"
  >("deterministic");
  const [assistantOptions, setAssistantOptions] =
    useState<AssistantOptions | null>(null);
  const [questionBusy, setQuestionBusy] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const refresh = async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    try {
      const [nextOverview, nextGraph, nextConnections] = await Promise.all([
        api<Overview>("/api/overview"),
        api<GraphData>("/api/graph"),
        api<Partial<ConnectionsData>>("/api/connections"),
      ]);
      setOverview(nextOverview);
      setGraph(nextGraph);
      setConnections(normalizeConnections(nextConnections));
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void refresh(true);
    void api<AssistantOptions>("/api/assistant-options")
      .then(setAssistantOptions)
      .catch(() => setAssistantOptions(null));
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(
        "opentrace.remember-cloud-key",
        String(rememberCloudKey),
      );
      if (rememberCloudKey && cloudApiKey) {
        localStorage.setItem("opentrace.cloud-api-key", cloudApiKey);
      } else {
        localStorage.removeItem("opentrace.cloud-api-key");
      }
    } catch {
      // Storage may be disabled or full; never block local use.
    }
  }, [cloudApiKey, rememberCloudKey]);

  const chooseFile = (candidate?: File) => {
    setError(null);
    setPreview(null);
    setImportResult(null);
    if (!candidate) {
      setFile(null);
      return;
    }
    if (!sourceFiles.includes(candidate.name)) {
      setFile(null);
      setError(
        "Choose one of the three supported Instagram JSON files. ZIP files aren't supported yet.",
      );
      return;
    }
    if (candidate.size > 16 * 1024 * 1024) {
      setFile(null);
      setError(friendlyError("file_too_large"));
      return;
    }
    setFile(candidate);
  };

  const previewFile = async () => {
    if (!file) return;
    setBusy("preview");
    setError(null);
    setImportResult(null);
    try {
      const result = await api<Preview>(
        `/api/preview?filename=${encodeURIComponent(file.name)}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: file,
        },
      );
      setPreview(result);
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    } finally {
      setBusy(null);
    }
  };

  const importFile = async () => {
    if (!file || !preview) return;
    setBusy("import");
    setError(null);
    try {
      const result = await api<Record<string, unknown>>(
        `/api/import?filename=${encodeURIComponent(file.name)}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: file,
        },
      );
      setImportResult(result);
      setPreview(null);
      setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      await refresh();
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    } finally {
      setBusy(null);
    }
  };

  const loadSyntheticDemo = async () => {
    setDemoBusy(true);
    setError(null);
    try {
      await api("/api/demo/load", { method: "POST" });
      await refresh();
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    } finally {
      setDemoBusy(false);
    }
  };

  const suggestConnections = async () => {
    setConnectionBusy(true);
    setError(null);
    try {
      const result = await api<ConnectionsData>("/api/connections/suggest", {
        method: "POST",
      });
      await refresh();
      if (result.suggestion_warning) setError(result.suggestion_warning);
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    } finally {
      setConnectionBusy(false);
    }
  };

  const reviewConnection = async (
    id: string,
    status: "accepted" | "dismissed",
  ) => {
    try {
      await api(`/api/connections/${encodeURIComponent(id)}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      await refresh();
    } catch (reason) {
      setError(
        friendlyError(
          reason instanceof Error ? reason.message : "request_failed",
        ),
      );
    }
  };

  const ask = async (nextQuestion = question) => {
    if (!nextQuestion.trim()) return;
    setQuestion(nextQuestion);
    setQuestionBusy(true);
    setAnswer(null);
    setError(null);
    setAskError(null);
    try {
      setAnswer(
        await api<Record<string, unknown>>("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: nextQuestion,
            mode: answerMode,
            ...(answerMode === "cloud" && cloudApiKey.trim()
              ? { cloud_api_key: cloudApiKey.trim() }
              : {}),
            ...(answerMode === "cloud"
              ? {
                  cloud_model:
                    cloudModel.trim() ||
                    assistantOptions?.cloud_model ||
                    "gpt-4o-mini",
                }
              : {}),
          }),
          signal: AbortSignal.timeout(answerMode === "local" ? 65_000 : 55_000),
        }),
      );
    } catch (reason) {
      const errorCode =
        reason instanceof Error &&
        (reason.name === "TimeoutError" || reason.name === "AbortError")
          ? answerMode === "cloud"
            ? "cloud_timeout"
            : answerMode === "deterministic"
              ? "deterministic_timeout"
              : "ollama_timeout"
          : reason instanceof Error
            ? reason.message
            : "request_failed";
      setAskError(friendlyError(errorCode));
    } finally {
      setQuestionBusy(false);
    }
  };

  const setNode = useCallback((node: GraphNode) => setSelectedNode(node), []);
  const counts = overview?.coverage;
  const hasData = Boolean(counts && counts.source_records > 0);
  const pageTitle =
    navigation.find((item) => item.id === page)?.label ?? "Overview";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#overview"
          onClick={() => setPage("overview")}
        >
          <span className="brand-mark">
            <Network size={20} strokeWidth={2.2} />
          </span>
          <span>
            opentrace<span className="brand-dot">.</span>
            <small>PERSONAL DATA, CONNECTED</small>
          </span>
        </a>
        <div className="workspace-chip">
          <span className="status-dot" /> LOCAL WORKSPACE
        </div>
        <nav className="main-nav" aria-label="Main navigation">
          <p className="nav-caption">YOUR SPACE</p>
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-item ${page === id ? "active" : ""}`}
              onClick={() => setPage(id)}
            >
              <Icon size={17} strokeWidth={1.8} />
              <span>{label}</span>
              {id === "overview" && hasData && <span className="nav-live" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="privacy-mini">
            <ShieldCheck size={16} />
            <span>
              <b>Your exports stay here</b>
              <small>Cloud answers are opt-in</small>
            </span>
          </div>
          <div className="version">OPENTRACE · LOCAL PREVIEW</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs">
            Workspace <span>/</span> <b>{pageTitle}</b>
          </div>
          <div className="topbar-actions">
            <span className="local-indicator">
              <span className="status-dot" />
              {answerMode === "cloud"
                ? "Cloud opt-in"
                : answerMode === "local"
                  ? "Local model"
                  : "On device"}
            </span>
            <button
              className="icon-button"
              title="Refresh local data"
              onClick={() => void refresh()}
            >
              <RefreshCw size={16} className={refreshing ? "spin" : ""} />
            </button>
          </div>
        </header>
        <div className="content-wrap">
          {error && (
            <div className="alert" role="alert">
              <CircleHelp size={17} />
              <span>{error}</span>
              <button onClick={() => setError(null)} aria-label="Dismiss">
                <X size={16} />
              </button>
            </div>
          )}
          {loading ? (
            <div className="loading-state">
              <span className="loader" />
              Opening your local workspace…
            </div>
          ) : (
            <>
              {page === "overview" && (
                <OverviewPage
                  overview={overview}
                  hasData={hasData}
                  file={file}
                  setFile={chooseFile}
                  inputRef={inputRef}
                  dragging={dragging}
                  setDragging={setDragging}
                  preview={preview}
                  importResult={importResult}
                  busy={busy}
                  onPreview={previewFile}
                  onImport={importFile}
                  onChoose={() => inputRef.current?.click()}
                  demoBusy={demoBusy}
                  onLoadDemo={loadSyntheticDemo}
                />
              )}
              {page === "ads" && (
                <AdsPage
                  records={overview?.ad_profile ?? []}
                  onSelect={setNode}
                />
              )}
              {page === "activity" && (
                <ActivityPage overview={overview} onSelect={setNode} />
              )}
              {page === "connections" && (
                <ConnectionsPage
                  graph={graph}
                  connections={connections}
                  connectionBusy={connectionBusy}
                  onSuggest={suggestConnections}
                  onReview={reviewConnection}
                  onSelect={setNode}
                />
              )}
              {page === "ask" && (
                <AskPage
                  answer={answer}
                  question={question}
                  setQuestion={setQuestion}
                  mode={answerMode}
                  setMode={setAnswerMode}
                  cloudApiKey={cloudApiKey}
                  setCloudApiKey={setCloudApiKey}
                  cloudModel={cloudModel}
                  setCloudModel={setCloudModel}
                  rememberCloudKey={rememberCloudKey}
                  setRememberCloudKey={setRememberCloudKey}
                  onClearCloudKey={() => {
                    setCloudApiKey("");
                    setRememberCloudKey(false);
                  }}
                  askError={askError}
                  assistantOptions={assistantOptions}
                  busy={questionBusy}
                  onAsk={ask}
                  hasData={hasData}
                  overview={overview}
                  onSelect={setNode}
                />
              )}
              {page === "privacy" && <PrivacyPage overview={overview} />}
            </>
          )}
        </div>
      </main>
      {selectedNode && (
        <EvidenceDrawer
          node={selectedNode}
          onClose={() => setSelectedNode(null)}
        />
      )}
    </div>
  );
}

function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}

function OverviewPage(props: {
  overview: Overview | null;
  hasData: boolean;
  file: File | null;
  setFile: (file?: File) => void;
  inputRef: React.RefObject<HTMLInputElement | null>;
  dragging: boolean;
  setDragging: (dragging: boolean) => void;
  preview: Preview | null;
  importResult: Record<string, unknown> | null;
  busy: "preview" | "import" | null;
  onPreview: () => void;
  onImport: () => void;
  onChoose: () => void;
  demoBusy: boolean;
  onLoadDemo: () => void;
}) {
  const {
    overview,
    hasData,
    file,
    setFile,
    inputRef,
    dragging,
    setDragging,
    preview,
    importResult,
    busy,
    onPreview,
    onImport,
    onChoose,
    demoBusy,
    onLoadDemo,
  } = props;
  const counts = overview?.coverage;
  return (
    <>
      <PageHeading
        eyebrow="YOUR PERSONAL DATA, CONNECTED"
        title="Your data, understood."
        description="Explore supported exports or fictional cross-platform examples, follow the evidence, and review possible connections."
        action={
          <div className="local-pill">
            <LockKeyhole size={15} /> Local-first · cloud opt-in
          </div>
        }
      />
      <div className="welcome-banner">
        <div className="welcome-copy">
          <div className="banner-kicker">
            <Sparkles size={14} /> A clearer view of your data
          </div>
          <h2>
            Make sense of the pieces.
            <br />
            <span>Stay close to the evidence.</span>
          </h2>
          <p>
            Explore supported Instagram exports or open the fictional
            cross-platform demo. Both use the same local graph and evidence
            review experience.
          </p>
          <button className="button button-light" onClick={onChoose}>
            <Upload size={15} /> Import an export file <ArrowRight size={15} />
          </button>
        </div>
        <div className="banner-illustration" aria-hidden="true">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="orbit-core">
            <Network size={29} />
          </div>
          <span className="orbit-node node-a">
            <Activity size={15} />
          </span>
          <span className="orbit-node node-b">
            <Fingerprint size={15} />
          </span>
          <span className="orbit-node node-c">
            <FileCheck2 size={15} />
          </span>
          <span className="orbit-node node-d">
            <Sparkles size={15} />
          </span>
        </div>
      </div>
      <div className="section-title-row">
        <div>
          <h2>Your data at a glance</h2>
          <p>Counts from supported Instagram export files.</p>
        </div>
        <span className="calculated-label">
          <span /> Local graph counts
        </span>
      </div>
      <div className="metric-grid">
        <MetricCard
          icon={<Fingerprint size={17} />}
          label="Ad categories"
          value={counts?.ad_categories ?? 0}
          tone="sage"
        />
        <MetricCard
          icon={<HeartHandshake size={17} />}
          label="Advertiser records"
          value={counts?.advertisers ?? 0}
          tone="sand"
        />
        <MetricCard
          icon={<BookOpen size={17} />}
          label="Saved posts"
          value={counts?.saved_posts ?? 0}
          tone="blue"
        />
        <MetricCard
          icon={<FileCheck2 size={17} />}
          label="Evidence records"
          value={counts?.source_records ?? 0}
          tone="lilac"
        />
      </div>
      {hasData && (
        <div className="two-column-section">
          <div className="panel discoveries-panel">
            <div className="panel-heading">
              <div>
                <span className="eyebrow">WHAT YOUR EXPORT SAYS</span>
                <h2>Evidence-backed discoveries</h2>
              </div>
              <span className="panel-icon">
                <Sparkles size={17} />
              </span>
            </div>
            {overview?.insights.length ? (
              overview.insights.map((insight) => (
                <InsightCard key={insight.id} insight={insight} />
              ))
            ) : (
              <div className="inline-empty">
                Import saved-post activity to see a deterministic activity count
                here.
              </div>
            )}
            <div className="note-line">
              <CircleHelp size={15} /> Your export may not include everything
              Instagram knows or shows.
            </div>
          </div>
          <div className="panel next-panel">
            <span className="eyebrow">KEEP EXPLORING</span>
            <h2>Follow a record back to its source.</h2>
            <p>
              The graph connects imported records to their file and location so
              you can inspect the evidence behind a count.
            </p>
            <div className="mini-flow">
              <span>Your export</span>
              <ArrowRight size={14} />
              <span>Connected records</span>
              <ArrowRight size={14} />
              <span>Source evidence</span>
            </div>
            <div className="coverage-foot">
              <span>{counts?.source_records ?? 0} source-linked records</span>
              <BadgeCheck size={15} />
            </div>
          </div>
        </div>
      )}
      <section className="import-section" id="import">
        <div className="section-title-row">
          <div>
            <h2>
              {hasData
                ? "Add another supported file"
                : "Start with a local import"}
            </h2>
            <p>One JSON file at a time. ZIP archives are not supported yet.</p>
          </div>
          <span className="step-label">
            01 <span>/</span> 02
          </span>
        </div>
        <ImportCard
          file={file}
          setFile={setFile}
          inputRef={inputRef}
          dragging={dragging}
          setDragging={setDragging}
          preview={preview}
          importResult={importResult}
          busy={busy}
          onPreview={onPreview}
          onImport={onImport}
          onChoose={onChoose}
          compact={hasData}
        />
      </section>
      <section className="panel synthetic-demo-card">
        <div>
          <span className="eyebrow">ONE APP · FICTIONAL DATA</span>
          <h2>Explore a cross-platform demo</h2>
          <p>
            Load source-linked example activity from Instagram, YouTube, Reddit,
            and Amazon alongside fictional ad-profile records. It is added to
            this same Relate graph and never reads your accounts.
          </p>
          <small>
            {overview?.synthetic_demo?.loaded
              ? `${overview.synthetic_demo.record_count} synthetic records are already in this graph.`
              : "No benchmark truth labels are loaded into the app."}
          </small>
        </div>
        <button
          className="button button-secondary"
          onClick={onLoadDemo}
          disabled={demoBusy}
        >
          {demoBusy ? (
            <span className="button-spinner" />
          ) : (
            <Sparkles size={15} />
          )}
          {overview?.synthetic_demo?.loaded
            ? "Load demo again"
            : "Load synthetic demo"}
        </button>
      </section>
      <div className="bottom-note">
        <ShieldCheck size={16} />
        <span>
          <b>Private by design.</b> Files are sent only to the local OpenTrace
          service. The graph lives on this device and is not encrypted by the
          app.
        </span>
      </div>
    </>
  );
}

function MetricCard({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: string;
}) {
  return (
    <div className="metric-card">
      <span className={`metric-icon ${tone}`}>{icon}</span>
      <div>
        <span className="metric-label">{label}</span>
        <strong aria-label={`${value.toLocaleString()} ${label}`}>
          {value.toLocaleString()}
        </strong>
      </div>
      <span className="metric-caption">in this import</span>
    </div>
  );
}

function ImportCard({
  file,
  setFile,
  inputRef,
  dragging,
  setDragging,
  preview,
  importResult,
  busy,
  onPreview,
  onImport,
  onChoose,
  compact = false,
}: {
  file: File | null;
  setFile: (file?: File) => void;
  inputRef: React.RefObject<HTMLInputElement | null>;
  dragging: boolean;
  setDragging: (dragging: boolean) => void;
  preview: Preview | null;
  importResult: Record<string, unknown> | null;
  busy: "preview" | "import" | null;
  onPreview: () => void;
  onImport: () => void;
  onChoose: () => void;
  compact?: boolean;
}) {
  return (
    <div className={`panel import-card ${compact ? "compact" : ""}`}>
      {!compact && (
        <div className="import-card-heading">
          <div className="upload-symbol">
            <ArrowDownToLine size={19} />
          </div>
          <div>
            <h2>Bring your export into view</h2>
            <p>
              Choose one supported file. Preview its coverage before adding it
              to your local graph.
            </p>
          </div>
          <span className="private-chip">
            <LockKeyhole size={13} /> LOCAL
          </span>
        </div>
      )}
      <div
        className={`drop-zone ${dragging ? "dragging" : ""} ${file ? "has-file" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          setFile(event.dataTransfer.files[0]);
        }}
      >
        <input
          ref={inputRef}
          type="file"
          aria-label="Choose a supported Instagram JSON file"
          accept=".json,application/json"
          onChange={(event) => setFile(event.target.files?.[0])}
          hidden
        />
        {file ? (
          <>
            <div className="selected-file">
              <span className="file-icon">
                <FileCheck2 size={19} />
              </span>
              <span>
                <b>{file.name}</b>
                <small>
                  {(file.size / 1024).toFixed(0)} KB · JSON file selected
                </small>
              </span>
              <button
                className="icon-button"
                onClick={() => setFile(undefined)}
                aria-label="Remove selected file"
              >
                <X size={16} />
              </button>
            </div>
          </>
        ) : (
          <>
            <span className="drop-icon">
              <Upload size={19} />
            </span>
            <div>
              <b>Drop a supported JSON file here</b>
              <small>
                or{" "}
                <button className="text-button" onClick={onChoose}>
                  browse files
                </button>
              </small>
            </div>
          </>
        )}
      </div>
      <div className="supported-files">
        <span>SUPPORTED</span>
        {sourceFiles.map((name) => (
          <code key={name}>{name}</code>
        ))}
      </div>
      {preview && (
        <div className="preview-result">
          <div className="preview-heading">
            <span className="success-check">
              <FileCheck2 size={15} />
            </span>
            <div>
              <b>
                {preview.status === "rejected"
                  ? "Preview rejected"
                  : "Preview ready"}
              </b>
              <small>
                {preview.format_id ?? "Unsupported format"} · not yet saved
              </small>
            </div>
            <EvidenceBadge
              kind={preview.evidence_classes[0] ?? "unavailable"}
            />
          </div>
          <div className="preview-counts">
            <span>
              <b>{preview.records_seen}</b> records found
            </span>
            <span>
              <b>{preview.records_ready}</b> ready to import
            </span>
            {preview.records_skipped > 0 && (
              <span>
                <b>{preview.records_skipped}</b> skipped
              </span>
            )}
          </div>
          {preview.issues.length > 0 && (
            <p className="subtle-warning">
              Some records need attention. OpenTrace will not show their
              content.
            </p>
          )}
          {preview.status === "rejected" && (
            <p className="subtle-warning" role="alert">
              This file could not be validated, so it cannot be added to your
              graph.
            </p>
          )}
          {preview.status !== "rejected" && preview.records_ready === 0 && (
            <p className="subtle-warning" role="status">
              No supported records were found. Nothing will be added to your
              graph.
            </p>
          )}
        </div>
      )}
      {importResult && (
        <div className="import-success">
          <BadgeCheck size={16} />
          <span>
            <b>Import saved to this device.</b> You can reopen OpenTrace without
            choosing the file again.
          </span>
          <button
            className="text-button"
            onClick={() =>
              void api<Overview>("/api/overview").then(() =>
                window.location.reload(),
              )
            }
          >
            Done
          </button>
        </div>
      )}
      <div className="import-actions">
        <div className="import-safety">
          <ShieldCheck size={15} />
          <span>
            Max 16 MiB · uploads stay local · cloud answers are opt-in
          </span>
        </div>
        <div>
          {preview ? (
            <button
              className="button button-primary"
              disabled={
                busy !== null ||
                preview.status === "rejected" ||
                preview.records_ready === 0
              }
              onClick={onImport}
            >
              {busy === "import" ? (
                <>
                  <span className="button-spinner" /> Saving…
                </>
              ) : (
                <>
                  Add to my graph <ArrowRight size={15} />
                </>
              )}
            </button>
          ) : (
            <button
              className="button button-primary"
              disabled={!file || busy !== null}
              onClick={onPreview}
            >
              {busy === "preview" ? (
                <>
                  <span className="button-spinner" /> Checking…
                </>
              ) : (
                <>
                  Preview file <ArrowRight size={15} />
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function InsightCard({ insight }: { insight: Insight }) {
  return (
    <div className="insight-card">
      <div className="insight-number">{insight.count.toLocaleString()}</div>
      <div className="insight-body">
        <div className="insight-title-row">
          <b>{insight.title}</b>
          <EvidenceBadge kind={insight.evidence_class} />
        </div>
        <p>{insight.method}</p>
        <small>
          {insight.evidence.length} source references · {insight.limitation}
        </small>
      </div>
    </div>
  );
}

function AdsPage({
  records,
  onSelect,
}: {
  records: AdRecord[];
  onSelect: (node: GraphNode) => void;
}) {
  const advertisers = records.filter((record) => record.kind === "advertiser");
  const categories = records.filter((record) => record.kind === "ad_category");
  return (
    <>
      <PageHeading
        eyebrow="PLATFORM-REPORTED RECORDS"
        title="Your ad profile"
        description="Only categories and advertiser entries explicitly found in your export appear here."
      />
      <div className="caution-banner">
        <ShieldCheck size={17} />
        <span>
          In a real export, an ad-interest category is platform-reported; in the
          synthetic demo it is fictional. Neither establishes why a specific ad
          appeared.
        </span>
      </div>
      {records.length === 0 ? (
        <EmptyState
          title="No ad-profile records yet"
          text="No supported ad-profile records were found in this import. Add an advertising-information or ad-category JSON file to explore platform-reported entries."
        />
      ) : (
        <div className="ad-columns">
          <AdRecordList
            title="Categories used to reach you"
            subtitle="Platform-reported categories"
            records={categories}
            onSelect={onSelect}
            empty="No category records were found in the files you imported."
          />
          <AdRecordList
            title="Advertiser records"
            subtitle="Advertisers included in your export"
            records={advertisers}
            onSelect={onSelect}
            empty="No advertiser records were found in the files you imported."
          />
        </div>
      )}
    </>
  );
}

function AdRecordList({
  title,
  subtitle,
  records,
  onSelect,
  empty,
}: {
  title: string;
  subtitle: string;
  records: AdRecord[];
  onSelect: (node: GraphNode) => void;
  empty: string;
}) {
  return (
    <div className="panel records-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">{subtitle}</span>
          <h2>{title}</h2>
        </div>
        <span className="count-chip">{records.length}</span>
      </div>
      {records.length === 0 ? (
        <p className="muted-empty">{empty}</p>
      ) : (
        <div className="record-list">
          {records.map((record) => (
            <button
              className="record-row"
              key={record.record_id}
              onClick={() =>
                onSelect({
                  id: record.record_id,
                  label: record.name ?? "Export record",
                  kind: record.kind,
                  evidence_class: record.evidence_class,
                })
              }
            >
              <span className="record-dot" />
              <span className="record-name">
                {record.name ?? "Unnamed record"}
                <small>
                  {record.synthetic ? "Fictional demo · " : ""}
                  {record.relationship ?? record.source_file}
                </small>
              </span>
              <span className="record-source">{record.source_locator}</span>
              <ArrowRight size={14} />
            </button>
          ))}
        </div>
      )}
      <div className="panel-foot">
        <EvidenceBadge kind="platform_reported" />
        <span>Source-linked imported or fictional demo record</span>
      </div>
    </div>
  );
}

function ActivityPage({
  overview,
  onSelect,
}: {
  overview: Overview | null;
  onSelect: (node: GraphNode) => void;
}) {
  const saved = overview?.coverage.saved_posts ?? 0;
  const recent = overview?.insights[0]?.evidence ?? [];
  return (
    <>
      <PageHeading
        eyebrow="OBSERVED ACTIVITY"
        title="Activity, in context."
        description="A careful count of exported activity records—not a reconstruction of your feed."
      />
      {saved > 0 || (overview?.synthetic_activity?.length ?? 0) > 0 ? (
        <>
          {saved > 0 && (
            <div className="activity-summary panel">
              <div className="activity-summary-icon">
                <BookOpen size={21} />
              </div>
              <div>
                <span className="eyebrow">SAVED-POST RECORDS</span>
                <h2>{saved.toLocaleString()}</h2>
                <p>saved items found across the files you imported</p>
              </div>
              <EvidenceBadge kind="observed_activity" />
            </div>
          )}
          <div className="panel explainer-panel">
            <div className="explainer-icon">
              <CircleHelp size={18} />
            </div>
            <div>
              <h3>What does this count mean?</h3>
              <p>
                It counts distinct saved-post records represented in the
                imported JSON files. It does not indicate every post you saw,
                every action you took, or the complete history of your account.
              </p>
              <span className="method-line">
                <Sparkles size={14} /> Deterministic count from the local Relate
                graph
              </span>
            </div>
          </div>
          {saved > 0 && (
            <section
              className="panel activity-timeline"
              aria-labelledby="timeline-title"
            >
              <div className="panel-heading">
                <div>
                  <span className="eyebrow">FROM YOUR EXPORT</span>
                  <h2 id="timeline-title">Saved-post activity</h2>
                </div>
                <EvidenceBadge kind="observed_activity" />
              </div>
              <div className="timeline-list">
                {recent.map((item) => (
                  <button
                    className="timeline-row"
                    key={item.record_id}
                    onClick={() =>
                      onSelect({
                        id: item.record_id,
                        label: item.name ?? "Saved post record",
                        kind: "SavedItem",
                        evidence_class: "observed_activity",
                      })
                    }
                  >
                    <span className="timeline-marker" />
                    <span className="timeline-post">
                      <b>{item.name ?? "Saved post record"}</b>
                      <small>
                        {item.source_file} · {item.source_locator}
                      </small>
                    </span>
                    <time>
                      {item.occurred_at
                        ? new Intl.DateTimeFormat(undefined, {
                            dateStyle: "medium",
                            timeZone: "UTC",
                          }).format(new Date(item.occurred_at * 1000))
                        : "Date unavailable"}
                    </time>
                    <ArrowRight size={14} />
                  </button>
                ))}
              </div>
              <p className="timeline-note">
                Dates and titles are shown only when present in the imported
                records. The list shows up to 20 recent saved records; it is not
                a history of posts viewed.
              </p>
            </section>
          )}
          {(overview?.synthetic_activity?.length ?? 0) > 0 && (
            <section
              className="panel activity-timeline"
              aria-labelledby="cross-platform-timeline"
            >
              <div className="panel-heading">
                <div>
                  <span className="eyebrow">
                    FICTIONAL CROSS-PLATFORM RECORDS
                  </span>
                  <h2 id="cross-platform-timeline">
                    Synthetic activity timeline
                  </h2>
                </div>
                <EvidenceBadge kind="synthetic" />
              </div>
              <div className="timeline-list">
                {overview?.synthetic_activity?.slice(0, 20).map((item) => (
                  <button
                    className="timeline-row"
                    key={item.record_id}
                    onClick={() => onSelect(connectionNode(item))}
                  >
                    <span className="timeline-marker" />
                    <span className="timeline-post">
                      <b>{item.name}</b>
                      <small>
                        {item.platform} · {item.source_file} ·{" "}
                        {item.source_locator}
                      </small>
                    </span>
                    <time>{displayDate(item.occurred_at)}</time>
                    <ArrowRight size={14} />
                  </button>
                ))}
              </div>
              <p className="timeline-note">
                These examples are entirely fictional and separate from any real
                export.
              </p>
            </section>
          )}
        </>
      ) : (
        <EmptyState
          title="Activity appears after you choose a data source"
          text="Load the built-in synthetic demo for dated cross-platform examples, or import a supported saved-post export."
        />
      )}
    </>
  );
}

function ConnectionsPage({
  graph,
  connections,
  connectionBusy,
  onSuggest,
  onReview,
  onSelect,
}: {
  graph: GraphData;
  connections: ConnectionsData;
  connectionBusy: boolean;
  onSuggest: () => void;
  onReview: (id: string, status: "accepted" | "dismissed") => void;
  onSelect: (node: GraphNode) => void;
}) {
  const [recordFilter, setRecordFilter] = useState("all");
  const [showSources, setShowSources] = useState(false);
  const visibleRecordKinds =
    recordFilter === "saved"
      ? new Set(["SavedItem"])
      : recordFilter === "ads"
        ? new Set(["Advertiser", "AdInterest", "DemoRecord"])
        : new Set(["SavedItem", "Advertiser", "AdInterest", "DemoRecord"]);
  const visibleNodeIds = new Set(
    graph.nodes
      .filter(
        (node) =>
          node.kind === "User" ||
          visibleRecordKinds.has(node.kind) ||
          (showSources && node.kind === "SourceRecord"),
      )
      .map((node) => node.id),
  );
  const visibleGraph = {
    nodes: graph.nodes.filter((node) => visibleNodeIds.has(node.id)),
    edges: graph.edges.filter(
      (edge) =>
        visibleNodeIds.has(edge.source) && visibleNodeIds.has(edge.target),
    ),
  };
  return (
    <>
      <PageHeading
        eyebrow="FOLLOW THE CONNECTIONS"
        title="Explore your data graph."
        description="Inspect explicit source links, calculated theme paths, and AI hypotheses separately. Every candidate points back to its records."
        action={
          <div className="connections-actions">
            <button
              className="button button-primary"
              onClick={onSuggest}
              disabled={connectionBusy || visibleRecordKinds.size === 0}
            >
              {connectionBusy ? (
                <span className="button-spinner" />
              ) : (
                <Sparkles size={15} />
              )}
              Find AI-suggested connections
            </button>
            <span className="graph-count">
              {visibleGraph.nodes.length} items <span>·</span>{" "}
              {visibleGraph.edges.length} links
            </span>
          </div>
        }
      />
      <section className="connection-review" aria-label="Possible connections">
        <div className="panel connection-section">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">FIXED ALIAS LEXICON</span>
              <h2>Calculated theme paths</h2>
            </div>
            <EvidenceBadge kind="calculated" />
          </div>
          <p className="connection-caveat">
            These paths reflect shared curated concept aliases in record
            names—not evidence of targeting or causation.
          </p>
          {connections.calculated.length ? (
            connections.calculated
              .slice(0, 12)
              .map((item) => (
                <ConnectionCard key={item.id} item={item} onSelect={onSelect} />
              ))
          ) : (
            <p className="inline-empty">
              Load the synthetic demo or import supported records with matching
              themes.
            </p>
          )}
        </div>
        <div className="panel connection-section">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">MODEL HYPOTHESES · HUMAN REVIEW</span>
              <h2>AI-suggested connections</h2>
            </div>
            <EvidenceBadge kind="ai_suggested" />
          </div>
          <p className="connection-caveat">
            The local model sees only a bounded set of graph records.
            Suggestions must cite both sides and remain hypotheses. Review or
            dismiss each one.
          </p>
          {connections.ai_suggested.length ? (
            connections.ai_suggested.map((item) => (
              <AiConnectionCard
                key={item.id}
                item={item}
                onSelect={onSelect}
                onReview={onReview}
              />
            ))
          ) : (
            <p className="inline-empty">
              No AI hypotheses yet. Use the local model action above to request
              a bounded review.
            </p>
          )}
        </div>
      </section>
      <div className="panel graph-panel">
        <div className="graph-toolbar">
          <div>
            <h2>Your records & their evidence</h2>
            <p>
              Start with your records. Turn on source locations when you want to
              inspect provenance.
            </p>
          </div>
          <div className="graph-controls">
            <label>
              Show
              <select
                value={recordFilter}
                onChange={(event) => setRecordFilter(event.target.value)}
              >
                <option value="all">All records</option>
                <option value="saved">Saved posts</option>
                <option value="ads">Ad profile</option>
              </select>
            </label>
            <label className="source-toggle">
              <input
                type="checkbox"
                checked={showSources}
                onChange={(event) => setShowSources(event.target.checked)}
              />
              Show source locations
            </label>
          </div>
          <div className="graph-legend">
            <span>
              <i className="legend-user" /> Your data
            </span>
            <span>
              <i className="legend-record" /> Record
            </span>
            <span>
              <i className="legend-source" /> Source
            </span>
            <span>
              <i className="legend-explicit" /> Explicit
            </span>
            <span>
              <i className="legend-calculated" /> Calculated
            </span>
            <span>
              <i className="legend-ai" /> AI suggestion
            </span>
          </div>
        </div>
        <GraphView graph={visibleGraph} onSelect={onSelect} />
      </div>
      <div className="graph-note">
        <LockKeyhole size={14} /> The graph is queried from your local Relate
        store. No graph data is sent to a service.
      </div>
    </>
  );
}

function displayDate(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "")
    return "Date unavailable";
  const date =
    typeof value === "number" ? new Date(value * 1000) : new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeZone: "UTC",
      }).format(date);
}

function connectionNode(record: ConnectionRecord): GraphNode {
  const isSynthetic = record.record_id.startsWith("demo-");
  const kind = isSynthetic
    ? "DemoRecord"
    : record.kind === "saved_post"
      ? "SavedItem"
      : record.kind === "ad_category"
        ? "AdInterest"
        : record.kind === "advertiser"
          ? "Advertiser"
          : "DemoRecord";
  return {
    id: record.record_id,
    label: record.name,
    kind,
    evidence_class: record.evidence_class,
  };
}

function ConnectionCard({
  item,
  onSelect,
}: {
  item: Connection;
  onSelect: (node: GraphNode) => void;
}) {
  return (
    <article className="connection-card calculated-connection">
      <div className="connection-card-heading">
        <span className="connection-theme">
          {item.theme ?? "Shared concept"}
        </span>
        <EvidenceBadge kind="calculated" />
      </div>
      <div className="connection-pair">
        <ConnectionRecordButton
          record={item.activity}
          label="ACTIVITY RECORD"
          onSelect={onSelect}
        />
        <ArrowRight size={15} />
        <ConnectionRecordButton
          record={item.profile}
          label="AD-PROFILE RECORD"
          onSelect={onSelect}
        />
      </div>
      <p>{item.explanation}</p>
      <small>
        {item.method} · Confidence: {String(item.confidence)} · cited records:{" "}
        {item.evidence_ids.length}
      </small>
    </article>
  );
}

function ConnectionRecordButton({
  record,
  label,
  onSelect,
}: {
  record: ConnectionRecord;
  label: string;
  onSelect: (node: GraphNode) => void;
}) {
  return (
    <button
      className="connection-record"
      onClick={() => onSelect(connectionNode(record))}
    >
      <small>
        {label} · {record.platform} · {displayDate(record.occurred_at)}
      </small>
      <b>{record.name}</b>
      <span>
        <EvidenceBadge kind={record.evidence_class} /> {record.source_file} ·{" "}
        {record.source_locator}
      </span>
    </button>
  );
}

function AiConnectionCard({
  item,
  onSelect,
  onReview,
}: {
  item: ConnectionsData["ai_suggested"][number];
  onSelect: (node: GraphNode) => void;
  onReview: (id: string, status: "accepted" | "dismissed") => void;
}) {
  const activity: ConnectionRecord = {
    record_id: item.source_id,
    name: item.source_name,
    kind: item.source_kind ?? "activity",
    platform: item.source_platform ?? "unknown platform",
    occurred_at: item.source_date,
    evidence_class: item.source_evidence ?? "observed_activity",
    source_file: item.source_file ?? "source unavailable",
    source_locator: item.source_locator ?? "locator unavailable",
  };
  const profile: ConnectionRecord = {
    record_id: item.target_id,
    name: item.target_name,
    kind: item.target_kind ?? "ad_category",
    platform: item.target_platform ?? "unknown platform",
    occurred_at: item.target_date,
    evidence_class: item.target_evidence ?? "platform_reported",
    source_file: item.target_file ?? "source unavailable",
    source_locator: item.target_locator ?? "locator unavailable",
  };
  return (
    <article className="connection-card ai-connection">
      <div className="connection-card-heading">
        <span className="connection-theme">AI hypothesis</span>
        <EvidenceBadge kind="ai_suggested" />
        <span className="connection-status">{item.review_status}</span>
      </div>
      <div className="connection-pair">
        <ConnectionRecordButton
          record={activity}
          label="ACTIVITY RECORD"
          onSelect={onSelect}
        />
        <ArrowRight size={15} />
        <ConnectionRecordButton
          record={profile}
          label="AD-PROFILE RECORD"
          onSelect={onSelect}
        />
      </div>
      <p>{item.explanation}</p>
      <small>
        {item.method} · {item.model} · Model confidence{" "}
        {Number(item.confidence).toFixed(2)} · evidence IDs:{" "}
        {item.evidence_ids.join(", ")}
      </small>
      {item.review_status === "pending" && (
        <div className="connection-feedback">
          <button
            className="button button-secondary"
            onClick={() => onReview(item.id, "accepted")}
          >
            Keep this connection
          </button>
          <button
            className="text-button"
            onClick={() => onReview(item.id, "dismissed")}
          >
            Dismiss
          </button>
        </div>
      )}
    </article>
  );
}

function AskPage({
  answer,
  question,
  setQuestion,
  mode,
  setMode,
  cloudApiKey,
  setCloudApiKey,
  cloudModel,
  setCloudModel,
  rememberCloudKey,
  setRememberCloudKey,
  onClearCloudKey,
  askError,
  assistantOptions,
  busy,
  onAsk,
  hasData,
  overview,
  onSelect,
}: {
  answer: Record<string, unknown> | null;
  question: string;
  setQuestion: (value: string) => void;
  mode: "deterministic" | "local" | "cloud";
  setMode: (value: "deterministic" | "local" | "cloud") => void;
  cloudApiKey: string;
  setCloudApiKey: (value: string) => void;
  cloudModel: string;
  setCloudModel: (value: string) => void;
  rememberCloudKey: boolean;
  setRememberCloudKey: (value: boolean) => void;
  onClearCloudKey: () => void;
  askError: string | null;
  assistantOptions: AssistantOptions | null;
  busy: boolean;
  onAsk: (question?: string) => void;
  hasData: boolean;
  overview: Overview | null;
  onSelect: (node: GraphNode) => void;
}) {
  const counts = overview?.coverage;
  const suggestions = [
    ...(overview?.synthetic_demo?.loaded
      ? [
          "Which themes connect my activity to the demo ad profile?",
          "What activity appears across platforms, and when?",
          "How many saved posts are in this graph?",
        ]
      : []),
    ...(counts && counts.advertisers > 0
      ? ["Which advertisers appear in my export?"]
      : []),
    ...(counts && counts.ad_categories > 0
      ? ["What ad-interest categories are listed?"]
      : []),
    ...(counts && counts.saved_posts > 0
      ? ["How many saved posts are in this export?"]
      : []),
  ];
  return (
    <>
      <PageHeading
        eyebrow="QUESTIONS, GROUNDED IN YOUR EXPORT"
        title="Ask OpenTrace."
        description="Choose deterministic answers, a local Ollama model, or an opt-in cloud model. Every mode uses approved, read-only Relate evidence."
      />
      <div className="chat-layout">
        <div className="chat-intro">
          <span className="chat-avatar">
            <Sparkles size={19} />
          </span>
          <div>
            <h2>A little more context, from your own data.</h2>
            <p>
              Choose a question OpenTrace can answer from the selected local
              graph. Every response includes cited records and a limitation.
            </p>
          </div>
        </div>
        {hasData && (
          <div className="suggestion-list">
            <span className="eyebrow">TRY A QUESTION</span>
            {suggestions.map((item) => (
              <button
                key={item}
                className="suggestion-chip"
                onClick={() => onAsk(item)}
                disabled={busy}
              >
                {item}
                <ArrowRight size={14} />
              </button>
            ))}
          </div>
        )}
        <form
          className="ask-form"
          onSubmit={(event) => {
            event.preventDefault();
            onAsk();
          }}
        >
          <label className="answer-mode-control">
            Answer mode
            <select
              aria-label="Answer mode"
              value={mode}
              onChange={(event) => {
                const nextMode = event.target.value as
                  | "deterministic"
                  | "local"
                  | "cloud";
                setMode(nextMode);
              }}
            >
              <option value="deterministic">
                Deterministic · no model or network
              </option>
              <option value="local">Local · Ollama on this device</option>
              <option value="cloud">Cloud · send selected evidence</option>
            </select>
          </label>
          <p className="mode-status" aria-live="polite">
            {mode === "deterministic"
              ? "Ready · no model, cloud account, or network required."
              : mode === "local"
                ? `Configured model: ${assistantOptions?.local_model ?? "qwen3.5:9b"}. Ollama must be running on this device.`
                : cloudApiKey.trim() || assistantOptions?.cloud_configured
                  ? `OpenAI model: ${assistantOptions?.cloud_model ?? "gpt-4o-mini"}. Your question and bounded evidence are sent only after you submit.`
                  : "Enter an OpenAI API key below, or configure one in the local backend environment."}
          </p>
          {mode === "cloud" && (
            <>
              <label className="cloud-key-control">
                OpenAI API key
                <input
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={500}
                  aria-label="OpenAI API key"
                  placeholder={cloudApiKey ? "API key entered" : "sk-…"}
                  value={cloudApiKey}
                  onChange={(event) => setCloudApiKey(event.target.value)}
                />
                <small>
                  Use an API key from platform.openai.com. API billing is
                  separate from ChatGPT. Current model:{" "}
                  {assistantOptions?.cloud_model ?? "gpt-4o-mini"}.
                </small>
              </label>
              <label className="cloud-key-control">
                Model ID
                <input
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={100}
                  aria-label="Cloud model ID"
                  placeholder={assistantOptions?.cloud_model ?? "gpt-4o-mini"}
                  value={cloudModel}
                  onChange={(event) => setCloudModel(event.target.value)}
                />
                <small>
                  Defaults to {assistantOptions?.cloud_model ?? "gpt-4o-mini"}.
                  Enter any model ID you want to try; OpenAI validates it when
                  you send the request.
                </small>
              </label>
              <label className="remember-key-control">
                <input
                  type="checkbox"
                  checked={rememberCloudKey}
                  onChange={(event) =>
                    setRememberCloudKey(event.target.checked)
                  }
                />
                Remember on this device
              </label>
              {cloudApiKey && (
                <button
                  type="button"
                  className="clear-key-button"
                  onClick={onClearCloudKey}
                >
                  Forget API key
                </button>
              )}
              <p className="cloud-disclosure" role="note">
                Cloud mode sends your question and bounded records retrieved for
                that question to the configured OpenAI-compatible provider
                (OpenAI by default). It does not send the raw export, captions,
                or URLs. The provider may process data under its API terms. Your
                key is sent to the local backend and provider for this request.
                If you choose Remember, it is stored in this browser's local
                storage and is not encrypted by OpenTrace.
              </p>
            </>
          )}
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={500}
            placeholder="Ask about your advertisers, categories, or saved posts…"
            aria-label="Question for OpenTrace"
          />
          <button
            className="button button-primary"
            type="submit"
            aria-label="Send question"
            disabled={!question.trim() || busy}
          >
            {busy ? (
              <span className="button-spinner" />
            ) : (
              <ArrowRight size={16} />
            )}
          </button>
        </form>
        {askError && (
          <div className="ask-error" role="alert">
            <CircleHelp size={15} />
            <span>{askError}</span>
          </div>
        )}
        {busy && (
          <p className="ask-progress" role="status">
            {mode === "deterministic"
              ? "Building a source-grounded answer from your local records…"
              : mode === "local"
                ? "Asking your local model… This can take around 25 seconds."
                : `Waiting for ${assistantOptions?.cloud_model ?? "the configured cloud model"} (cloud request limit: 30 seconds)…`}
          </p>
        )}
        {!hasData && (
          <p className="ask-empty-note">
            Import a supported file before asking a data question.
          </p>
        )}
        {answer && (
          <div className="answer-card">
            <div className="answer-heading">
              <span className="answer-sparkle">
                <Sparkles size={15} />
              </span>
              <b>OpenTrace found</b>
              {typeof answer.model === "string" && (
                <span className="answer-model">
                  {answer.mode === "cloud"
                    ? "Cloud model"
                    : answer.mode === "local"
                      ? "Local model"
                      : "Deterministic"}{" "}
                  · {answer.model}
                </span>
              )}
              {typeof answer.provider_latency_ms === "number" && (
                <span className="answer-model">
                  Provider{" "}
                  {Math.max(0, answer.provider_latency_ms / 1000).toFixed(1)}s
                </span>
              )}
              <EvidenceBadge
                kind={String(answer.evidence_class ?? "unavailable")}
              />
            </div>
            <p className="answer-text">{String(answer.answer ?? "")}</p>
            {typeof answer.cloud_disclosure === "string" && (
              <p className="cloud-disclosure" role="note">
                {answer.cloud_disclosure}
              </p>
            )}
            {Array.isArray(answer.evidence) && answer.evidence.length > 0 && (
              <div className="answer-evidence">
                <span className="eyebrow">SOURCE EVIDENCE</span>
                {(answer.evidence as Record<string, unknown>[])
                  .slice(0, 10)
                  .map((item) => (
                    <button
                      className="evidence-chip evidence-chip-button"
                      key={String(item.record_id)}
                      onClick={() =>
                        onSelect({
                          id: String(item.record_id),
                          label: String(item.name ?? "Source record"),
                          kind:
                            item.kind === "saved_post"
                              ? "SavedItem"
                              : item.kind === "ad_category"
                                ? "AdInterest"
                                : "Advertiser",
                          evidence_class: String(item.evidence_class ?? ""),
                        })
                      }
                    >
                      <FileCheck2 size={13} />{" "}
                      {String(item.name ?? item.source_file ?? "source")} ·{" "}
                      {String(item.source_file ?? "source")} ·{" "}
                      {String(item.source_locator ?? "record")}
                    </button>
                  ))}
              </div>
            )}
            <div className="answer-limitation">
              <CircleHelp size={14} />
              <span>{String(answer.limitation ?? "")}</span>
            </div>
          </div>
        )}
      </div>
      <div className="deterministic-note">
        <LockKeyhole size={14} />
        <span>
          Fixed, read-only Relate retrievals · choose local-only or opt-in cloud
          answers
        </span>
      </div>
    </>
  );
}

function PrivacyPage({ overview }: { overview: Overview | null }) {
  const rows = [
    [
      "Local processing",
      "The browser sends selected files only to the local API at 127.0.0.1.",
    ],
    [
      "Persistent storage",
      "Imported records live in a Relate graph under your local app-data directory.",
    ],
    [
      "Hosted AI",
      "Optional and opt-in. Cloud mode sends the question and bounded retrieved records to the configured provider—not raw exports, captions, or URLs. Review provider terms. Remembered keys are stored in browser local storage without OpenTrace encryption.",
    ],
    [
      "Encryption",
      "The app does not encrypt the graph store. Use your device's disk security.",
    ],
    [
      "Delete or reset",
      "Not implemented yet. Do not rely on deleting an import from this preview.",
    ],
  ];
  return (
    <>
      <PageHeading
        eyebrow="YOUR FILES, YOUR DEVICE"
        title="Privacy is part of the product."
        description="A transparent view of what this preview does with local export data."
      />
      <div className="privacy-hero">
        <div className="privacy-hero-icon">
          <ShieldCheck size={24} />
        </div>
        <div>
          <h2>Designed for local exploration.</h2>
          <p>
            There is no account login, cloud sync, or scraping. Deterministic
            and local modes keep inference on-device; cloud answers are optional
            and disclose the bounded data sent before submission.
          </p>
        </div>
        <span className="local-pill">
          <span className="status-dot" /> LOCAL-FIRST
        </span>
      </div>
      <div className="panel privacy-list">
        {rows.map(([title, detail], index) => (
          <div className="privacy-row" key={title}>
            <span className="privacy-row-index">0{index + 1}</span>
            <div>
              <b>{title}</b>
              <p>{detail}</p>
            </div>
          </div>
        ))}
      </div>
      <div className="panel coverage-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">CURRENT DATA COVERAGE</span>
            <h2>What this preview recognizes</h2>
          </div>
          <span className="count-chip">
            {overview?.coverage.source_records ?? 0}
          </span>
        </div>
        <ul>
          <li>
            Advertiser entries reported in selected Instagram ad-information
            files.
          </li>
          <li>
            Platform-reported ad categories in the selected ad-category file.
          </li>
          <li>Saved-post activity records in the selected activity file.</li>
          <li>
            Other categories, DMs, contact data, ZIP archives, and feed
            impressions are unavailable.
          </li>
        </ul>
      </div>
    </>
  );
}

function EvidenceDrawer({
  node,
  onClose,
}: {
  node: GraphNode;
  onClose: () => void;
}) {
  const isEvidence = node.kind === "SourceRecord";
  const [evidence, setEvidence] = useState<Record<string, unknown> | null>(
    null,
  );
  useEffect(() => {
    if (isEvidence) return;
    void api<Record<string, unknown>>(
      `/api/evidence/${encodeURIComponent(node.id)}`,
    )
      .then(setEvidence)
      .catch(() => setEvidence(null));
  }, [isEvidence, node.id]);
  return (
    <div
      className="drawer-scrim"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside className="evidence-drawer">
        <div className="drawer-top">
          <span className="eyebrow">RECORD DETAILS</span>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Close evidence details"
          >
            <X size={17} />
          </button>
        </div>
        <div className="drawer-icon">
          {isEvidence ? <FileCheck2 size={20} /> : <Fingerprint size={20} />}
        </div>
        <span className="drawer-kind">
          {node.kind === "SourceRecord"
            ? "SOURCE EVIDENCE"
            : node.kind.toUpperCase()}
        </span>
        <h2>{node.label}</h2>
        <p>This graph item was returned by a local Relate query.</p>
        <div className="drawer-meta">
          <div>
            <span>Record ID</span>
            <code>{node.id}</code>
          </div>
          {node.evidence_class && (
            <div>
              <span>Evidence class</span>
              <EvidenceBadge kind={node.evidence_class} />
            </div>
          )}
          <div>
            <span>Relationship</span>
            <span>
              {isEvidence
                ? "Source location referenced by graph"
                : "Connected to your local import"}
            </span>
          </div>
          {evidence && (
            <div className="drawer-source">
              <span>Source evidence</span>
              <b>{String(evidence.source_file)}</b>
              <code>{String(evidence.source_locator)}</code>
            </div>
          )}
        </div>
        <div className="drawer-caveat">
          <ShieldCheck size={15} />
          <span>
            OpenTrace preserves the source filename and record locator. The
            original source file is not copied into the graph.
          </span>
        </div>
        <button
          className="button button-secondary drawer-close"
          onClick={onClose}
        >
          Close details
        </button>
      </aside>
    </div>
  );
}
