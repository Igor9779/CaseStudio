import { spawn } from "node:child_process";
import { join } from "node:path";
import { performance } from "node:perf_hooks";
import type { GeometryCalculationRequest } from "@case-studio/config-schema";
import type { CalculationTimings } from "@case-studio/shared/local-calculation";
import { projectRoot } from "./config.js";
import type { ApiConfig } from "./config.js";
import { apiError } from "./errors.js";
import type { ApiError } from "./errors.js";

type ProcessTimings = Pick<
  CalculationTimings,
  "launchMs" | "pythonMs" | "pipelineMs" | "serializationMs"
>;
export interface PythonOutput {
  stdout: Buffer;
  timings: ProcessTimings;
}

function parseStderr(stderr: string): {
  code?: string;
  path?: string;
  pipelineMs: number | null;
  serializationMs: number | null;
} {
  const metadata: ReturnType<typeof parseStderr> = { pipelineMs: null, serializationMs: null };
  for (const line of stderr.split("\n")) {
    try {
      const row = JSON.parse(line);
      if (typeof row?.error?.code === "string") {
        metadata.code = row.error.code;
        if (typeof row.error.path === "string") metadata.path = row.error.path;
      }
      for (const field of ["pipelineMs", "serializationMs"] as const) {
        const value: unknown = row?.timings?.[field];
        if (typeof value === "number" && Number.isFinite(value) && value >= 0)
          metadata[field] = value;
      }
    } catch {
      // Native stack traces and local paths stay outside HTTP responses.
    }
  }
  return metadata;
}

export function createPythonRunner(
  config: Pick<ApiConfig, "python" | "pythonTimeoutMs" | "resultBytes">,
) {
  const active = new Set<Promise<void>>();
  const stop = new AbortController();

  function run(
    args: readonly string[],
    input: string,
    signal: AbortSignal,
    timeoutMs: number,
    stdoutLimit: number,
  ): Promise<PythonOutput> {
    if (signal.aborted || stop.signal.aborted)
      return Promise.reject(apiError(409, "job.cancelled", "The calculation was cancelled."));
    const result = new Promise<PythonOutput>((resolve, reject) => {
      const started = performance.now();
      let launchMs = 0;
      const child = spawn(config.python, ["-s", "-m", "geometry_plan", ...args, "--timings"], {
        cwd: projectRoot,
        env: {
          ...process.env,
          PYTHONPATH: join(projectRoot, "cad-engine"),
          PYTHONHOME: "",
          PYTHONNOUSERSITE: "1",
          PYTHONUNBUFFERED: "1",
        },
        stdio: ["pipe", "pipe", "pipe"],
        shell: false,
        windowsHide: true,
      });
      const stdout: Buffer[] = [];
      const stderr: Buffer[] = [];
      let outputBytes = 0;
      let errorBytes = 0;
      let failure: ApiError | undefined;
      let escalation: NodeJS.Timeout | undefined;
      function abort(error: ApiError) {
        if (failure) return;
        failure = error;
        child.kill("SIGTERM");
        escalation = setTimeout(() => {
          child.kill("SIGKILL");
        }, 1000);
        escalation.unref();
      }
      const cancel = () => abort(apiError(409, "job.cancelled", "The calculation was cancelled."));
      signal.addEventListener("abort", cancel, { once: true });
      stop.signal.addEventListener("abort", cancel, { once: true });
      const timer = setTimeout(
        () => abort(apiError(504, "engine.timeout", "Python exceeded the calculation timeout.")),
        timeoutMs,
      );
      timer.unref();
      child.on("spawn", () => {
        launchMs = performance.now() - started;
      });
      child.on("error", () => {
        failure ??= apiError(
          503,
          "engine.unavailable",
          "The configured Python interpreter could not be started.",
        );
      });
      child.stdin.on("error", () => {
        // Exit and bounded stderr carry the reason for an early close by the child.
      });
      child.stdout.on("data", (chunk: Buffer) => {
        outputBytes += chunk.length;
        if (outputBytes > stdoutLimit)
          abort(apiError(502, "engine.outputLimit", "Python produced too much output."));
        else if (!failure) stdout.push(chunk);
      });
      child.stderr.on("data", (chunk: Buffer) => {
        errorBytes += chunk.length;
        if (errorBytes > 64 * 1024)
          abort(apiError(502, "engine.outputLimit", "Python produced too much diagnostic output."));
        else if (!failure) stderr.push(chunk);
      });
      child.on("close", (code) => {
        clearTimeout(timer);
        clearTimeout(escalation);
        stop.signal.removeEventListener("abort", cancel);
        signal.removeEventListener("abort", cancel);
        if (failure) {
          reject(failure);
          return;
        }
        const metadata = parseStderr(Buffer.concat(stderr).toString("utf8"));
        if (code !== 0) {
          reject(
            code === 2
              ? apiError(
                  422,
                  metadata.code ?? "engine.rejectedRequest",
                  "Python rejected this calculation request.",
                  metadata.path,
                )
              : apiError(
                  502,
                  "engine.execution",
                  "Python could not run the calculation. Check the interpreter and project dependencies.",
                ),
          );
          return;
        }
        resolve({
          stdout: Buffer.concat(stdout),
          timings: {
            launchMs,
            pythonMs: performance.now() - started,
            pipelineMs: metadata.pipelineMs,
            serializationMs: metadata.serializationMs,
          },
        });
      });
      child.stdin.end(input, "utf8");
    });
    const done = result.then(
      () => undefined,
      () => undefined,
    );
    active.add(done);
    void done.then(() => active.delete(done));
    return result;
  }

  return {
    describe: () => run(["--describe"], "", stop.signal, 15000, 512 * 1024),
    calculate: (request: GeometryCalculationRequest, signal: AbortSignal) =>
      run(["-"], JSON.stringify(request), signal, config.pythonTimeoutMs, config.resultBytes),
    async close() {
      stop.abort();
      await Promise.all(active);
    },
  };
}
export type PythonRunner = ReturnType<typeof createPythonRunner>;
