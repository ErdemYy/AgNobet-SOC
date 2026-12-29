# Vendor binary with its JavaScript plugin. Kept for comparison only: on 2026-12-24 the scan found
# 136 HIGH/CRITICAL records without a vendor fix, more than half of them in Node.js. Use Dockerfile.zeek-ubuntu.
# Preserve the current supported LTS engine, scripts and plugin ABI.
FROM zeek/zeek:9.0.1@sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0 AS upstream
FROM debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2
# Only shared-library dependencies of the offline engine; no Python Git tooling
# or OS build toolchain. libnode's required JS packages remain visible to scans.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends \
       libpcap0.8t64 libssl3t64 zlib1g libmaxminddb0 libkrb5-3 libzmq5 \
       libnode115 libuv1t64 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=upstream /usr/local/zeek /usr/local/zeek
RUN find /usr/local/zeek/bin -type f ! -name zeek -delete
ENV PATH="/usr/local/zeek/bin:$PATH"
USER 10001:10001
CMD ["zeek", "--version"]
