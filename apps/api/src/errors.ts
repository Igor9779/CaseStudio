import type { CalculationProblem } from "@case-studio/shared/local-calculation";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly problem: CalculationProblem,
  ) {
    super(problem.detail);
  }
}

export function apiError(status: number, code: string, detail: string, path?: string) {
  return new ApiError(status, { code, detail, ...(path ? { path } : {}) });
}

export function reportEvent(event: string, data: Record<string, string | number> = {}) {
  process.stderr.write(
    JSON.stringify({ timestamp: new Date().toISOString(), event, ...data }) + "\n",
  );
}
