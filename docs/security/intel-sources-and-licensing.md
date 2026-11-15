# Threat-intelligence sources, licensing and redistribution

Verified 2026-11-15 against each provider's official pages. Re-verify before
changing a provider and whenever terms change. Design: [ADR-007](../adr/ADR-007-threat-intelligence.md).

| Provider | Status in AğNöbet | Access | License / terms | Redistribution |
|---|---|---|---|---|
| abuse.ch **Feodo Tracker** | implemented, enabled, **verified live** | public download, no key | CC0 per <https://abuse.ch/terms-of-use/> | allowed (public domain); attribution appreciated |
| CISA **KEV** | implemented, enabled, **verified live** (official `cisagov/kev-data` mirror) | public, no key | CC0 (<https://github.com/cisagov/kev-data>) | allowed |
| abuse.ch **ThreatFox** | implemented, **optional**, not tested live | abuse.ch Auth-Key (`AGNOBET_INTEL_ABUSECH_AUTH_KEY`) | free for not-for-profit use under fair use and volume limits; commercial use may need a Spamhaus subscription; no open license stated; AI-training use prohibited | **do not redistribute** the data |
| AlienVault / LevelBlue **OTX** | implemented, **optional**, not tested live | OTX API key (`AGNOBET_INTEL_OTX_API_KEY`) | OTX terms of the key holder | **do not redistribute** pulse content |
| Lab fixtures A/B | synthetic, **disabled by default** (`AGNOBET_INTEL_LAB_FIXTURE=true`) | committed files | synthetic test data | not intelligence |

## Rules followed

* Only documented endpoints; no scraping, no authenticated web pages.
* Refresh intervals respect provider guidance (Feodo ≥ 5 min recommended;
  AgNobet default 15 min; minimum enforced 5 min). ThreatFox/OTX hourly.
* Conditional requests (ETag / If-Modified-Since) avoid needless downloads.
* Keys come only from git-ignored environment variables
  (`.env.local`), are sent only in the provider's documented header, and are
  never logged, stored in the database, returned by the API or written to
  refresh history. A provider without its key is `unconfigured` and never
  contacted.
* Indicator data obtained under non-open terms (ThreatFox, OTX) stays inside
  the local deployment; exports, screenshots for publication and any
  redistribution require checking the provider's terms first.
* The committed lab fixtures contain only RFC 5737 documentation addresses
  and reserved `.test` names.

## Configure the optional providers

```powershell
# .env.local (git-ignored) — never commit keys
AGNOBET_INTEL_ABUSECH_AUTH_KEY=<your abuse.ch Auth-Key>   # https://auth.abuse.ch/
AGNOBET_INTEL_OTX_API_KEY=<your OTX API key>              # OTX account settings
```

Then `uv run agnobet-intel providers` shows them as `configured`, and
`uv run agnobet-intel refresh --provider abusech-threatfox` performs the
first real fetch.
