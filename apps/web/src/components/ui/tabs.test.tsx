import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { Tabs } from "./tabs";

describe("tabs that an address can open", () => {
  beforeEach(() => window.history.replaceState(null, "", "/detections"));
  const ui = () => render(<Tabs label="x" testId="t" tabs={[{ id: "signals", label: "A", content: "first" }, { id: "coverage", label: "B", content: "second" }]} />);

  it("opens the first tab, and the one that the address names", () => {
    const first = ui();
    expect(screen.getByRole("tab", { selected: true })).toHaveTextContent("A");
    first.unmount();
    window.history.replaceState(null, "", "/detections#coverage");
    ui();
    expect(screen.getByRole("tab", { selected: true })).toHaveTextContent("B");
  });

  it("ignores an unknown name, and works with the keyboard", () => {
    window.history.replaceState(null, "", "/detections#elsewhere");
    ui();
    const tab = screen.getByRole("tab", { selected: true });
    expect(tab).toHaveTextContent("A");
    fireEvent.keyDown(tab, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { selected: true })).toHaveTextContent("B");
  });
});
