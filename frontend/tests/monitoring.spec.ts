import { expect, test } from "@playwright/test";

test("staff navigates from team to player history and alerts", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto("/team");
  await expect(page.getByRole("heading", { name: "Plantilla" })).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(12);
  await page.getByRole("link", { name: "P001", exact: true }).click();
  await expect(page.getByRole("heading", { name: "P001" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Métricas por sesión" })).toBeVisible();
  await expect(page.getByText("No hay lesiones registradas.")).toBeVisible();
  await expect(page.getByText("Alerta sintética manual para probar estados de interfaz.")).toBeVisible();
  await page.getByRole("navigation").getByRole("link", { name: "Alertas" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  expect(errors).toEqual([]);
});

test("mobile layout and unknown player", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/players");
  await expect(page.getByRole("link", { name: "P012" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.goto("/players/00000000-0000-0000-0000-000000000000");
  await expect(page.getByRole("heading", { name: "No encontrado" })).toBeVisible();
});
