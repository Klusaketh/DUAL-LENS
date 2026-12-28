import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { logIn } from "./people";

const EVENT = "Smart Solutions Challenge (demo data)";
const SCORES = ["17", "20.5", "16", "11.5", "8", "7.5"];

test("a hackathon from the evaluation to the certificate", async ({ browser }) => {
  test.setTimeout(150_000);
  const organizer = await logIn(browser, "organizer");
  organizer.setDefaultTimeout(12000);
  await organizer.getByRole("link", { name: EVENT }).first().click();
  await expect(organizer).toHaveURL(/\/organizer\/[0-9a-f-]{36}/);
  const event = new URL(organizer.url()).pathname.split("/")[2];

  await test.step("a student sees no result yet", async () => {
    const student = await logIn(browser, "student");
    await student.goto(`/student/${event}`);
    await expect(student.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(student.getByText(/83\.5/)).toHaveCount(0);
    await student.context().close();
  });

  await test.step("both evaluators work, and unclear projects go to a judge", async () => {
    await organizer.getByRole("button", { name: "Start evaluation" }).click();
    await expect(organizer.getByRole("heading", { name: "3 projects wait for a judge" })).toBeVisible({ timeout: 30_000 });
    const row = (project: string) => organizer.getByRole("row", { name: project });
    await expect(row("Smart Campus Energy Monitor")).toContainText("83.5"); // 82 and 85: the mean
    await expect(row("Crop Disease Scanner")).toContainText("above the limit"); // 78 and 85
    await expect(row("Flood Alert Mesh Network")).toContainText("Evaluator B did not answer");
    await expect(row("Campus Lost and Found AI")).toContainText("Evaluator A gave an invalid answer");
    await expect(organizer.getByRole("button", { name: "Release results" })).toHaveCount(0); // not before a judge decided
  });

  await test.step("the organizer reads what both evaluators received", async () => {
    await organizer.getByRole("link", { name: "Smart Campus Energy Monitor" }).first().click();
    const card = organizer.locator("section", { has: organizer.getByRole("heading", { name: "What both evaluators received" }) });
    await expect(card.getByRole("row", { name: "repo/.env.example" })).toContainText("1 password removed");
    await expect(card.getByRole("row", { name: "repo/docs/wiring.png" })).toContainText("OCR");
    const waiting = organizer.waitForEvent("download");
    await card.getByRole("button", { name: "submission.md" }).click();
    const text = readFileSync(await (await waiting).path(), "utf8");
    expect(text).toContain("# Backend Implementation");
    expect(text).toContain("MQTT_PASSWORD=[PASSWORD_REMOVED]");
    expect(text).not.toContain("Campus-Demo-2026");
    expect(text).not.toContain("Watt Watchers"); // the name of the team
    expect(text).toContain("These are claims, nobody has checked them:");

    const second = organizer.waitForEvent("download");
    await card.getByRole("button", { name: "processing_manifest.json" }).click();
    const manifest = JSON.parse(readFileSync(await (await second).path(), "utf8")) as { assets: { path: string; included: boolean; exclusion_reason: string | null }[] };
    const asset = (path: string) => manifest.assets.find((item) => item.path === path);
    expect(asset("repo/.env.example")).toMatchObject({ included: true, exclusion_reason: null });
    expect(asset("repo/docs/wiring.png")).toMatchObject({ included: false, exclusion_reason: expect.stringContaining("OCR") });
  });

  await test.step("two similar projects are compared side by side, and a note is kept", async () => {
    await organizer.goto(`/organizer/${event}?tab=insights`);
    await organizer.getByRole("link", { name: "Compare projects" }).click();
    await expect(organizer.getByRole("heading", { name: "1 pair is worth a look" })).toBeVisible();
    await expect(organizer.getByRole("cell", { name: "not compared" })).toHaveCount(2); // no slides and no README is not 0%
    await organizer.getByRole("link", { name: /Campus Lost and Found AI and Smart Campus Energy Monitor|Smart Campus Energy Monitor and Campus Lost and Found AI/ }).click();
    await expect(organizer.getByText("The same structure with other names")).toBeVisible();
    await organizer.getByLabel("No concern").check();
    await organizer.getByLabel("Note for the organizers").fill("Both used the same tutorial.");
    await organizer.getByRole("button", { name: "Save note" }).click();
    await expect(organizer.getByText(/No concern, by Demo Organizer/)).toBeVisible();
    await organizer.goto(`/organizer/${event}`);
  });

  await test.step("a single-event export and admin studies keep the official result", async () => {
    const admin = await logIn(browser, "admin");
    admin.setDefaultTimeout(12000);
    await admin.goto("/reports");
    await admin.getByText("Evaluator settings and prices").click();
    await admin.getByRole("combobox", {name:"Hackathon for model settings"}).selectOption(event, {timeout: 8000});
    await expect(admin.getByRole("button", {name: "Save models"})).toBeDisabled();
    await admin.goto("/submissions");
    await admin.getByPlaceholder("Search project or team").fill("Energy Monitor");
    await expect(admin.getByRole("link", {name:"Crop Disease Scanner"})).toHaveCount(0);
    await expect(admin.getByRole("heading", {name: /^1 of /})).toBeVisible();
    await admin.getByRole("checkbox", {name: "Select Smart Campus Energy Monitor"}).check();
    const download = admin.waitForEvent("download");
    await admin.getByRole("button", {name: "Export selected CSV"}).click();
    const csv = readFileSync(await (await download).path(), "utf8");
    expect(csv).toContain("Smart Campus Energy Monitor");
    expect(csv).not.toContain("Crop Disease Scanner");
    await admin.getByRole("link", {name: "Smart Campus Energy Monitor"}).click();
    await admin.getByText(/Consistency checks · 0/).click();
    await admin.getByRole("button", {name: "Run a scripted repeat"}).click();
    await expect(admin.getByText(/Consistency checks · 1/)).toBeVisible();
    await admin.context().close();
  });

  await test.step("the judge decides every open project", async () => {
    const judge = await logIn(browser, "evaluator");
    judge.setDefaultTimeout(12000);
    const decisions = judge.locator("a[href^='/reviews/']");
    await expect(decisions.first()).toBeVisible();
    const addresses = [...new Set(await decisions.evaluateAll((links) => links.map((link) => link.getAttribute("href")!)))];
    expect(addresses).toHaveLength(3);
    let checkedAdvisory = false;
    for (const address of addresses) {
      await judge.goto(address);
      const fields = judge.locator("form input[type=number]");
      await expect(fields).toHaveCount(SCORES.length);
      if (await judge.getByRole("heading", {name:"Crop Disease Scanner", exact:true}).count()) {
        await judge.getByRole("button", {name:"Show third opinion"}).click();
        await expect(judge.getByText(/Advisory total/)).toBeVisible();
        await expect(fields.first()).toHaveValue("");
        await judge.getByText(/Claim review ·/).click();
        await expect(judge.getByRole("blockquote").first()).toContainText("Farmers");
        checkedAdvisory = true;
      }
      await fields.first().fill("0.25");
      await expect(judge.getByText(/half-mark steps/)).toBeVisible();
      await judge.getByLabel(/Feedback for the team/).fill("Add sample counts alongside the test results.");
      for (const [index, score] of SCORES.entries()) await fields.nth(index).fill(score);
      await judge.getByLabel("Your reason", {exact:false}).fill("The report explains the tests on page two, so I followed the document itself.");
      await judge.locator("form input[type=checkbox]").check();
      await expect(judge.getByRole("button", { name: "Save final decision" })).toBeDisabled();
      await judge.getByLabel(/Type FINAL/).fill("FINAL");
      await judge.getByRole("button", { name: "Save final decision" }).click();
      await expect(judge.locator("form input[type=number]")).toHaveCount(0);
    }
    expect(checkedAdvisory).toBe(true);
    await judge.context().close();
  });

  await test.step("the organizer releases the results once", async () => {
    await organizer.reload();
    await organizer.getByRole("button", { name: "Release results" }).click();
    const modal = organizer.getByRole("dialog");
    await expect(modal.getByRole("button", { name: "Release results" })).toBeDisabled();
    await modal.getByRole("textbox").fill("RELEASE");
    await modal.getByRole("button", { name: "Release results" }).click();
    await expect(organizer.getByRole("button", { name: "Release results" })).toHaveCount(0);
  });

  await test.step("the student sees the result and gets a certificate that everybody can check", async () => {
    const student = await logIn(browser, "student");
    await student.goto(`/student/${event}`);
    await expect(student.getByText(/83\.5/).first()).toBeVisible();
    await student.getByRole("button", { name: "Get my certificate" }).click();
    await expect(student).toHaveURL(/\/certificates\//);
    const visitor = await (await browser.newContext()).newPage();
    await visitor.goto(student.url());
    await expect(visitor.getByRole("heading", { name: "Certificate of participation" })).toBeVisible();
    await expect(visitor.getByText(EVENT)).toBeVisible();
    await expect(visitor.getByText(/83\.5/)).toHaveCount(0); // the public page never shows a score
  });
});
