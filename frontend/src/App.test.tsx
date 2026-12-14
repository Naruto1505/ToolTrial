// @vitest-environment jsdom
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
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
const click = (name: string | RegExp) =>
  fireEvent.click(screen.getByRole("button", { name }));
it("opens a regression and tries the same request in the Playground", () => {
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
  click("View all");
  expect(screen.getByText("5 results")).toBeTruthy();
  fireEvent.change(screen.getByRole("searchbox"), {
    target: { value: "tc018" },
  });
  expect(screen.getByText("1 results")).toBeTruthy();
  click("Datasets");
  fireEvent.change(screen.getByLabelText("Dataset"), {
    target: { value: "training" },
  });
  expect(screen.getByText("120 results")).toBeTruthy();
});
it("saves and removes a challenge comparison", () => {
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
