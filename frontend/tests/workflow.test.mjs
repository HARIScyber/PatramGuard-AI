import assert from "node:assert/strict";
import test from "node:test";
import { createServer } from "vite";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

function testServer() {
  return createServer({
    server: { middlewareMode: true, hmr: false, watch: null },
    optimizeDeps: { noDiscovery: true, include: [] },
    appType: "custom",
  });
}

test("only a hosted session timeout redirects to sign-in", async (context) => {
  const vite = await testServer();
  const redirects = [];
  const previousWindow = globalThis.window;
  try {
    const { api } = await vite.ssrLoadModule("/src/services/api.ts");
    globalThis.window = { location: { replace: (path) => redirects.push(path) } };
    const request = context.mock.method(globalThis, "fetch", async () =>
      Response.json({ detail: { message: "API key required" } }, { status: 401 }));
    await assert.rejects(api.systemStatus(), /API key required/);
    assert.deepEqual(redirects, []);
    request.mock.mockImplementation(async () =>
      new Response(null, { status: 401, headers: { "X-Workspace-Login": "required" } }));
    await assert.rejects(api.systemStatus(), /session expired/);
    assert.deepEqual(redirects, ["/"]);
  } finally {
    if (previousWindow === undefined) delete globalThis.window;
    else globalThis.window = previousWindow;
    await vite.close();
  }
});

test("workflow views render without claiming inference before API status", async () => {
  const vite = await testServer();
  try {
    const { default: App } = await vite.ssrLoadModule("/src/App.tsx");
    const home = renderToStaticMarkup(createElement(App));
    assert.match(home, /Checking model status/);
    assert.doesNotMatch(home, /Connected to|HF_TOKEN unset/);
    const { UploadPage } = await vite.ssrLoadModule("/src/pages/UploadPage.tsx");
    const upload = renderToStaticMarkup(createElement(UploadPage));
    for (const task of ["invoice_extraction", "receipt_extraction", "certificate_extraction"]) {
      assert.ok(upload.includes(task));
    }
    const { BenchmarkPage } = await vite.ssrLoadModule("/src/pages/BenchmarkPage.tsx");
    assert.match(renderToStaticMarkup(createElement(BenchmarkPage)), /Simulated StressBench/);
  } finally {
    await vite.close();
  }
});
