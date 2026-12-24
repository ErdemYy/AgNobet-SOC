import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ErrorScreen } from "./error-screen";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock("@/i18n/actions", () => ({ setLocale: vi.fn() }));

describe("ErrorScreen", () => {
  it("shows the server's error code and never the message", () => {
    const retry = vi.fn();
    render(<ErrorScreen locale="en" error={Object.assign(new Error("10.0.0.5 secret"), { digest: "1234567" })} retry={retry} />);
    expect(screen.getByTestId("error-screen")).toHaveTextContent("Error code: 1234567");
    expect(document.body).not.toHaveTextContent(/10\.0\.0\.5|secret/);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledOnce();
  });
  it("ignores an unexpected code and speaks the language of the document", () => {
    document.documentElement.lang = "tr";
    render(<ErrorScreen error={{ digest: "<b>x</b>" }} retry={() => {}} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Bu ekran açılamadı");
    expect(document.body).not.toHaveTextContent("Hata kodu");
  });
});
