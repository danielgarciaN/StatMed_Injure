import { expect, test } from "@playwright/test";

test("unavailable API shows a connection error without presenting fixture data", async ({ page }) => {
  test.skip(process.env.API_OFFLINE_TEST !== "1", "Run through scripts/smoke.py to stop the owned API");
  await page.goto("/team");
  await expect(page.locator("main [role=alert]")).toContainText("No se pudo conectar con la API");
  await expect(page.getByRole("link", { name: "P001", exact: true })).toHaveCount(0);
});
