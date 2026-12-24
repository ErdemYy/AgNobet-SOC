import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { endReason } from "./end-reasons";

const SERVER = join(process.cwd(), "../../deploy/professional-live");
/** Every code the server passes to a stop, or records as the end of a session. */
const codes = new Set(["server.py", "launch.py", "capture.py"].flatMap(f => {
  const text = readFileSync(join(SERVER, f), "utf-8");
  return [...text.matchAll(/(?:capture|self)\.stop\("([a-z_]+)"|"session_stopped", reason="([a-z_]+)"|error = "(capture_[a-z_]+)"|return "(attack_lab_[a-z_]+|session_ended)"|"(attack_lab_[a-z]+)"/g)]
    .map(m => m.slice(1).find(Boolean)!);
}));

describe("end reasons", () => {
  it("has the server's sources to read", () => {
    expect(readdirSync(SERVER)).toContain("server.py");
    for (const code of ["attack_lab_completed", "attack_lab_failed", "attack_lab_done", "server_shutdown", "session_ended", "capture_failed", "packet_rate_limit"])
      expect(codes).toContain(code);
  });

  it("names every code the server can write, in both languages, without showing the code", () => {
    for (const code of codes) for (const locale of ["tr", "en"]) {
      const { category, text } = endReason(code, locale);
      expect(category, code).not.toBe("other");
      expect(text).not.toContain("_");
    }
  });

  it("keeps the seven kinds of end apart", () => {
    const kinds = ["attack_lab_completed", "user_stopped", "server_shutdown", "session_ended", "resource_pressure", "capture_failed", "guard_unavailable"]
      .map(c => endReason(c, "tr").category);
    expect(kinds).toEqual(["completed", "user", "application", "session", "limit", "error", "security"]);
  });

  it("claims no reason for an old record and none for an unknown code", () => {
    expect(endReason("attack_lab_done", "tr")).toEqual({ category: "unspecified", text: "Laboratuvar koşusu bitti; nedeni kaydedilmemiş" });
    for (const code of ["something_new", "constructor", ""]) expect(endReason(code, "tr")).toEqual({ category: "other", text: "Diğer neden" });
  });
});
