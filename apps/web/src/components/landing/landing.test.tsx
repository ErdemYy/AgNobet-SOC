import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { en } from "@/i18n/dictionaries/en";
import { tr } from "@/i18n/dictionaries/tr";

import { DetectorExplorer } from "./detector-explorer";
import { LandingHeader } from "./landing-header";
import { Preloader } from "./preloader";
import { PreviewTabs } from "./preview-tabs";
import { FaqSection, MlSection, TrustSection } from "./sections";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }),
}));
vi.mock("@/i18n/actions", () => ({ setLocale: vi.fn() }));
vi.mock("next/image", () => ({
  // eslint-disable-next-line @next/next/no-img-element
  default: (p: { src: string; alt: string; fill?: boolean }) => <img src={p.src} alt={p.alt} />,
}));

const header = (signedIn: boolean, dict = tr) => (
  <LandingHeader labels={dict.landing.nav} language={dict.language} locale="tr" signedIn={signedIn} />
);

describe("LandingHeader", () => {
  it("offers sign-in to anonymous visitors and the dashboard to signed-in ones", () => {
    const { rerender } = render(header(false));
    expect(screen.getByTestId("landing-signin")).toHaveAttribute("href", "/login");
    expect(screen.queryByTestId("landing-dashboard")).toBeNull();
    rerender(header(true));
    expect(screen.getByTestId("landing-dashboard")).toHaveAttribute("href", "/command-center");
    expect(screen.queryByTestId("landing-signin")).toBeNull();
  });

  it("links only to in-page sections that the landing renders", () => {
    render(header(false));
    const nav = screen.getAllByRole("navigation")[0]!;
    const hrefs = within(nav).getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["#platform", "#tespit", "#kanit", "#guven", "#baslangic"]);
  });

  it("mobile menu is a modal dialog: focus moves in, Escape closes and restores focus", () => {
    render(header(false));
    const open = screen.getByRole("button", { name: tr.landing.nav.openMenu });
    expect(open).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(open);
    const dialog = screen.getByRole("dialog", { name: tr.landing.nav.menuTitle });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(screen.getByRole("button", { name: tr.landing.nav.closeMenu })).toHaveFocus();
    expect(document.documentElement.style.overflow).toBe("hidden");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(open).toHaveFocus();
    expect(document.documentElement.style.overflow).toBe("");
  });

  it("traps Tab inside the open menu", () => {
    render(header(false));
    fireEvent.click(screen.getByRole("button", { name: tr.landing.nav.openMenu }));
    const dialog = screen.getByRole("dialog");
    const focusables = dialog.querySelectorAll<HTMLElement>("a[href], button:not([disabled])");
    const last = focusables[focusables.length - 1]!;
    last.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(focusables[0]).toHaveFocus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();
  });
});

describe("DetectorExplorer", () => {
  it("is a tablist with roving focus driven by arrow, Home and End keys", () => {
    render(<DetectorExplorer t={tr.landing.detection} />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(6);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(tabs[1]).toHaveAttribute("tabindex", "-1");
    fireEvent.keyDown(tabs[0]!, { key: "ArrowDown" });
    expect(tabs[1]).toHaveAttribute("aria-selected", "true");
    expect(tabs[1]).toHaveFocus();
    fireEvent.keyDown(tabs[1]!, { key: "End" });
    expect(tabs[5]).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(tabs[5]!, { key: "ArrowDown" });
    expect(tabs[0]).toHaveAttribute("aria-selected", "true"); // wraps
    fireEvent.keyDown(tabs[0]!, { key: "ArrowUp" });
    expect(tabs[5]).toHaveAttribute("aria-selected", "true");
  });

  it("shows every detector's real metadata and states it is an indicator", () => {
    render(<DetectorExplorer t={tr.landing.detection} />);
    const attack = ["T1046", "T1110", "T1071", "T1071.004", "T1568.002", "T1048"];
    screen.getAllByRole("tab").forEach((tab, i) => {
      fireEvent.click(tab);
      const panel = screen.getByRole("tabpanel");
      expect(panel).toHaveAttribute("aria-labelledby", tab.id);
      expect(within(panel).getByText(attack[i]!)).toBeInTheDocument();
      expect(panel).toHaveTextContent(tr.landing.detection.indicatorNote);
    });
  });
});

describe("Preloader", () => {
  it("renders nothing once the intro was seen", () => {
    const { container } = render(<Preloader show={false} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("is decorative: hidden from assistive tech and shows no percentage", () => {
    render(<Preloader show />);
    const pre = screen.getByTestId("preloader");
    expect(pre).toHaveAttribute("aria-hidden", "true");
    expect(pre.textContent).not.toMatch(/\d+\s*%/);
  });
});

describe("PreviewTabs", () => {
  it("switches real screenshots with an accessible name per module", () => {
    render(<PreviewTabs t={tr.landing.preview} locale="tr" />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(5);
    fireEvent.click(tabs[4]!);
    const panel = screen.getByRole("tabpanel");
    const img = within(panel).getByRole("img");
    expect(img).toHaveAttribute("alt", tr.landing.preview.tabs[4]!.alt);
    expect(img.getAttribute("src")).toBe("/landing/previews/tr/ml.webp");
    expect(panel).toHaveTextContent(tr.landing.preview.caption);
    expect(panel).toHaveTextContent(tr.landing.preview.source);
    // Thumbnails inside tabs are decorative (the tab has a text name).
    for (const tab of tabs) expect(tab).toHaveAccessibleName(/\S/);
  });
});

describe("truthful sections", () => {
  it("ML: experimental status, metric with dataset context, verified SHAP features", () => {
    render(<MlSection t={tr.landing.ml} />);
    expect(screen.getByTestId("ml-status")).toHaveTextContent("operasyonel etkinleştirme kapalı");
    expect(screen.getByText("0,774")).toBeInTheDocument();
    expect(screen.getByText(/UNSW-NB15/)).toBeInTheDocument();
    expect(within(screen.getByTestId("shap-bars")).getByText("resp_ip_bytes_per_s")).toBeInTheDocument();
  });

  it("trust: unimplemented controls are listed as not yet, never as implemented", () => {
    render(<TrustSection t={en.landing.trust} />);
    const planned = screen.getByTestId("trust-planned");
    const implemented = screen.getByTestId("trust-implemented");
    for (const p of ["Multi-factor authentication", "SSO / OIDC", "Automatic response"]) {
      expect(planned).toHaveTextContent(p);
      expect(implemented).not.toHaveTextContent(p);
    }
  });

  it("FAQ uses native disclosure widgets and says nothing is blocked automatically", () => {
    const { container } = render(<FaqSection t={tr.landing.faq} />);
    expect(container.querySelectorAll("details > summary")).toHaveLength(6);
    expect(container).toHaveTextContent("AğNöbet engelleme, host izolasyonu veya herhangi bir otomatik müdahale yapmaz.");
  });

  it("English and Turkish landing copy have the same shape", () => {
    expect(Object.keys(en.landing)).toEqual(Object.keys(tr.landing));
    expect(en.landing.detection.items.map((i) => i.attack)).toEqual(tr.landing.detection.items.map((i) => i.attack));
  });
});
