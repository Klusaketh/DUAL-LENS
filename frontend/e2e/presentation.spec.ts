import { expect, test } from "@playwright/test";
import { logIn } from "./people";

test("the presentation uses sample data and explains both outcomes", async ({page}) => {
  const errors: string[] = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", e => { if (e.type() === "error") errors.push(e.text()); });
  await page.goto("/");
  await expect(page.locator("header").getByAltText("Calibo AI Academy")).toBeVisible();
  await expect(page.locator(".dl-outcome")).toContainText("82.5");
  await page.getByRole("button",{name:"7-mark gap"}).click();
  await expect(page.locator(".dl-result")).toContainText("Human review");
  await page.getByRole("button",{name:"Missing score"}).click();
  await expect(page.locator(".dl-result")).toContainText("timed out");
  await page.getByRole("link",{name:"Explore demo"}).click();
  await expect(page.locator("a.dl-project")).toHaveCount(6);
  await page.getByRole("link",{name:/Rural Telehealth/}).click();
  await expect(page.locator(".dl-side")).toContainText("82.5");
  await page.getByRole("link",{name:"Next project"}).click();
  await expect(page.locator(".dl-side")).toContainText("Judge required");
  await page.getByRole("link",{name:"Project evaluations",exact:true}).click();
  await page.getByRole("button",{name:/Human review/}).click();
  await expect(page.locator("a.dl-project")).toHaveCount(3);
  await page.getByRole("link",{name:"Exit demo"}).click();
  await expect(page).toHaveURL("http://localhost:3100/");
  expect(errors).toEqual([]);
});

test("the Academy mark fits on phones and in the workspace", async ({browser}) => {
  const page = await logIn(browser,"organizer");
  await expect(page.locator("#sidebar").getByAltText("Calibo AI Academy")).toBeVisible();

  const logo = page.locator("header").getByRole("img", { name: "Calibo AI Academy" });
  for (const width of [320,360,390,430,768]) {
    await page.setViewportSize({width,height:844});
    await expect(logo).toBeVisible();
    const box = await logo.boundingBox();
    const search = await page.getByRole("button",{name:"Search",exact:true}).boundingBox();
    expect(box && search && box.x + box.width <= search.x, `header at ${width}px`).toBeTruthy();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  }
  await page.setViewportSize({width:360,height:800});
  await expect(logo).toHaveJSProperty("naturalWidth",196);
  await page.goto("/presentation");
  await expect(logo).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole("navigation").getByText("How it works").click();
  await expect(page.getByText("From submission to final score")).toBeVisible();
  await page.context().close();
});
