// @vitest-environment jsdom
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import App from "./App";
beforeEach(() => {
  localStorage.clear();
  window.scrollTo = vi.fn();
  window.matchMedia = vi.fn().mockReturnValue({ matches: false });
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
  render(<App />);
});
afterEach(cleanup);
const click = (name: string | RegExp) => {
  const dialog = document.querySelector<HTMLElement>("dialog[open]");
  const scope = dialog ? within(dialog) : screen;
  fireEvent.click(scope.getByRole("button", { name }));
};
function openQwen() {
  const sidebar = screen.getByRole("complementary");
  fireEvent.click(within(sidebar).getByRole("button", { name: "Quick guide" }));
  click("Show Qwen comparison");
}
it("opens a regression and tries the same request in the Playground", () => {
  openQwen();
  click(/tc018/);
  expect(screen.getByRole("dialog")).toBeTruthy();
  click("Try in Playground");
  expect(
    (screen.getByLabelText("Support request") as HTMLTextAreaElement).value,
  ).toContain("credit");
  click("Quoted action");
  expect(screen.getAllByText("open_ticket").length).toBeGreaterThan(0);
});
it("filters evaluation cases and searches the dataset", () => {
  openQwen();
  click("View all");
  expect(screen.getByText("5 results")).toBeTruthy();
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "tc018" },
  });
  expect(screen.getByText("1 result")).toBeTruthy();
  click("Datasets");
  fireEvent.change(screen.getByLabelText("Dataset"), {
    target: { value: "training" },
  });
  expect(screen.getByText("120 results")).toBeTruthy();
});
it("saves and removes a challenge comparison", () => {
  openQwen();
  click("Run evaluation");
  fireEvent.change(screen.getAllByLabelText("Test suite")[1], {
    target: { value: "challenge" },
  });
  click("Run & save");
  expect(
    screen.getByText("7 fixed · 1 lost correct · 2 new wrong writes"),
  ).toBeTruthy();
  cleanup();
  render(<App />);
  click("Experiments");
  click("Remove comparison");
  expect(
    screen.getByText("Save a comparison to revisit it here."),
  ).toBeTruthy();
});
it("switches theme and collapses the rail", () => {
  click("Switch theme");
  expect(document.documentElement.classList.contains("light")).toBe(true);
  click("Toggle sidebar");
  expect(document.querySelector(".mini")).toBeTruthy();
});

it("shows the recorded model by default and exposes the incorrect read", () => {
  expect(screen.getByText("36,657")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Test suite"), {target:{value:"challenge"}});
  expect(screen.getByText("16,350")).toBeTruthy();
  click("Evaluations");
  fireEvent.change(screen.getByRole("searchbox"), {target:{value:"negation-05"}});
  click(/negation-05/);
  const dialog = screen.getByRole("dialog").textContent;
  expect(dialog).toContain("Incorrect read");
  expect(dialog).toContain("get_address");
  expect(dialog).toContain("track_order");
});

it.each(["Evaluations", "Datasets"])("pluralizes zero, one and multiple results in %s", (page) => {
  click(page);
  const search = screen.getByRole("searchbox");
  for (const [query, label] of [["no-such-synthetic-case", "0 results"], ["tc013", "1 result"], ["", "72 results"]]) {
    fireEvent.change(search, { target: { value: query } });
    expect(screen.getByText(label)).toBeTruthy();
  }
});
