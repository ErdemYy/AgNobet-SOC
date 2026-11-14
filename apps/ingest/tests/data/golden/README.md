# Golden engine output

Genuine output of **Suricata 8.0.8** (`jasonish/suricata:8.0.8`) and **Zeek 9.0.1**
(`zeek/zeek:9.0.1`) analysing the deterministic *synthetic* lab fixture
(`agnobet-ingest fixture`, SHA-256
`4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`), captured on
2026-11-14 (run `596049a4-2fd3-4173-b3c3-377437254190`). Files are unmodified.

The traffic is synthetic lab traffic (RFC 1918 / ULA addresses, `.test` names);
these records are *not* production observations. Used by unit tests to check
normalisation against real engine output shapes without running containers.
