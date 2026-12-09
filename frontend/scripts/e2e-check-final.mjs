// Comprobación visual: la app no muestra el modelo de lesión en ninguna página.
// Uso: node scripts/e2e-check-final.mjs <base-url> <carpeta-capturas>
import { chromium } from "playwright";
const [BASE, OUT] = process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("console", (m) => m.type() === "error" && errors.push(`console: ${m.text()}`));
page.on("response", (r) => r.status() >= 400 && errors.push(`${r.status()} ${r.url()}`));
const banned = /modelo de lesión|lesión \(ml\)|riesgo de lesión|lesión próxima|patrón asociado a lesión/i;
const pages = [
  ["/dashboard", "final_dashboard"],
  ["/predictions", "final_predictions"],
  ["/predictions/modelos", "final_modelos"],
  ["/analysis?player=TeamA-3f6c1b52-8e0d-5a47-9b1e-c27d40a8e915", "final_profile_A41"],
  ["/alerts", "final_alerts"],
];
for (const [path, shot] of pages) {
  await page.goto(`${BASE}${path}`, { waitUntil: "networkidle" });
  await page.screenshot({ path: `${OUT}/${shot}.png`, fullPage: true });
  const text = await page.locator("body").innerText();
  const hit = text.match(banned);
  console.log(path, "| svg:", await page.locator("svg.recharts-surface").count(), "| lesión-modelo:", hit ? hit[0] : "no");
}
// Backtest desde el perfil de un jugador con molestias
await page.goto(`${BASE}/analysis?player=TeamA-3f6c1b52-8e0d-5a47-9b1e-c27d40a8e915#lesiones`, { waitUntil: "networkidle" });
const link = page.locator('a[href*="/analysis/backtest"]').first();
if (await link.count()) {
  await link.click();
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: `${OUT}/final_backtest.png`, fullPage: true });
  console.log("backtest filas:", await page.locator("table tbody tr").count(), "| percentil:", (await page.locator("body").innerText()).includes("Percentil modelo"));
} else console.log("backtest: sin molestias en ese perfil");
console.log("ERRORES:", errors.length ? errors : "ninguno");
await browser.close();
