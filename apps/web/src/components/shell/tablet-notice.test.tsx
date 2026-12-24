import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { tabletLabels } from "@/i18n/tablet";
import { isTabletAddress, TABLET_PORT } from "@/lib/tablet";

import { TabletNotice } from "./tablet-notice";

vi.mock("@/lib/tablet", async original => ({ ...(await original<typeof import("@/lib/tablet")>()), isTabletAddress: vi.fn(() => false) }));

describe("TabletNotice", () => {
  it("stays away on the PC", () => {
    render(<TabletNotice locale="tr" />);
    expect(screen.queryByTestId("tablet-notice")).toBeNull();
  });

  it.each(["tr", "en"] as const)("says on the tablet that it only shows (%s)", locale => {
    vi.mocked(isTabletAddress).mockReturnValue(true);
    render(<TabletNotice locale={locale} />);
    expect(screen.getByRole("note")).toHaveTextContent(tabletLabels[locale].noticeTitle);
    expect(screen.getByRole("note")).toHaveTextContent(tabletLabels[locale].noticeBody);
  });

  it("recognises only the bridge's own address", async () => {
    const real = (await vi.importActual<typeof import("@/lib/tablet")>("@/lib/tablet")).isTabletAddress;
    expect(real({ protocol: "https:", port: "47643" })).toBe(true);
    expect(real({ protocol: "http:", port: "47631" })).toBe(false);
    expect(real({ protocol: "https:", port: "" })).toBe(false);
    const bridge = readFileSync(path.resolve(process.cwd(), "../../deploy/professional-live/tablet_bridge.py"), "utf8");
    expect(bridge).toMatch(new RegExp(`^PORT = ${TABLET_PORT}$`, "m"));
  });
});
