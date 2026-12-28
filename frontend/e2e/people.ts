import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, type Browser, type Page } from "@playwright/test";

export type Person = "student" | "organizer" | "evaluator" | "admin";
export const API = "http://localhost:8000/api/v1";

/** Every person gets an own browser window, like on an own computer. */
export async function logIn(browser: Browser, who: Person): Promise<Page> {
  const people = JSON.parse(readFileSync(join(import.meta.dirname, ".state", "people.json"), "utf8"));
  const page = await (await browser.newContext()).newPage();
  await page.goto("/login");
  await page.getByRole("textbox", { name: "Email" }).fill(people[who].email);
  await page.getByLabel("Password", { exact: true }).fill(people[who].password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).not.toHaveURL(/login/);
  return page;
}

/** The login of this browser window, for a direct question to the API. */
export const loginToken = (page: Page) => page.evaluate(() => sessionStorage.getItem("dual-lens-token"));

export async function apiStatus(page: Page, path: string, token?: string | null): Promise<number> {
  const response = await page.request.get(API + path, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  return response.status();
}
