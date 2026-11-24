/**
 * Capturas reales de la app (para la documentación y las entregas).
 *
 *   node scripts/screenshots.mjs [url-base] [carpeta-destino]
 *
 * Requiere la app en marcha y Chromium de Playwright (`npx playwright install chromium`).
 */
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "@playwright/test";

const base = process.argv[2] ?? "http://127.0.0.1:3000";
const target = resolve(process.argv[3] ?? "../docs/entregas/img");
// Fecha en plena temporada, con la plantilla completa respondiendo el cuestionario.
const DEMO_DATE = process.argv[4] ?? "2021-09-15";

mkdirSync(target, { recursive: true });
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 1,
  locale: "es-ES",
});
const host = new URL(base).hostname;
await context.addCookies([
  { name: "statmed-team", value: "A", domain: host, path: "/" },
  { name: "statmed-date", value: DEMO_DATE, domain: host, path: "/" },
]);
const page = await context.newPage();
const errors = [];
page.on("console", (message) => {
  if (message.type() === "error") errors.push(message.text());
});

async function capture(path, name, fullPage = true) {
  const response = await page.goto(`${base}${path}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${target}/${name}.png`, fullPage });
  console.log(`${name}.png  HTTP ${response?.status()}`);
}

await capture("/dashboard", "01_dashboard");
await capture("/players", "02_plantilla");
await capture("/alerts", "03_alertas");
await capture("/analysis", "04_analisis");
// La jugadora con más prioridad del día (primera fila de la tabla ordenada).
await page.goto(`${base}/players`, { waitUntil: "networkidle" });
const first = await page.locator("a.player-link").first().getAttribute("href");
if (first) await capture(first, "05_analisis_jugadora");
// Detalle de la primera alerta del listado.
await page.goto(`${base}/alerts`, { waitUntil: "networkidle" });
const alertHref = await page.locator(".alert-row a").first().getAttribute("href");
if (alertHref) await capture(alertHref, "06_alerta_detalle");
await capture("/dashboard", "00_dashboard_pantalla", false);

if (errors.length) console.log("Errores de consola:", errors);
await browser.close();
