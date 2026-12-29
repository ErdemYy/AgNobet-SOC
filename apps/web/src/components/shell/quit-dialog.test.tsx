import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { commandLabels } from "@/i18n/command-center";
import { json, renderWithSession, stubFetch } from "@/test-utils";

import { QuitDialog } from "./quit-dialog";

const t = commandLabels.tr.quit;
const show = (answer: () => Response | Promise<Response>) => {
  const fetch = stubFetch({ "POST /api/v1/windows/shutdown": answer }), onClose = vi.fn();
  renderWithSession(<QuitDialog locale="tr" onClose={onClose} />, "admin", fetch);
  const sent = () => vi.mocked(fetch).mock.calls.filter(([, init]) => init?.method === "POST").length;
  return { onClose, sent };
};

describe("closing the application", () => {
  it("asks first; going back sends nothing", () => {
    const { onClose, sent } = show(() => new Response(null, { status: 204 }));
    expect(screen.getByRole("dialog", { name: t.title })).toHaveTextContent(t.note);
    fireEvent.click(screen.getByTestId("quit-cancel"));
    expect(onClose).toHaveBeenCalledOnce();
    expect(sent()).toBe(0);
  });

  it("says that it closes after the server agreed, with one request", async () => {
    const { sent } = show(() => new Response(null, { status: 204 }));
    fireEvent.click(screen.getByTestId("quit-confirm"));
    expect(await screen.findByRole("dialog", { name: t.closing })).toHaveTextContent(t.closingNote);
    expect(sent()).toBe(1);
    expect(screen.queryByTestId("quit-confirm")).toBeNull();
  });

  it("a refusal and a missing answer are not called closed", async () => {
    show(() => json(403, { error: "forbidden" }));
    fireEvent.click(screen.getByTestId("quit-confirm"));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(t.refused));
    expect(screen.queryByText(t.closing)).toBeNull();
  });

  it("a lost connection leaves the question open", async () => {
    show(() => Promise.reject(new TypeError("network")));
    fireEvent.click(screen.getByTestId("quit-confirm"));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(t.unknown));
    expect(screen.queryByText(t.closing)).toBeNull();
  });
});
