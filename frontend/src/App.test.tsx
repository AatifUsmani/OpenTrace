import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const emptyOverview = {
  coverage: {
    ad_categories: 0,
    advertisers: 0,
    saved_posts: 0,
    source_records: 0,
  },
  ad_profile: [],
  insights: [],
  supported_files: ["saved_posts.json"],
  limitations: [],
};

function mockResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function installFetch(
  handler: (url: string, init?: RequestInit) => Response | Promise<Response>,
) {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
      handler(String(input), init),
    ),
  );
}

beforeEach(() => {
  const testStorage = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => testStorage.get(key) ?? null,
    setItem: (key: string, value: string) => testStorage.set(key, value),
    removeItem: (key: string) => testStorage.delete(key),
    clear: () => testStorage.clear(),
  } satisfies Pick<Storage, "getItem" | "setItem" | "removeItem" | "clear">);
  installFetch((url) => {
    if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
    if (url.endsWith("/api/graph"))
      return mockResponse({ nodes: [], edges: [] });
    if (url.endsWith("/api/assistant-options"))
      return mockResponse({
        modes: ["deterministic", "local", "cloud"],
        cloud_configured: false,
        cloud_model: "gpt-4o-mini",
        local_model: "qwen3.5:9b",
      });
    return mockResponse({});
  });
});

