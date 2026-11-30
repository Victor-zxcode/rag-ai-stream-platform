import path from "node:path";
import { fileURLToPath } from "node:url";

const sdkRoot = path.dirname(fileURLToPath(import.meta.url));

export default {
  input: path.join(sdkRoot, "openapi.json"),
  output: {
    path: path.join(sdkRoot, "src", "generated"),
    tsConfigPath: path.join(sdkRoot, "tsconfig.json"),
  },
};
