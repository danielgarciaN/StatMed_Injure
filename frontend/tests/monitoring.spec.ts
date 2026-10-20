import catalog from "../mocks/catalog.json";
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
  await expect(page.locator("tbody tr")).toHaveCount(6);
  await page.getByRole("link", { name: "Álex Bruma", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Álex Bruma", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Evolución temporal" }),
  ).toBeVisible();
  await expect(page.getByText("No hay lesiones registradas.")).toBeVisible();
  await page.getByLabel("Variable", { exact: true }).selectOption("fatigue");
  await expect(page.locator(".chart-summary")).toContainText("Escala demo 1–5");
  await page.getByRole("button", { name: "7 días", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "7 días", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page
    .getByLabel("Variable", { exact: true })
    .selectOption("wellness_score");
  await expect(page.getByText("No hay registros de bienestar.")).toBeVisible();
  await page
    .getByLabel("Variable", { exact: true })
    .selectOption("session_rpe");
  await page.getByLabel("Tipo de evento").selectOption("session");
  await page.locator(".event-timeline button").first().click();
  await expect(page.locator(".event-timeline button").first()).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page
    .getByRole("navigation")
    .getByRole("link", { name: "Alertas", exact: true })
    .click();
  expect(await page.locator("tbody tr").count()).toBeGreaterThan(0);
  expect(errors).toEqual([]);
});

