import { expect, test, type Page } from "@playwright/test";
import { resolve } from "node:path";

const reflections = [
  "I find it hard to explain individual contributions clearly.",
  "I am least confident about testing and describing trade-offs.",
  "I completed a practice interview with the university.",
  "I want to practise project explanations, teamwork and STAR.",
  "I want to explain decisions with clear and honest examples.",
];
const example = "I implemented the booking API and tested overlapping reservations because two requests could pick the same room. First I reproduced the issue, then I discussed the trade-off with my team.";
const developingExample = "We built a booking app with a team. I worked on part of the API. The tests were tricky and we got it finished in time.";

async function profile(page: Page) {
  await page.goto("/?demo=1#dashboard");
  await page.getByRole("button", { name: "Set up your interview" }).click();
  await expect(page.getByRole("heading", { name: "Interview details" })).toBeVisible();
  await page.getByLabel("Your name").fill("Maya Coursework");
  await page.getByRole("button", { name: "Continue to documents" }).click();
}

async function answerInterview(page: Page, count: number, answer = example, refresh = false) {
  for (let index = 1; index <= count; index++) {
    await expect(page.getByText(`Question ${index} of ${count}`, { exact: true })).toBeVisible();
    await page.getByRole("textbox", { name: "Your answer" }).fill(answer);
    await page.getByRole("button", { name: "Submit answer" }).click();
    if (index < count) await expect(page.getByText(`Question ${index + 1} of ${count}`, { exact: true })).toBeVisible();
    if (index === 1 && refresh) {
      await page.reload();
      await expect(page.getByText(`Question 2 of ${count}`, { exact: true })).toBeVisible();
    }
  }
  await page.getByRole("button", { name: "Generate feedback" }).click();
}

async function navigate(page: Page, label: string) {
  if (await page.getByRole("button", { name: "Open navigation" }).isVisible()) {
    await page.getByRole("button", { name: "Open navigation" }).click();
  }
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("button", { name: label, exact: true }).click();
}

async function noOverflow(page: Page) {
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
}

async function capture(page: Page, path: string) {
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path, fullPage: true, animations: "disabled" });
}

test("a personal API key can be saved, replaced and removed from settings", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#profile");
  const settings = page.getByRole("region", { name: "AI provider" });
  const input = settings.getByLabel("API key", { exact: true });
  await expect(input).toHaveAttribute("type", "password");
  await input.fill("test-openai-key");
  await settings.getByRole("button", { name: "Save key" }).click();
  await expect(settings.getByRole("status")).toHaveText("OpenAI API key saved.");
  await page.reload();
  await expect(settings.getByText("OpenAI API key", { exact: true })).toBeVisible();
  await expect(input).toHaveValue("");
  await settings.getByRole("combobox", { name: "Provider", exact: true }).selectOption("anthropic");
  await input.fill("test-claude-key");
  await settings.getByRole("button", { name: "Replace key" }).click();
  await expect(settings.getByRole("status")).toHaveText("Claude API key saved.");
  await settings.getByRole("button", { name: "Remove key" }).click();
  await expect(settings.getByRole("status")).toHaveText("API key removed.");
  await noOverflow(page);
});

test("dashboard reset requires confirmation and clears the saved workspace", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await profile(page);
  await page.getByRole("button", { name: "Review extracted profile" }).click();
  await page.getByRole("button", { name: "Confirm profile" }).click();
  await expect(page.getByRole("heading", { name: "Initial assessment" })).toBeVisible();
  await navigate(page, "Dashboard");

  const reset = page.getByRole("button", { name: "Reset workspace" });
  await expect(reset).toBeInViewport();
  await expect(page.getByRole("heading", { name: "Welcome, Maya" })).toBeVisible();
  await reset.click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(reset).toBeFocused();
  await expect(page.getByRole("heading", { name: "Welcome, Maya" })).toBeVisible();

  await reset.click();
  await page.getByRole("button", { name: "Confirm reset" }).click();
  await expect(page.getByRole("status")).toHaveText(/Workspace reset/);
  await expect(page.getByRole("button", { name: "Set up your interview" })).toBeVisible();
  await noOverflow(page);
  await page.reload();
  await expect(page.getByRole("button", { name: "Set up your interview" })).toBeVisible();
});

