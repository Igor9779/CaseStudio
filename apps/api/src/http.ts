import express from "express";
import type { ErrorRequestHandler } from "express";
import type {
  CalculationCapabilities,
  CalculationHealth,
} from "@case-studio/shared/local-calculation";
import type { DraftPolicy } from "@case-studio/shared/draft-policy";
import type { ApiConfig } from "./config.js";
import type { EngineProbe } from "./engine.js";
import { ApiError, apiError, reportEvent } from "./errors.js";
import type { createJobQueue } from "./jobs.js";
import { checkRequest } from "./validation.js";
import { createFusionBuilds } from "./fusion-builds.js";

export function createHttpApp(
  config: ApiConfig,
  policy: DraftPolicy,
  engine: EngineProbe,
  jobs: ReturnType<typeof createJobQueue>,
  builds: ReturnType<typeof createFusionBuilds> = createFusionBuilds(config.python, jobs),
) {
  const app = express();
  const attempts: number[] = [];
  app.disable("x-powered-by");
  app.set("trust proxy", false);
  app.use((req, res, next) => {
    res.set({ "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" });
    const host = req.get("host") ?? "";
    const origin = req.get("origin");
    const source = req.get("sec-fetch-site");
    if (
      !config.allowedHosts.has(host) ||
      (origin !== undefined && !config.allowedOrigins.has(origin)) ||
      (source !== undefined && source !== "same-origin" && source !== "none")
    ) {
      next(
        apiError(
          403,
          "http.origin",
          "The calculation API accepts requests from the local Case Studio origin.",
        ),
      );
      return;
    }
    if (req.method === "POST") {
      if (!req.is("application/json") || req.get("x-case-studio") !== "1") {
        next(
          apiError(
            415,
            "http.contentType",
            "Use application/json and the local Case Studio request header.",
          ),
        );
        return;
      }
    }
    next();
  });
  app.use(express.json({ limit: config.requestBytes, inflate: false, strict: true }));

  app.get("/api/health", (_req, res) => {
    void engine.refresh();
    const health: CalculationHealth = { api: "ready", protocolVersion: 1, engine: engine.status() };
    res.json(health);
  });
  app.get("/api/capabilities", (_req, res) => {
    void engine.refresh();
    const library = engine.library();
    if (!library)
      throw apiError(
        503,
        "engine.unavailable",
        "The Python library is unavailable. Check engine health.",
      );
    const capabilities: CalculationCapabilities = { protocolVersion: 1, library };
    res.json(capabilities);
  });
  app.post("/api/calculations", (req, res) => {
    const now = performance.now();
    while (attempts[0] !== undefined && now - attempts[0] >= 60000) attempts.shift();
    if (attempts.length >= config.actionsPerMinute) {
      res.set("Retry-After", "60");
      throw apiError(429, "http.rateLimit", "The local calculation rate limit was reached.");
    }
    attempts.push(now);
    void engine.refresh();
    if (engine.status().status !== "ready")
      throw apiError(
        503,
        "engine.unavailable",
        "The Python engine is unavailable. Check engine health.",
      );
    const job = jobs.submit(checkRequest(policy, req.body));
    res.location(`/api/calculations/${job.id}`).status(202).json(job);
  });
  app.get("/api/calculations/:id", (req, res) => res.json(jobs.status(req.params.id)));
  app.get("/api/calculations/:id/result", (req, res) =>
    res.type("application/json").send(jobs.result(req.params.id)),
  );
  app.post("/api/calculations/:id/cancel", (req, res) =>
    res.status(202).json(jobs.cancel(req.params.id)),
  );
  app.post("/api/builds/prepare", async (req, res) => {
    const summary = await builds.prepare(req.body);
    res.location(`/api/builds/${summary.id}`).status(201).json(summary);
  });
  app.get("/api/builds/:id", (req, res) => res.json(builds.status(req.params.id)));
  app.get("/api/builds/:id/package", (req, res) => {
    const data = builds.package(req.params.id);
    res.attachment(`case-studio-${req.params.id}.build.json`).type("application/json").send(data);
  });
  app.post("/api/builds/:id/result", (req, res) =>
    res.json(builds.importReport(req.params.id, req.body)),
  );
  app.use((_req, _res, next) =>
    next(apiError(404, "http.notFound", "This local API route does not exist.")),
  );
  const handleError: ErrorRequestHandler = (error: unknown, _req, res, next) => {
    if (res.headersSent) {
      next(error);
      return;
    }
    let failure: ApiError;
    if (error instanceof ApiError) failure = error;
    else if (typeof error === "object" && error && "type" in error) {
      failure =
        error.type === "entity.too.large"
          ? apiError(413, "http.size", "The JSON request is too large.")
          : error.type === "encoding.unsupported" || error.type === "charset.unsupported"
            ? apiError(415, "http.encoding", "Use uncompressed UTF-8 JSON.")
            : apiError(400, "http.json", "The request body could not be decoded as JSON.");
    } else {
      reportEvent("http.internalError");
      failure = apiError(
        500,
        "http.internal",
        "The local calculation service could not process the request.",
      );
    }
    res.status(failure.status).json({ error: failure.problem });
  };
  app.use(handleError);
  return app;
}
