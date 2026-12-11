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
  installFetch((url) => {
    if (url.endsWith("/api/overview")) return mockResponse(emptyOverview);
    if (url.endsWith("/api/graph"))
      return mockResponse({ nodes: [], edges: [] });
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
    render(<App />);
    await screen.findByText("Your Instagram, understood.");
    await userEvent.click(
      screen.getByRole("button", { name: "Ask OpenTrace" }),
    );

    expect(
      screen.getByText(
        "Import a supported file before asking a data question.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("TRY A QUESTION")).not.toBeInTheDocument();
  });
});