test("roster search, filters, sorting and empty state work together", async ({
  page,
}) => {
  await page.goto("/players");
  await page
    .getByRole("searchbox", { name: "Buscar jugador", exact: true })
    .fill("Álex Bruma");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page
    .getByRole("searchbox", { name: "Buscar jugador", exact: true })
    .fill("no existe");
  await expect(
    page.getByText("Ningún jugador coincide con los filtros."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(6);
  await page.getByLabel("Posición", { exact: true }).selectOption("POR");
  await expect(page.locator("tbody tr")).toHaveCount(2);
  await expect(page.locator("tbody tr td:nth-child(2)")).toHaveText([
    "POR",
    "POR",
  ]);
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  await page
    .getByRole("group", { name: "Estado de jugadores" })
    .getByRole("button", { name: /^Alta/ })
    .click();
  await expect(
    page.getByText("Ningún jugador coincide con los filtros."),
  ).toBeVisible();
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
  await expect(
    page.getByText("No existen alertas para estos filtros."),
  ).toBeVisible();
  await page.getByLabel("Estado de alerta").selectOption("reviewed");
  await expect(
    page.getByText("No existen alertas para estos filtros."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Limpiar filtros" }).click();
  expect(await page.locator("tbody tr").count()).toBeGreaterThan(0);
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
    .filter({ hasText: "Biel Olmeda" })
    .getAttribute("value");
  await page.getByLabel("Jugador", { exact: true }).selectOption(secondId!);
  await page.getByRole("button", { name: "Analizar jugador" }).click();
  await expect(
    page.getByRole("heading", { name: "Biel Olmeda", exact: true }),
  ).toBeVisible();
  await expect(page).toHaveURL(new RegExp("player=" + secondId));
  const sections = page.getByRole("navigation", {
    name: "Secciones del análisis",
  });
  await expect(sections.getByRole("button")).toHaveCount(0);
  for (const title of [
    "Carga y exposición",
    "Bienestar y recuperación",
    "Rendimiento físico",
    "Estado y disponibilidad",
    "Evolución y acontecimientos",
    "Histórico de lesiones",
    "No disponible",
  ]) {
    await expect(
      page.getByRole("heading", { name: title, exact: true }),
    ).toBeVisible();
  }
  await sections.getByRole("link", { name: "Carga", exact: true }).click();
  await page
    .getByRole("group", { name: "Variable de Exposición", exact: true })
    .getByRole("button", { name: "Distancia", exact: true })
    .click();
  await page.getByRole("button", { name: "3 meses", exact: true }).click();
  const exposure = page.locator(".analytic-chart").filter({
    has: page.getByRole("heading", { name: "Exposición", exact: true }),
  });
  await exposure.getByText("Ver datos del gráfico", { exact: true }).click();
  await expect(
    page.getByRole("table", { name: "Datos de Distancia", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("No hay tests físicos registrados."),
  ).toBeVisible();
  await page
    .getByLabel("Tipo de evento", { exact: true })
    .selectOption("match");
  await expect(
    page.getByText("No hay eventos registrados en este periodo."),
  ).toBeVisible();
  await page.getByLabel("Tipo de evento", { exact: true }).selectOption("all");
  await page.locator(".event-timeline button").first().click();
  await expect(page.locator(".event-detail")).toBeVisible();
  await expect(page.locator("#load")).toBeVisible();
  await expect(page.locator("#model")).not.toContainText("78%");
});

test("desktop layouts preserve content at 1440, 1366, 1280 and 1024", async ({
  page,
}) => {
  test.setTimeout(90_000);
  await mkdir(screenshots, { recursive: true });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  for (const width of [1440, 1366, 1280, 1024]) {
    await page.setViewportSize({ width, height: 1000 });
    for (const route of [
      "/dashboard",
      "/players",
      "/players/" + playerId,
      "/alerts",
      "/analysis",
    ]) {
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
        animations: "disabled",
        path: path.join(
          screenshots,
          (route.includes(playerId) ? "profile" : route.slice(1)) +
            "-" +
            width +
            ".png",
        ),
        fullPage: true,
      });
      await expect(
        page.locator("header").getByLabel("Plantilla actual"),
      ).toBeVisible();
      await expect(page.locator(".sidebar select")).toHaveCount(0);
      await expect(page.locator(".sidebar .nav-link")).toHaveCount(4);
      if (route === "/analysis") {
        for (const id of [
          "load",
          "wellness",
          "performance",
          "availability",
          "timeline",
          "model",
        ]) {
          await page.locator("#" + id).screenshot({
            animations: "disabled",
            path: path.join(screenshots, `analysis-${id}-${width}.png`),
          });
        }
      }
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
      animations: "disabled",
      path: path.join(screenshots, route.slice(1) + "-1440.png"),
      fullPage: true,
    });
  }
  expect(errors).toEqual([]);
});

test("visual feedback, chart detail and reduced motion remain accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/analysis");
  const chart = page.locator(".chart-canvas").first();
  await expect(chart).toHaveCSS("height", "380px");
  await expect(page.locator(".nav-link.active")).toHaveCSS(
    "background-color",
    "rgb(1, 124, 191)",
  );
  const nav = page.locator(".nav-link").first();
  await nav.hover();
  await expect(nav).toHaveCSS("transform", "matrix(1, 0, 0, 1, 3, 0)");
  const button = page.getByRole("button", { name: "Analizar jugador" });
  await button.hover();
  await expect(button).toHaveCSS("transform", "matrix(1, 0, 0, 1, 0, -1)");
  await button.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  await expect(button).toHaveCSS("outline-style", "solid");
  await page.getByRole("button", { name: "7 días", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "7 días", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await chart.locator(".recharts-line-dots circle").nth(2).hover();
  await expect(page.locator(".chart-tooltip").first()).toContainText(
    "Valor actual",
  );
  await expect(page.locator(".chart-tooltip").first()).toContainText(
    "Valor habitual",
  );
  await expect(page.locator(".chart-tooltip").first()).toContainText(
    "Diferencia",
  );
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(chart).toHaveCSS("animation-name", "none");
  await expect(button).toHaveCSS("transition-duration", "0s");
});

test("all squads persist and isolate all 25 fictional players", async ({
  page,
}) => {
  test.setTimeout(180_000);
  await page.goto("/players");
  let visited = 0;
  for (const team of ["demo-a", "demo-b", "demo-first", "demo-reserve"]) {
    await page.getByLabel("Plantilla actual").selectOption(team);
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.goto("/players");
    const players = Object.values(catalog.players).filter(
      (p) => p.team === team,
    );
    await expect(page.locator("tbody tr")).toHaveCount(players.length);
    await page.reload();
    await expect(page.getByLabel("Plantilla actual")).toHaveValue(team);
    for (const player of players) {
      await page.goto("/players/" + player.id);
      await expect(
        page.getByRole("heading", { name: player.name, exact: true }),
      ).toBeVisible();
      await expect(page.locator("main [role=alert]")).toHaveCount(0);
      visited++;
    }
    await page.goto("/analysis");
    await expect(
      page.getByLabel("Jugador", { exact: true }).locator("option"),
    ).toHaveCount(players.length);
    await page.goto("/alerts");
    const names = await page
      .locator("tbody tr > td:first-child a")
      .allTextContents();
    expect(names.every((name) => players.some((p) => p.name === name))).toBe(
      true,
    );
  }
  expect(visited).toBe(25);
  await page.goto("/players/" + playerId);
  await expect(
    page.getByRole("heading", { name: "No encontrado" }),
  ).toBeVisible();
  await page.getByLabel("Plantilla actual").selectOption("demo-cadet");
  await page.goto("/analysis");
  await expect(
    page.getByText("Añade jugadores para consultar su evolución."),
  ).toBeVisible();
  await page.getByLabel("Plantilla actual").selectOption("demo-a");
  await page.goto("/players/" + playerId);
  await expect(
    page.getByRole("heading", { name: "Álex Bruma", exact: true }),
  ).toBeVisible();
});

test("periods change daily coverage, long charts aggregate, extras stay scoped", async ({
  page,
}) => {
  test.setTimeout(90_000);
  await page.goto("/analysis");
  const chart = page.locator("#load .time-series").first();
  for (const [label, count] of [
    ["7 días", 7],
    ["28 días", 28],
    ["3 meses", 90],
    ["Temporada", 106],
  ] as const) {
    await page.getByRole("button", { name: label, exact: true }).click();
    await chart.locator("details").evaluate((el) => {
      (el as HTMLDetailsElement).open = true;
    });
    await expect(chart.locator("tbody tr")).toHaveCount(count);
    if (count > 60)
      await expect(chart.getByText(/Vista semanal/)).toBeVisible();
  }
  await page.getByLabel("Plantilla actual").selectOption("demo-b");
  await page.goto("/analysis?player=" + catalog.players.P007.id);
  await expect(page.locator(".rtp-plan [aria-current=step]")).toHaveText(
    "Readaptación",
  );
  await page.getByLabel("Plantilla actual").selectOption("demo-reserve");
  await page.goto("/analysis?player=" + catalog.players.P020.id);
  await page.getByRole("button", { name: "3 meses", exact: true }).click();
  await expect(page.locator("#performance")).toContainText("Dinamometría");
  await expect(page.locator("#performance .chart-canvas")).toHaveCount(3);
  await expect(page.locator("#model")).toContainText("No disponible");
  const text = await page.locator("main").innerText();
  expect(text).not.toMatch(
    /z-score|Baseline|SHAP|DEVELOPMENT|backtesting|Rolling mean/i,
  );
});

test("mobile layout and unknown player", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/players");
  await expect(
    page.getByRole("link", { name: "Ferran Cendra", exact: true }),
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
