import { describe, expect, it } from "vitest";
import { isStaleSensorUpdate } from "./sensors";

describe("isStaleSensorUpdate", () => {
  it("treats only sensor_changed as a stale record", () => {
    expect(isStaleSensorUpdate("sensor_changed")).toBe(true);
  });

  it("keeps name conflicts and other failures distinct", () => {
    for (const code of ["sensor_conflict", "sensor_exists", "invalid_hostname", "invalid_network_scope", null]) {
      expect(isStaleSensorUpdate(code)).toBe(false);
    }
  });
});
