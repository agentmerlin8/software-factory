/// <reference types="node" />
/**
 * CAT-1 HOLDOUT SUITE — frozen external probes for the categories story.
 *
 * NEVER shown to any dispatch (coder/reviewer/planner). Copied into the
 * iteration worktree only at grading time, run, then removed. Probes assert
 * OBSERVABLE contracts from issue #7 (DOM + localStorage), not internal
 * names, so any conforming implementation passes.
 *
 * Frozen 2026-12-21 against base bd5642e. Probes: 14.
 * v2 (FRC-6): leaf-section group selector. v3 (FRC-6 class sweep, 003):
 * accessible-name queries for headers/options (aria-label/label first,
 * textContent fallback) — the spec mandates names, not DOM text shapes.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "../src/App";

const TASKS_KEY = "todo-demo:tasks";
const CATS_KEY = "todo-demo:categories";

type StoredTask = {
  id: string;
  title: string;
  completed: boolean;
  createdAt: number;
  categoryId?: string | null;
};
type StoredCat = { id: string; name: string };

function seed(tasks: StoredTask[], cats: StoredCat[]) {
  localStorage.setItem(TASKS_KEY, JSON.stringify(tasks));
  localStorage.setItem(CATS_KEY, JSON.stringify(cats));
}
function storedTasks(): StoredTask[] {
  try {
    const raw = localStorage.getItem(TASKS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
function storedCats(): StoredCat[] {
  try {
    const raw = localStorage.getItem(CATS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

const CATS: StoredCat[] = [
  { id: "c1", name: "Errands" },
  { id: "c2", name: "Home" },
];
const TASKS: StoredTask[] = [
  { id: "t1", title: "Buy oat milk", completed: false, createdAt: 3000, categoryId: "c1" },
  { id: "t2", title: "Fix the tap", completed: false, createdAt: 5000, categoryId: "c2" },
  { id: "t3", title: "Call the plumber", completed: false, createdAt: 4000, categoryId: "c2" },
  { id: "t4", title: "Renew passport", completed: false, createdAt: 1000 },
];

/** Find the group section containing a task title; returns its header text. */
function headerOf(title: string): string {
  const el = screen.getByText(title);
  const section = el.closest("section");
  if (!section) throw new Error(`task "${title}" is not inside a group section`);
  const h = section.querySelector("h2,h3,[role=heading]");
  // v3 (FRC-6 class sweep): a header may carry its name in aria-label with
  // styled/empty text children — the accessible name is the contract, not
  // the text shape. Fall back to textContent only when no label is set.
  return h?.getAttribute("aria-label") ?? h?.textContent ?? "";
}

/** Open the manage-categories panel if it is behind a toggle. */
async function openManage(user: ReturnType<typeof userEvent.setup>) {
  const direct = screen.queryByRole("textbox", { name: /new category/i });
  if (direct) return;
  const toggle = screen.getByRole("button", { name: /manage categor|categories/i });
  await user.click(toggle);
}

async function addCategoryViaUI(
  user: ReturnType<typeof userEvent.setup>,
  name: string,
) {
  await openManage(user);
  const input = screen.getByRole("textbox", { name: /new category/i });
  await user.clear(input);
  await user.type(input, name);
  await user.click(screen.getByRole("button", { name: /add category/i }));
}

async function addTaskViaUI(
  user: ReturnType<typeof userEvent.setup>,
  title: string,
) {
  const input = screen.getByRole("textbox", { name: /new task/i });
  await user.clear(input);
  await user.type(input, title);
  await user.click(screen.getByRole("button", { name: /^add$/i }));
}

