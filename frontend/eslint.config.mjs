import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals, ...nextTs,
  { rules: { "no-unreachable": "error" } },
  globalIgnores([".next/**", "next-env.d.ts", "src/types/api.generated.ts"]),
]);
