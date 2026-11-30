import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const config = path.join(root, "openapi-ts.config.mjs");

execSync(
  `openapi-ts --file "${config}"`,
  { stdio: "inherit", cwd: root },
);
