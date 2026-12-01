import { loopback, readConfig } from "./config.js";
import { createEngineProbe } from "./engine.js";
import { reportEvent } from "./errors.js";
import { createHttpApp } from "./http.js";
import { createFusionBuilds } from "./fusion-builds.js";
import { createJobQueue } from "./jobs.js";
import { createPythonRunner } from "./python-runner.js";
import { readDraftPolicy } from "./validation.js";

const config = readConfig();
const policy = await readDraftPolicy();
const runner = createPythonRunner(config);
const engine = createEngineProbe(runner, policy);
const jobs = createJobQueue(config, runner, engine);
const builds = createFusionBuilds(config.python, jobs);
const server = createHttpApp(config, policy, engine, jobs, builds).listen(
  {
    host: loopback,
    port: config.port,
  },
  () => {
    reportEvent("api.listening", { url: `http://${loopback}:${config.port}` });
    void engine.refresh();
  },
);
server.requestTimeout = 15000;
server.headersTimeout = 10000;

let closing = false;
function shutdown() {
  if (closing) return;
  closing = true;
  server.close();
  void Promise.all([jobs.close(), runner.close(), builds.close()]).then(() =>
    server.closeAllConnections(),
  );
}
server.on("error", (error: NodeJS.ErrnoException) => {
  reportEvent("api.startFailed", { code: error.code ?? "unknown", port: config.port });
  process.exitCode = 1;
  shutdown();
});
process.once("SIGINT", shutdown);
process.once("SIGTERM", shutdown);
