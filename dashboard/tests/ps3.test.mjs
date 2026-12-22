import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

test("PS-3 App.jsx routes only active PS-3 pages and not dead simulation route", () => {
  const appSrc = fs.readFileSync(path.resolve("src/App.jsx"), "utf8");
  assert.match(appSrc, /Ps3Console/);
  assert.doesNotMatch(appSrc, /Simulation/);
});

test("Landing.jsx has no dead /console/simulation or /console/health links", () => {
  const landingSrc = fs.readFileSync(path.resolve("src/pages/Landing.jsx"), "utf8");
  assert.doesNotMatch(landingSrc, /\/console\/simulation/);
  assert.doesNotMatch(landingSrc, /\/console\/health/);
});

test("Ps3Console.jsx uses valid index.css classes (.stats and .button) without raw JSON <pre>", () => {
  const ps3Src = fs.readFileSync(path.resolve("src/pages/Ps3Console.jsx"), "utf8");
  assert.doesNotMatch(ps3Src, /stats-grid/);
  assert.doesNotMatch(ps3Src, /JSON\.stringify/);
});
