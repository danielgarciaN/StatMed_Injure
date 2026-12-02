// Recorrido real del despliegue público (navegador headless). Uso:
//   node scripts/e2e-public.mjs https://statmed-injury.vercel.app <carpeta-capturas>
import { chromium } from "playwright";

const BASE = process.argv[2];
const OUT = process.argv[3];
const log = (...a) => console.log(...a);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on(
  "console",
  (m) => m.type() === "error" && errors.push(`console: ${m.text()}`),
);
page.on(
  "response",
  (r) => r.status() >= 400 && errors.push(`${r.status()} ${r.url()}`),
);

async function go(path, shot) {
  await page.goto(`${BASE}${path}`, { waitUntil: "networkidle" });
  if (shot)
    await page.screenshot({ path: `${OUT}/${shot}.png`, fullPage: false });
}

// 1) Dashboard y gráficos
await go("/dashboard", "e2e_dashboard");
log(
  "dashboard svg (gráficos):",
  await page.locator("svg.recharts-surface").count(),
);

// 2) Cambio de equipo desde la cabecera
await page.selectOption("#team", "B");
await page.waitForLoadState("networkidle");
log(
  "equipo tras cambio:",
  await page.locator("#team").inputValue(),
  "fecha:",
  await page.locator("#date").inputValue(),
);

// 3) Fecha 12/11/2021 con el selector
await page.fill("#date", "2021-11-12");
await page.locator("#date").dispatchEvent("change");
await page.waitForLoadState("networkidle");
await page.waitForTimeout(1500);
log("fecha elegida:", await page.locator("#date").inputValue());

// 4) Predicciones: filtros y "Ver jugador"
await go("/predictions", "e2e_predictions_1211");
log(
  "filas ranking (12-nov, B):",
  await page.locator("table.ranking tbody tr").count(),
);
await page.getByRole("link", { name: "Atención" }).first().click();
await page.waitForLoadState("networkidle");
log(
  "filtro Atención url:",
  page.url().replace(BASE, ""),
  "filas:",
  await page.locator("table.ranking tbody tr").count(),
);
const first = page.locator("table.ranking tbody tr").first();
const name = await first.locator("strong").textContent();
await first.getByRole("link", { name: /Ver jugador/ }).click();
await page.waitForLoadState("networkidle");
log(
  "Ver jugador:",
  name,
  "->",
  (await page.locator(".profile-identity h2").textContent())?.trim(),
);

// 5) Los cuatro jugadores de prueba en su fecha por defecto
await page.context().clearCookies();
for (const [code, id] of [
  ["A41", "TeamA-3f6c1b52-8e0d-5a47-9b1e-c27d40a8e915"],
  ["A42", "TeamA-b81d7e04-52c9-5f36-a4d8-06e93fb17c2a"],
  ["B39", "TeamB-64e2a9f7-1d3b-5c80-8f25-9ab05c7d31e6"],
  ["B40", "TeamB-d7053c18-f94a-5e62-b7c1-48f26e90ad5b"],
]) {
  await go(`/analysis?player=${id}`, `e2e_${code}`);
  const shown = (
    await page.locator(".profile-identity h2").textContent()
  )?.trim();
  await page.locator("#recuperacion").scrollIntoViewIfNeeded();
  await page.waitForTimeout(800);
  const charts = await page.locator("svg.recharts-surface").count();
  log(
    `perfil ${code}:`,
    shown,
    "| gráficos:",
    charts,
    "| resumen:",
    await page.locator(".summary-block").count(),
  );
}

// 6) Gestión de alertas desde el formulario (server action)
await go("/alerts/A10-20200401");
await page.selectOption("select[name=status]", "dismissed");
await page.fill("input[name=action]", "Prueba de formulario del despliegue");
await page.fill("textarea[name=note]", "Comprobación técnica, no clínica");
await page.fill("input[name=author]", "Sistema");
await page.getByRole("button", { name: /Registrar actuación/ }).click();
await page.getByText("Actuación registrada.").waitFor({ timeout: 20000 });
await page.reload({ waitUntil: "networkidle" });
log(
  "alerta tras recargar:",
  await page.locator(".alert-management .status-chip").first().textContent(),
  "| entradas staff:",
  await page.locator(".history-staff").count(),
);

log("ERRORES:", errors.length ? errors : "ninguno");
await browser.close();