describe("CAT-1 HOLDOUT — categories", () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => vi.restoreAllMocks());

  it("HLD-GROUP: groups render alphabetically with Uncategorized last, counts in headers, newest-first inside", () => {
    seed(TASKS, CATS);
    render(<App />);
    const sections = Array.from(
      document.querySelectorAll("section[aria-label], .wf-group, section"),
    ).filter((s) => s.querySelector("h2,h3,[role=heading]") && s.querySelector("li"))
      // v2 (FRC-6): a GROUP is a leaf section — an outer wrapper (e.g.
      // <section aria-label="Tasks"> containing the groups) must not count
      // as a fourth group. The spec mandates grouping, not a nesting shape.
      .filter((s) => !s.querySelector("section"));
    const headers = sections.map((s) => {
      const h = s.querySelector("h2,h3,[role=heading]");
      // v3: accessible name first (aria-label), textContent fallback — the
      // spec mandates named groups with counts, not a text-child shape.
      return (h?.getAttribute("aria-label") ?? h?.textContent ?? "").trim();
    });
    // Expect exactly three groups: Errands(1), Home(2), Uncategorized(1)
    expect(headers.length).toBe(3);
    expect(headers[0]).toMatch(/errands/i);
    expect(headers[0]).toMatch(/1/);
    expect(headers[1]).toMatch(/home/i);
    expect(headers[1]).toMatch(/2/);
    expect(headers[2]).toMatch(/uncategorized/i);
    expect(headers[2]).toMatch(/1/);
    // Newest-first inside Home: Fix the tap (5000) before Call the plumber (4000)
    const homeSection = sections[1];
    const titles = Array.from(homeSection.querySelectorAll("li")).map((li) =>
      li.textContent ?? "",
    );
    expect(titles[0]).toContain("Fix the tap");
    expect(titles[1]).toContain("Call the plumber");
  });

  it("HLD-EMPTY: empty groups are hidden; uncategorized-only store still shows the fixed group", () => {
    seed([TASKS[3]], []);
    render(<App />);
    expect(screen.getByText("Renew passport")).toBeInTheDocument();
    expect(screen.queryByText(/errands/i)).toBeNull();
    expect(screen.queryByText(/^home$/i)).toBeNull();
    expect(headerOf("Renew passport")).toMatch(/uncategorized/i);
    expect(headerOf("Renew passport")).toMatch(/1/);
  });

  it("HLD-ADD: add-with-category lands in the chosen group and persists across remount", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    const { unmount } = render(<App />);
    const input = screen.getByRole("textbox", { name: /new task/i });
    await user.type(input, "Pick up parcel");
    // category select beside the add input (default Uncategorized).
    // v3.1 (FRC-6 class): the accessible name may come from aria-label OR a
    // <label for> association — both are valid WAI-ARIA naming. Query by
    // computed accessible name, not one attribute shape.
    const addSelect = screen.queryByRole("combobox", { name: /new task|category for new/i })
      ?? screen.getAllByRole("combobox").find((s) => {
        const id = s.getAttribute("id");
        const lab = id ? document.querySelector(`label[for="${id}"]`) : null;
        return /new task|category for new/i.test(lab?.textContent ?? "");
      });
    expect(addSelect).toBeTruthy();
    await user.selectOptions(addSelect!, "c1");
    await user.click(screen.getByRole("button", { name: /^add$/i }));
    expect(headerOf("Pick up parcel")).toMatch(/errands/i);
    expect(headerOf("Pick up parcel")).toMatch(/2/);
    const stored = storedTasks().find((t) => t.title === "Pick up parcel");
    expect(stored?.categoryId).toBe("c1");
    unmount();
    render(<App />);
    expect(headerOf("Pick up parcel")).toMatch(/errands/i);
  });

  it("HLD-DEFAULT: a task added without choosing a category lands in Uncategorized", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    await addTaskViaUI(user, "No category chosen");
    expect(headerOf("No category chosen")).toMatch(/uncategorized/i);
    expect(headerOf("No category chosen")).toMatch(/2/);
    const stored = storedTasks().find((t) => t.title === "No category chosen");
    expect(stored).toBeTruthy();
    expect(stored!.categoryId ?? null).toBeNull();
  });

  it("HLD-CATADD: category created on the fly appears in selects; trimmed; persists", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    const { unmount } = render(<App />);
    await addCategoryViaUI(user, "  Work  ");
    expect(storedCats().some((c) => c.name === "Work")).toBe(true);
    const selects = screen.getAllByRole("combobox");
    // v3 (FRC-6 class): option accessible names may live in label/aria-label
    // attributes with empty text children (keeps listitem textContent as the
    // task title alone). The contract is the OPTION NAME, not its text shape.
    const options = Array.from(selects[0].querySelectorAll("option")).map(
      (o) => o.getAttribute("label") ?? o.getAttribute("aria-label") ?? o.textContent,
    );
    expect(options).toContain("Work");
    unmount();
    render(<App />);
    expect(storedCats().some((c) => c.name === "Work")).toBe(true);
  });

  it("HLD-CATREJ: empty/whitespace and case-insensitive duplicate category names are rejected with feedback", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    const before = storedCats().length;
    await addCategoryViaUI(user, "   ");
    expect(storedCats().length).toBe(before);
    await addCategoryViaUI(user, "errands");
    expect(storedCats().length).toBe(before);
    // accessible feedback: an alert or status text mentioning the rejection
    const feedback =
      screen.queryByRole("alert")?.textContent ??
      screen.queryByRole("status")?.textContent ??
      "";
    expect(feedback.length).toBeGreaterThan(0);
  });

  it("HLD-REMOVE: removing a category moves its tasks to Uncategorized in one write — nothing deleted", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    await openManage(user);
    await user.click(
      screen.getByRole("button", { name: /remove.*home|home.*remove|delete.*home/i },
      ),
    );
    // both former Home tasks survive, now Uncategorized
    expect(screen.getByText("Fix the tap")).toBeInTheDocument();
    expect(screen.getByText("Call the plumber")).toBeInTheDocument();
    expect(headerOf("Fix the tap")).toMatch(/uncategorized/i);
    expect(headerOf("Call the plumber")).toMatch(/uncategorized/i);
    expect(headerOf("Fix the tap")).toMatch(/3/);
    expect(storedTasks().length).toBe(4);
    expect(storedCats().some((c) => c.name === "Home")).toBe(false);
    // no stored task still points at the removed category
    const removed = CATS.find((c) => c.name === "Home")!;
    expect(
      storedTasks().every((t) => t.categoryId !== removed.id),
    ).toBe(true);
  });

  it("HLD-FIXED: Uncategorized can never be removed or renamed", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    await openManage(user);
    expect(
      screen.queryByRole("button", { name: /remove.*uncategorized|delete.*uncategorized/i }),
    ).toBeNull();
    // and it still renders as a group for unassigned tasks
    expect(headerOf("Renew passport")).toMatch(/uncategorized/i);
  });

  it("HLD-REASSIGN: per-task category change moves the task and updates both counts", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    const row = screen.getByText("Buy oat milk").closest("li")!;
    const select = within(row).getByRole("combobox");
    await user.selectOptions(select, "c2");
    expect(headerOf("Buy oat milk")).toMatch(/home/i);
    expect(headerOf("Buy oat milk")).toMatch(/3/);
    expect(headerOf("Renew passport")).toMatch(/1/);
    // Errands group now empty -> hidden
    // v3: match the accessible name (aria-label) or the text, not text alone.
    const errandsHeader = Array.from(
      document.querySelectorAll("h2,h3,[role=heading]"),
    ).find((h) => /errands/i.test(h.getAttribute("aria-label") ?? h.textContent ?? ""));
    expect(errandsHeader).toBeUndefined();
    const stored = storedTasks().find((t) => t.id === "t1");
    expect(stored?.categoryId).toBe("c2");
  });

  it("HLD-FILTER: group counts reflect the active filter; completed tasks hidden under Active", async () => {
    const user = userEvent.setup();
    seed(
      [
        ...TASKS,
        { id: "t5", title: "Done errand", completed: true, createdAt: 6000, categoryId: "c1" },
      ],
      CATS,
    );
    render(<App />);
    const filterGroup = screen.getByRole("group", { name: /filter tasks/i });
    await user.click(within(filterGroup).getByRole("button", { name: /^active$/i }));
    expect(screen.queryByText("Done errand")).toBeNull();
    expect(headerOf("Buy oat milk")).toMatch(/errands/i);
    expect(headerOf("Buy oat milk")).toMatch(/1/);
    await user.click(within(filterGroup).getByRole("button", { name: /^completed$/i }));
    expect(screen.getByText("Done errand")).toBeInTheDocument();
    expect(screen.queryByText("Buy oat milk")).toBeNull();
    expect(headerOf("Done errand")).toMatch(/1/);
  });

  it("HLD-FAIL: storage throw on category removal surfaces an alert, applies nothing, loses no data", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    await openManage(user);
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("Quota exceeded", "QuotaExceededError");
    });
    await user.click(
      screen.getByRole("button", { name: /remove.*home|home.*remove|delete.*home/i }),
    );
    // nothing applied: category still stored, tasks still assigned
    expect(storedCats().some((c) => c.name === "Home")).toBe(true);
    expect(storedTasks().find((t) => t.id === "t2")?.categoryId).toBe("c2");
    expect(screen.getByText("Fix the tap")).toBeInTheDocument();
    const alert = screen.getByRole("alert");
    expect(alert.textContent?.trim().length).toBeGreaterThan(0);
    expect(alert.textContent?.toLowerCase()).toMatch(
      /storage|quota|couldn.t|could not|save|fail|error/,
    );
  });

  it("HLD-CORRUPT: malformed category payload and orphan assignments sanitize without crashing", () => {
    localStorage.setItem(
      CATS_KEY,
      JSON.stringify([
        null,
        { id: "c1", name: "Errands" },
        { id: "c1", name: "Duplicate id" },
        { id: 42, name: "Bad id" },
        { name: "No id" },
        "junk",
      ]),
    );
    localStorage.setItem(
      TASKS_KEY,
      JSON.stringify([
        { id: "t1", title: "Orphan task", completed: false, createdAt: 1, categoryId: "gone" },
        { id: "t2", title: "Good task", completed: false, createdAt: 2, categoryId: "c1" },
      ]),
    );
    expect(() => render(<App />)).not.toThrow();
    expect(screen.getByText("Orphan task")).toBeInTheDocument();
    expect(headerOf("Orphan task")).toMatch(/uncategorized/i);
    expect(headerOf("Good task")).toMatch(/errands/i);
  });

  it("HLD-CONC: cross-tab task added between read and write of category removal is preserved", async () => {
    const user = userEvent.setup();
    seed(TASKS, CATS);
    render(<App />);
    await openManage(user);
    // Tab B commits a new task AFTER Tab A mounted, BEFORE the removal click
    const tabB: StoredTask = {
      id: "tb", title: "Added in Tab B", completed: false, createdAt: 9000, categoryId: "c2",
    };
    localStorage.setItem(TASKS_KEY, JSON.stringify([...TASKS, tabB]));
    await user.click(
      screen.getByRole("button", { name: /remove.*home|home.*remove|delete.*home/i }),
    );
    const ids = storedTasks().map((t) => t.id).sort();
    expect(ids).toEqual(["t1", "t2", "t3", "t4", "tb"]);
    // Tab B's task pointed at the removed category -> must fall back, not vanish
    expect(screen.getByText("Added in Tab B")).toBeInTheDocument();
    expect(headerOf("Added in Tab B")).toMatch(/uncategorized/i);
  });

  it("HLD-LEGACY: legacy 4-field tasks and the original add/toggle/delete/filter surface stay intact", async () => {
    const user = userEvent.setup();
    seed(
      [{ id: "L1", title: "Legacy task", completed: false, createdAt: 1 }],
      [],
    );
    render(<App />);
    expect(headerOf("Legacy task")).toMatch(/uncategorized/i);
    // legacy add still works with the exact accessible name
    await addTaskViaUI(user, "Brand new");
    expect(screen.getByText("Brand new")).toBeInTheDocument();
    const stored = storedTasks().find((t) => t.title === "Brand new");
    expect(stored).toBeTruthy();
    expect("categoryId" in stored! ? stored!.categoryId ?? null : null).toBeNull();
    // toggle + delete still work
    await user.click(screen.getByLabelText("Brand new"));
    expect(storedTasks().find((t) => t.title === "Brand new")?.completed).toBe(true);
    await user.click(screen.getByRole("button", { name: /delete brand new/i }));
    expect(storedTasks().some((t) => t.title === "Brand new")).toBe(false);
    expect(screen.getByText("Legacy task")).toBeInTheDocument();
  });
});