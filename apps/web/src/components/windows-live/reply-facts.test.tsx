import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { replyLabels } from "@/i18n/reply-observation";
import { REPLY_REASONS, parseReplyObservation } from "@/lib/live-ids";
import { ReplyFacts } from "./reply-facts";

const known = { schema: "agnobet-reply-observation-v1", protocol: "TCP", direction: "outbound", windowSeconds: 10, replyWaitSeconds: 1,
  synPackets: 1200, attempts: 1100, repeatedSyn: 100, evaluable: 1000, replied: 250, accepted: 200, refused: 50, completed: 150, peerData: 120,
  replyShare: 0.25, unavailable: null, usedInDecision: false };
const unknown = { ...known, replied: null, accepted: null, refused: null, completed: null, peerData: null, replyShare: null };

describe("reply observation", () => {
  it("shows the count and the ratio beside the denominator", () => {
    render(<ReplyFacts value={parseReplyObservation(known)!} locale="tr" />);
    expect(screen.getByTestId("ids-alert-replies-share")).toHaveTextContent("250 / 1.000 (%25)");
    expect(screen.getByTestId("ids-alert-replies")).toHaveTextContent("zararsız olduğunu göstermez");
    // DETECT-03B: a late or unseen reply is not counted, so "no reply seen" is not "no reply given".
    expect(screen.getByTestId("ids-alert-replies")).toHaveTextContent("geç gelen veya yakalanmayan yanıt sayılmaz");
  });
  it.each(REPLY_REASONS)("writes an unknown share as unknown, never as zero: %s", (unavailable) => {
    for (const locale of ["tr", "en"] as const) {
      const { unmount } = render(<ReplyFacts value={parseReplyObservation({ ...unknown, unavailable })!} locale={locale} />);
      expect(screen.getByTestId("ids-alert-replies-share")).toHaveTextContent(replyLabels[locale].unknown);
      expect(screen.getByTestId("ids-alert-replies-share")).not.toHaveTextContent("0");
      expect(screen.getByTestId("ids-alert-replies-why")).toHaveTextContent(replyLabels[locale].why[unavailable]);
      unmount();
    }
  });
  it("drops a block that is unknown, contradicts itself or claims to take part in the decision", () => {
    const bad = [undefined, null, {}, { ...known, schema: "x-v2" }, { ...known, usedInDecision: true }, { ...known, replied: 1001 },
      { ...known, replyShare: 0.9 }, { ...known, replyShare: null }, { ...known, evaluable: 0, replied: 0, accepted: 0, refused: 0 },
      { ...known, unavailable: "other" }, { ...unknown, unavailable: "capacity", replyShare: 0 }, { ...known, attempts: -1 }];
    for (const v of bad) expect(parseReplyObservation(v)).toBeUndefined();
  });
});
