/**
 * Build-time data profile (V2-01B/C). `fixture` is the DEMO build: the values themselves come from an isolated test API
 * (scripts/v2_fixture_proxy.mjs) and never ship in this bundle; the flag only decides how they are labelled.
 * Read at call time so tests can switch it.
 */
export const isDemoProfile = () => process.env.NEXT_PUBLIC_AGNOBET_DATA_PROFILE === "fixture";

/** The one port the fixture proxy serves on. A normal build refuses it and a DEMO build accepts nothing else. */
export const FIXTURE_API_PORT = "47633";
const LOOPBACK = ["127.0.0.1", "localhost", "[::1]"];

/**
 * Keeps the two profiles apart at build/start time: fixtures can never appear in an unlabelled build, and a DEMO build
 * can never read from (or sign in to) a real API.
 */
export function assertProfileOrigin(profile: string | undefined, apiOrigin: string): void {
  const url = new URL(apiOrigin);
  const fixtureApi = url.port === FIXTURE_API_PORT;
  if (profile === "fixture" && !(fixtureApi && LOOPBACK.includes(url.hostname))) {
    throw new Error(`The fixture (DEMO) profile only runs against the loopback fixture proxy on port ${FIXTURE_API_PORT}`);
  }
  if (profile !== "fixture" && fixtureApi) {
    throw new Error("The fixture proxy may only be used by a build with NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture");
  }
}