test("coursework learning loop persists after browser refresh", async ({ page }, info) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  page.on("response", response => { if (response.url().includes("/api/") && !response.ok()) errors.push(`${response.status()} ${response.url()}`); });

  await profile(page);
  await page.getByLabel("Upload CV", { exact: true }).setInputFiles(resolve("../demo/maya-patel-cv.txt"));
  await expect(page.getByText("maya-patel-cv.txt · Extracted")).toBeVisible();
  await page.getByRole("button", { name: "Review extracted profile" }).click();
  await expect(page.getByRole("heading", { name: "Review profile" })).toBeVisible();
  await page.getByRole("button", { name: "Add a profile detail" }).click();
  await page.getByRole("textbox", { name: /Profile detail \d+/ }).last().fill("I implemented the booking overlap tests.");
  await capture(page, info.outputPath("profile-review.png"));
  await page.getByRole("button", { name: "Confirm profile" }).click();
  await expect(page.getByRole("heading", { name: "Initial assessment", exact: true })).toBeVisible();

  for (let index = 0; index < reflections.length; index++) {
    await page.getByRole("textbox").fill(reflections[index]);
    await page.getByRole("button", { name: index === reflections.length - 1 ? "Save reflections" : "Next question" }).click();
  }
  await page.getByRole("button", { name: "Start diagnostic" }).click();
  await answerInterview(page, 4);
  await expect(page.getByRole("heading", { name: "Your diagnostic summary" })).toBeVisible();
  await page.getByText("Disagree with an interpretation?").click();
  await page.getByRole("button", { name: "Challenge this interpretation" }).first().click();
  await page.getByRole("textbox", { name: "What should we take into account?" }).fill("This excerpt describes a shared decision.");
  await page.getByRole("button", { name: "Save correction" }).click();
  await expect(page.getByRole("button", { name: "Save correction" })).toHaveCount(0);
  await capture(page, info.outputPath("diagnostic.png"));

  await page.getByRole("button", { name: "Generate preparation plan" }).click();
  await expect(page.getByRole("heading", { name: "Preparation plan" })).toBeVisible();
  const why = page.getByText("Why this task?", { exact: true }).first();
  await why.click();
  await expect(page.getByText("Done when", { exact: true }).first()).toBeVisible();
  await page.getByRole("textbox", { name: "Ask about your plan" }).fill("Why am I practising teamwork?");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByText(/Open “Why this task\?”/)).toBeVisible();
  await page.getByLabel("Add a topic").selectOption("algorithms");
  await page.getByRole("button", { name: "Preview topic change" }).click();
  await expect(page.getByText("Prioritise Algorithms.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Remove topic Algorithms" })).toHaveCount(0);
  await page.getByRole("button", { name: "Approve changes" }).click();
  await expect(page.getByRole("button", { name: "Remove topic Algorithms" })).toBeVisible();
  await capture(page, info.outputPath("preparation-plan.png"));
  await noOverflow(page);

  await navigate(page, "Dashboard");
  await page.getByRole("checkbox", { name: /^Mark .* complete$/ }).first().click();
  await expect(page.getByRole("progressbar", { name: "Overall plan progress" })).toHaveAttribute("value", "1");
  await capture(page, info.outputPath("dashboard-desktop.png"));

  await navigate(page, "Practice interviews");
  await capture(page, info.outputPath("practice.png"));
  await page.getByRole("button", { name: "Start interview", exact: true }).click();
  await expect(page.getByText("Question 1 of 8")).toBeVisible();
  await capture(page, info.outputPath("interview.png"));
  await answerInterview(page, 8, developingExample, true);
  await expect(page.getByRole("heading", { name: "Interview feedback" })).toBeVisible();
  await expect(page.getByText("Practice benchmark", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Interview-based adaptation" })).toBeVisible();
  await page.getByRole("button", { name: "Approve changes" }).click();
  await expect(page.getByRole("heading", { name: "Interview-based adaptation" })).toHaveCount(0);
  await capture(page, info.outputPath("feedback.png"));
  await navigate(page, "Progress");
  await expect(page.getByRole("heading", { name: "Your progress" })).toBeVisible();
  await capture(page, info.outputPath("progress.png"));
  await navigate(page, "Interview history");
  await expect(page.getByRole("heading", { name: "Full tailored mock interview" })).toBeVisible();
  await capture(page, info.outputPath("history.png"));
  await navigate(page, "Dashboard");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Welcome, Maya" })).toBeVisible();
  await expect(page.getByRole("progressbar", { name: "Overall plan progress" })).toHaveAttribute("value", "1");
  for (const width of [1024, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await noOverflow(page);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await capture(page, info.outputPath("dashboard-mobile.png"));
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
  await navigate(page, "Preparation plan");
  await noOverflow(page);
  await capture(page, info.outputPath("plan-mobile.png"));
  await navigate(page, "Question bank");
  await page.getByLabel("Search questions").fill("binary search");
  await expect(page.getByRole("heading", { name: /Explain binary search/ })).toBeVisible();
  expect(errors).toEqual([]);
});

test("microphone recording fixture supports editable text and text fallback", async ({ page, context }) => {
  await context.grantPermissions(["microphone"]);
  await profile(page);
  await page.getByRole("button", { name: "Review extracted profile" }).click();
  await page.getByRole("button", { name: "Confirm profile" }).click();
  await expect(page.getByRole("heading", { name: "Initial assessment", exact: true })).toBeVisible();
  await navigate(page, "Practice interviews");
  await page.getByRole("radio", { name: "Voice" }).check();
  await page.getByRole("button", { name: "Start interview", exact: true }).click();
  let uploads = 0;
  await page.route("**/api/transcribe", async route => {
    expect(route.request().postDataBuffer()?.length).toBeGreaterThan(100);
    uploads++;
    if (uploads === 1) {
      await route.fulfill({ status: 422, json: { detail: "The fixture could not transcribe this recording." } });
      return;
    }
    await route.fulfill({ json: { text: "I built the fixture.", receipt: "fixture", speech: {
      duration_seconds: 2, word_count: 4, words_per_minute: 120, filler_count: 0, fillers_per_minute: 0, pauses: [],
    } } });
  });
  await page.route("**/turn", async route => {
    const body = route.request().postDataJSON();
    expect(body.answer).toBe("I edited the reviewed transcript.");
    expect(body.speech_receipt).toBe("fixture");
    delete body.speech;
    delete body.speech_receipt;
    await route.continue({ postData: JSON.stringify(body) });
  });
  await page.getByRole("button", { name: "Record", exact: true }).click();
  await page.getByRole("button", { name: /Stop recording.*00:01/ }).click();
  await expect(page.getByRole("alert")).toContainText("could not transcribe");
  await page.getByRole("button", { name: "Text", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "Your answer" })).toBeVisible();
  await page.getByRole("button", { name: "Voice", exact: true }).click();
  await page.getByRole("button", { name: "Record", exact: true }).click();
  await page.getByRole("button", { name: /Stop recording.*00:01/ }).click();
  const transcript = page.getByRole("textbox", { name: "Review and edit your transcript" });
  await expect(transcript).toHaveValue("I built the fixture.");
  await transcript.fill("I edited the reviewed transcript.");
  await page.getByRole("button", { name: "Submit answer" }).click();
  await page.getByText(/Earlier turns/).click();
  await expect(page.getByText("I edited the reviewed transcript.", { exact: false })).toBeVisible();
});

test("an unavailable workspace can retry", async ({ page }) => {
  await page.route("**/api/learning", route => route.abort());
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your workspace couldn’t open" })).toBeVisible();
  await page.unroute("**/api/learning");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: "Interview preparation" })).toBeVisible();
});