describe("OpenTrace local UI", () => {
  it("shows a loading state then a truthful empty import state", async () => {
    render(<App />);

    expect(
      screen.getByText("Opening your local workspace…"),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Your Instagram, understood."),
    ).toBeInTheDocument();
    expect(screen.getByText("Start with a local import")).toBeInTheDocument();
    expect(screen.getByLabelText("0 Ad categories")).toBeInTheDocument();
    expect(
      screen.getByText(/ZIP archives are not supported yet/),
    ).toBeInTheDocument();
  });

  it("shows a partial preview without exposing source values", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/preview")) {
        return mockResponse({
          status: "partial",
          source_file: "saved_posts.json",
          format_id: "instagram.saved_posts.v1",
          records_seen: 3,
          records_ready: 2,
          records_skipped: 1,
          issues: ["malformed_record"],
          evidence_classes: ["observed_activity"],
        });
      }
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    const file = new File(["synthetic-only"], "saved_posts.json", {
      type: "application/json",
    });
    await user.upload(
      screen.getByLabelText("Choose a supported Instagram JSON file"),
      file,
    );
    await user.click(screen.getByRole("button", { name: "Preview file" }));

    expect(await screen.findByText("Preview ready")).toBeInTheDocument();
    expect(
      screen.getByText(
        (_, element) => element?.textContent === "3 records found",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        (_, element) => element?.textContent === "2 ready to import",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText((_, element) => element?.textContent === "1 skipped"),
    ).toBeInTheDocument();
    expect(screen.queryByText("synthetic-only")).not.toBeInTheDocument();
  });

  it("does not allow a rejected preview to be imported", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/preview")) {
        return mockResponse({
          status: "rejected",
          source_file: "other_categories_used_to_reach_you.json",
          format_id: "instagram.ad_categories.v1",
          records_seen: 1,
          records_ready: 0,
          records_skipped: 1,
          issues: ["malformed_vector"],
          evidence_classes: [],
        });
      }
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.upload(
      screen.getByLabelText("Choose a supported Instagram JSON file"),
      new File(["{}"], "other_categories_used_to_reach_you.json", {
        type: "application/json",
      }),
    );
    await user.click(screen.getByRole("button", { name: "Preview file" }));

    expect(await screen.findByText("Preview rejected")).toBeInTheDocument();
    expect(screen.getByText(/could not be validated/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Add to my graph/ }),
    ).toBeDisabled();
  });

  it("shows an API rejection instead of an import success message", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/preview")) {
        return mockResponse({
          status: "success",
          source_file: "saved_posts.json",
          format_id: "instagram.saved_posts.v1",
          records_seen: 1,
          records_ready: 1,
          records_skipped: 0,
          issues: [],
          evidence_classes: ["observed_activity"],
        });
      }
      if (url.startsWith("/api/import"))
        return mockResponse({ detail: "malformed_vector" }, 400);
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.upload(
      screen.getByLabelText("Choose a supported Instagram JSON file"),
      new File(["{}"], "saved_posts.json", { type: "application/json" }),
    );
    await user.click(screen.getByRole("button", { name: "Preview file" }));
    await user.click(
      await screen.findByRole("button", { name: /Add to my graph/ }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The local API couldn't process that file.",
    );
    expect(
      screen.queryByText("Import saved to this device."),
    ).not.toBeInTheDocument();
  });

  it("explains when local Ollama is unavailable", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/ask"))
        return mockResponse({ detail: "ollama_unavailable" }, 503);
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.upload(
      screen.getByLabelText("Choose a supported Instagram JSON file"),
      new File(["[]"], "saved_posts.json", { type: "application/json" }),
    );
    // The question page remains available to explain the setup even without imported data.
    await user.click(screen.getByRole("button", { name: "Ask OpenTrace" }));
    await user.selectOptions(screen.getByLabelText("Answer mode"), "local");
    const question = screen.getByLabelText("Question for OpenTrace");
    await user.type(question, "How many saved posts?");
    await user.keyboard("{Enter}");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The local AI model isn't reachable.",
    );
  });

  it("shows a safe actionable error for invalid JSON", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/preview")) {
        return mockResponse({ detail: "invalid_json" }, 400);
      }
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    const file = new File(["{not-json"], "saved_posts.json", {
      type: "application/json",
    });
    await user.upload(
      screen.getByLabelText("Choose a supported Instagram JSON file"),
      file,
    );
    await user.click(screen.getByRole("button", { name: "Preview file" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "OpenTrace couldn't read this as valid JSON.",
    );
    expect(screen.queryByText("{not-json")).not.toBeInTheDocument();
  });

  it("does not show question suggestions when no imported data exists", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.click(screen.getByRole("button", { name: "Ask OpenTrace" }));
    await user.selectOptions(screen.getByLabelText("Answer mode"), "cloud");

    expect(
      await screen.findByText(/Enter an OpenAI API key below/),
    ).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(
      "sends your question and bounded records retrieved",
    );
    expect(
      screen.getByText(
        "Import a supported file before asking a data question.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("TRY A QUESTION")).not.toBeInTheDocument();
  });

  it("submits the entered OpenAI key only with cloud-mode questions", async () => {
    let requestBody: Record<string, unknown> | null = null;
    installFetch((url, init) => {
      if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.endsWith("/api/assistant-options"))
        return mockResponse({
          modes: ["deterministic", "local", "cloud"],
          cloud_configured: false,
          local_model: "qwen3.5:9b",
        });
      if (url.endsWith("/api/ask")) {
        requestBody = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return mockResponse({ answer: "No evidence", status: "abstained" });
      }
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.click(screen.getByRole("button", { name: "Ask OpenTrace" }));
    await user.selectOptions(screen.getByLabelText("Answer mode"), "cloud");
    await user.click(screen.getByLabelText("Remember on this device"));
    await user.type(screen.getByLabelText("OpenAI API key"), "sk-test-key");
    await user.clear(screen.getByLabelText("Cloud model ID"));
    await user.type(screen.getByLabelText("Cloud model ID"), "gpt-4o");
    await user.type(
      screen.getByLabelText("Question for OpenTrace"),
      "Which advertisers appear?",
    );
    await user.click(screen.getByRole("button", { name: "Send question" }));

    await screen.findByText("No evidence");
    expect(requestBody).toMatchObject({
      mode: "cloud",
      cloud_api_key: "sk-test-key",
      cloud_model: "gpt-4o",
      question: "Which advertisers appear?",
    });
    expect(screen.getByLabelText("OpenAI API key")).toHaveValue("sk-test-key");
    expect(localStorage.getItem("opentrace.cloud-api-key")).toBe("sk-test-key");
  });

  it("shows cloud provider errors beside the question and labels the selected mode", async () => {
    installFetch((url) => {
      if (url.endsWith("/api/overview"))
        return mockResponse({
          ...emptyOverview,
          coverage: {
            ad_categories: 0,
            advertisers: 3,
            saved_posts: 0,
            source_records: 3,
          },
        });
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.endsWith("/api/assistant-options"))
        return mockResponse({
          modes: ["deterministic", "local", "cloud"],
          cloud_configured: false,
          cloud_model: "gpt-4o-mini",
          local_model: "qwen3.5:9b",
        });
      if (url.endsWith("/api/ask"))
        return mockResponse({ detail: "cloud_model_not_found" }, 503);
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.click(screen.getByRole("button", { name: "Ask OpenTrace" }));
    await user.selectOptions(screen.getByLabelText("Answer mode"), "cloud");
    await user.type(screen.getByLabelText("OpenAI API key"), "sk-test");
    await user.type(
      screen.getByLabelText("Question for OpenTrace"),
      "Which advertisers appear?",
    );
    await user.click(screen.getByRole("button", { name: "Send question" }));

    expect(
      await screen.findByText(/OpenAI rejected this model for the request/),
    ).toBeInTheDocument();
    expect(screen.getByText("Cloud opt-in")).toBeInTheDocument();
    expect(
      screen.queryByText(/local model took too long/i),
    ).not.toBeInTheDocument();
  });

  it("offers the cross-source theme question after importing data", async () => {
    let submittedQuestion = "";
    let submittedMode = "";
    installFetch((url, init) => {
      if (url.endsWith("/api/overview"))
        return mockResponse({
          ...emptyOverview,
          coverage: {
            ad_categories: 4,
            advertisers: 3,
            saved_posts: 4,
            source_records: 11,
          },
        });
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      if (url.startsWith("/api/evidence/"))
        return mockResponse({
          source_file: "saved_posts.json",
          source_locator: "record:0",
          evidence_class: "observed_activity",
        });
      if (url.startsWith("/api/ask")) {
        const request = JSON.parse(String(init?.body));
        submittedQuestion = request.question;
        submittedMode = request.mode;
        return mockResponse({
          answer: "Possible exact-word theme overlap; not causal evidence.",
          status: "answered",
          mode: "local",
          model: "qwen3.5:9b",
          evidence_class: "calculated",
          evidence: [
            {
              record_id: "saved-record-1",
              kind: "saved_post",
              name: "Balcony gardening for beginners",
              source_file: "saved_posts.json",
              source_locator: "record:0",
              evidence_class: "observed_activity",
            },
          ],
          limitation: "Does not establish ad delivery causation.",
        });
      }
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await user.click(screen.getByRole("button", { name: "Ask OpenTrace" }));
    await user.selectOptions(screen.getByLabelText("Answer mode"), "local");
    await user.click(
      screen.getByRole("button", {
        name: "Do my saved posts overlap with advertiser names or ad categories?",
      }),
    );

    expect(submittedQuestion).toBe(
      "Do my saved posts overlap with advertiser names or ad categories?",
    );
    expect(submittedMode).toBe("local");
    expect(
      await screen.findByText(
        "Possible exact-word theme overlap; not causal evidence.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Local model · qwen3.5:9b")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Balcony gardening/ }));
    expect(await screen.findByText("saved_posts.json")).toBeInTheDocument();
    expect(screen.getByText("record:0")).toBeInTheDocument();
  });

  it("shows calculated ad themes separately from sourced activity records", async () => {
    const savedEvidence = {
      record_id: "saved-1",
      name: "Balcony gardening for beginners",
      kind: "saved_post",
      occurred_at: 1796500000,
      source_file: "saved_posts.json",
      source_locator: "record:0",
      evidence_class: "observed_activity",
    };
    installFetch((url) => {
      if (url.endsWith("/api/overview"))
        return mockResponse({
          ...emptyOverview,
          coverage: {
            ad_categories: 1,
            advertisers: 1,
            saved_posts: 1,
            source_records: 3,
          },
          ad_profile: [
            {
              kind: "ad_category",
              record_id: "category-1",
              name: "Home gardening",
              relationship: "platform-reported category",
              evidence_class: "platform_reported",
              source_file: "other_categories_used_to_reach_you.json",
              source_locator: "section:0/category:0",
            },
            {
              kind: "advertiser",
              record_id: "advertiser-1",
              name: "Northstar Gardening Supply",
              relationship: "matched audience list",
              evidence_class: "platform_reported",
              source_file:
                "advertisers_using_your_activity_or_information.json",
              source_locator: "section:0/advertiser:0",
            },
          ],
          thematic_overlaps: {
            method: "Exact shared words, four or more characters.",
            limitation: "Does not establish targeting or causation.",
            candidates: [
              {
                saved_post: "saved-1",
                ad_record: "category-1",
                ad_record_kind: "ad_category",
                shared_terms: ["gardening"],
              },
            ],
            records: [
              savedEvidence,
              {
                record_id: "category-1",
                name: "Home gardening",
                kind: "ad_category",
                evidence_class: "platform_reported",
                source_file: "other_categories_used_to_reach_you.json",
                source_locator: "section:0/category:0",
              },
            ],
          },
          insights: [
            {
              id: "saved-post-count",
              title: "Saved posts in this import",
              evidence_class: "calculated",
              count: 1,
              method: "Distinct imported saved-post records.",
              evidence: [savedEvidence],
              limitation: "Not all viewed posts.",
            },
          ],
        });
      if (url.endsWith("/api/graph"))
        return mockResponse({ nodes: [], edges: [] });
      return mockResponse({});
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Your Instagram, understood.");

    await user.click(screen.getByRole("button", { name: "Ad profile" }));
    expect(
      await screen.findByText("Words that appear in both places"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("gardening", { selector: "span" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/not evidence of ad targeting or delivery/),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Activity" }));
    expect(
      await screen.findByText("Balcony gardening for beginners"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/up to 20 recent saved records/),
    ).toBeInTheDocument();
  });
});
