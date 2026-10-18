import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

const playerId = "8b63b58c-1c79-51f6-a094-2890bfac7ddf";
const screenshots = path.resolve("../.artifacts/frontend-mvp");

test("staff navigates from team to player history and alerts", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/team");
  await expect(
    page.getByRole("heading", { name: "Plantilla", exact: true }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(12);
  await page.getByRole("link", { name: "P001", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "P001", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Evolución temporal" }),
  ).toBeVisible();
  await expect(page.getByText("No hay lesiones registradas.")).toBeVisible();
  await expect(
    page
      .getByText("Alerta sintética manual para probar estados de interfaz.")
      .first(),
  ).toBeVisible();
  await page.getByLabel("Variable", { exact: true }).selectOption("fatigue");
  await expect(page.locator(".chart-summary")).toContainText("Escala demo 1–5");
  await page.getByRole("button", { name: "7 días", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "7 días", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page
    .getByLabel("Variable", { exact: true })
    .selectOption("wellness_score");
  await expect(page.getByText("No hay registros de wellness.")).toBeVisible();
  await page
    .getByLabel("Variable", { exact: true })
    .selectOption("session_rpe");
  await page.getByLabel("Tipo de evento").selectOption("alert");
  await page.locator(".event-timeline button").first().click();
  await expect(page.locator(".event-timeline button").first()).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page
    .getByRole("navigation")
    .getByRole("link", { name: "Alertas", exact: true })
    .click();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  expect(errors).toEqual([]);
});

test("roster search, filters, sorting and empty state work together", async ({
  page,
}) => {
  await page.goto("/players");
  await page
    .getByRole("searchbox", { name: "Buscar jugador", exact: true })
    .fill("P001");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page
    .getByRole("searchbox", { name: "Buscar jugador", exact: true })
    .fill("no existe");
  await expect(
    page.getByText("Ningún jugador coincide con los filtros."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(12);
  await page.getByLabel("Posición", { exact: true }).selectOption("GK");
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await expect(page.locator("tbody tr td:nth-child(2)")).toHaveText([
    "GK",
    "GK",
    "GK",
  ]);
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await page
    .getByRole("group", { name: "Estado de jugadores" })
    .getByRole("button", { name: /^Alta/ })
    .click();
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await page.getByLabel("Ordenar por").selectOption("load");
  const loads = await page
    .locator("tbody tr td:nth-child(4) strong")
    .allTextContents();
  const numeric = loads.map((value) =>
    Number(value.replaceAll(".", "").replace(",", ".")),
  );
  expect(numeric).toEqual([...numeric].sort((a, b) => b - a));
  await page.locator("tbody tr").first().locator("td").nth(3).click();
  await expect(page).toHaveURL(/\/players\/[0-9a-f-]+$/);
});

test("alert severity and status filters, detail and read-only review", async ({
  page,
}) => {
  await page.goto("/alerts");
  await page
    .getByRole("group", { name: "Nivel de alertas" })
    .getByRole("button", { name: "Alta", exact: true })
    .click();
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByLabel("Estado de alerta").selectOption("reviewed");
  await expect(
    page.getByText("No existen alertas para estos filtros."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  await page.getByRole("button", { name: "Ver detalle" }).first().click();
  await expect(
    page.getByRole("button", { name: "Marcar revisada" }),
  ).toBeDisabled();
  await expect(page.getByRole("button", { name: "Descartar" })).toBeDisabled();
  await expect(
    page.getByText("Revisión no habilitada", { exact: false }),
  ).toBeVisible();
});

test("analysis selects another player and metric", async ({ page }) => {
  await page.goto("/analysis");
  const secondId = await page
    .getByLabel("Jugador", { exact: true })
    .locator("option")
    .filter({ hasText: "P002" })
    .getAttribute("value");
  await page.getByLabel("Jugador", { exact: true }).selectOption(secondId!);
  await page.getByRole("button", { name: "Analizar jugador" }).click();
  await expect(
    page.getByRole("heading", { name: "P002", exact: true }),
  ).toBeVisible();
  await expect(page).toHaveURL(new RegExp("player=" + secondId));
  await page
    .getByLabel("Variable", { exact: true })
    .selectOption("total_distance");
  await page.getByRole("button", { name: "3 meses", exact: true }).click();
  await expect(page.locator(".chart-summary")).toContainText("m");
  await page.getByText("Ver datos del gráfico", { exact: true }).click();
  await expect(
    page.getByRole("table", { name: "Datos de Distancia" }),
  ).toBeVisible();
});

test("desktop layouts preserve content at 1440, 1366 and 1024", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await mkdir(screenshots, { recursive: true });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const width of [1440, 1366, 1024]) {
    await page.setViewportSize({ width, height: 1000 });
    for (const route of ["/dashboard", "/players", "/players/" + playerId]) {
      await page.goto(route);
      await expect(
        page.locator("h1").filter({ hasNotText: "Cargando datos" }),
      ).toBeVisible();
      await expect(page.getByRole("status")).toHaveCount(0);
      await expect(page.locator("main [role=alert]")).toHaveCount(0);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
      await page.screenshot({
        path: path.join(
          screenshots,
          (route.includes(playerId) ? "profile" : route.slice(1)) +
            "-" +
            width +
            ".png",
        ),
        fullPage: true,
      });
    }
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  for (const route of ["/alerts", "/analysis"]) {
    await page.goto(route);
    await expect(
      page.locator("h1").filter({ hasNotText: "Cargando datos" }),
    ).toBeVisible();
    await expect(page.getByRole("status")).toHaveCount(0);
    await page.screenshot({
      path: path.join(screenshots, route.slice(1) + "-1440.png"),
      fullPage: true,
    });
  }
  expect(errors).toEqual([]);
});

test("mobile layout and unknown player", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/players");
  await expect(
    page.getByRole("link", { name: "P012", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.goto("/players/00000000-0000-0000-0000-000000000000");
  await expect(
    page.getByRole("heading", { name: "No encontrado" }),
  ).toBeVisible();
});
