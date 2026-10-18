import assert from "node:assert/strict";
import test from "node:test";
import { backendUrl } from "../lib/backend-url.ts";

test("binding overrides standalone URL and preserves binding and API prefixes", () => {
  for (const base of ["https://internal.example/backend", "https://internal.example/backend/"]) {
    const url = backendUrl("/api/v1/players?limit=2", {
      BACKEND_INTERNAL_URL: base,
      API_BASE_URL: "http://127.0.0.1:8000",
    });
    assert.equal(url.href, "https://internal.example/backend/api/v1/players?limit=2");
  }
});

test("binding is read per request, so builds need no binding", () => {
  const env = { NODE_ENV: "production" };
  assert.equal(backendUrl("/api/v1/players", env), undefined);
  env.BACKEND_INTERNAL_URL = "https://internal.example";
  assert.equal(backendUrl("/api/v1/players", env).href, "https://internal.example/api/v1/players");
});

test("standalone development keeps its fallback, but Vercel never assumes localhost", () => {
  assert.equal(backendUrl("/health", { NODE_ENV: "development" }).href, "http://127.0.0.1:8000/health");
  assert.equal(backendUrl("/health", { NODE_ENV: "development", VERCEL: "1" }), undefined);
  assert.equal(backendUrl("/health", { API_BASE_URL: "http://localhost:9000/" }).href, "http://localhost:9000/health");
});
