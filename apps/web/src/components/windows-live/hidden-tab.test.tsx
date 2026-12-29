import { act, render } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const request = vi.fn(async () => ({ ok: false, failure: { kind: "network" } }));
vi.mock("@/components/auth/session-provider", () => ({ useSession: () => ({ request, isAdmin: true }) }));

import { LiveNetwork } from "./live-network";
import { MeasurementPanel } from "./measurement-panel";

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); request.mockClear(); });

it.each([["traffic", <LiveNetwork key="a" locale="tr" research />], ["measurement", <MeasurementPanel key="b" locale="tr" />]])("a hidden tab asks for nothing: %s", async (_name, view) => {
  vi.useFakeTimers();
  const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
  render(view);
  await act(async () => { await vi.advanceTimersByTimeAsync(20_000); });
  expect(request).not.toHaveBeenCalled();
  hidden.mockReturnValue(false);
  await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });
  expect(request).toHaveBeenCalled();
});
