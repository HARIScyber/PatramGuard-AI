import assert from "node:assert/strict";
import test from "node:test";
import { createServer } from "vite";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

test("workflow views render without claiming inference before API status", async () => {
  const vite = await createServer({ server: { middlewareMode: true, hmr: false }, appType: "custom" });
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
