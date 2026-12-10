# agnobet-zeek-wsl-v1: offline Zeek 9.0.2 without Docker Desktop

A dedicated WSL2 distribution, `agnobet-zeek-9.0.2`, built from the official
`zeek/zeek:9.0.2` linux/amd64 image (`sha256:72ce114e…f320`). Docker is not used.

| File | Role | SHA-256 |
|---|---|---|
| `build_rootfs.py` | Fetches the pinned blobs, verifies size and SHA-256, flattens the layers with OCI whiteout rules, adds the files below and checks that the sandbox tools are present | — |
| `wsl.conf` | Per-distribution settings: no Windows drives, no interop, no generated host files, no systemd | `073ea61a…8b61` |
| `sandbox.sh` | Runs Zeek as 65534 in a namespace with no network, a read-only root, a cgroup (512 MiB, no swap, 1 CPU, 64 tasks) and a 16 MiB tmpfs for logs | `6296ed20…279b` |
| `../zeek/agnobet.zeek` | The same policy as the 14 Nov acceptance | `1ea7a1f5…3d6a` |

The runtime side is `deploy/professional-live/wsl_zeek.py`, tested by `test_wsl_zeek.py`. It never installs,
imports or configures anything, and never starts Docker Desktop.

## Installation (only with the user's explicit approval)

Run these in PowerShell, in this order.

1. Set the working folder:

```powershell
$W = "$env:LOCALAPPDATA\AgNobet\zeek-wsl"
```

2. Download the pinned blobs (165.7 MB). Each one is checked against its pinned size and SHA-256:

```powershell
.\.venv\Scripts\python.exe -I sensors\zeek-wsl\build_rootfs.py fetch "$W\blobs"
```

3. Build the root filesystem (offline):

```powershell
.\.venv\Scripts\python.exe -I sensors\zeek-wsl\build_rootfs.py build "$W\blobs" "$W\rootfs.tar"
```

4. Import the distribution:

```powershell
wsl.exe --import agnobet-zeek-9.0.2 "$W\distro" "$W\rootfs.tar" --version 2
```

`wsl --import` does not change the default distribution (`docker-desktop`), `.wslconfig` or any other
distribution.

## Rollback

1. Remove the distribution. This also deletes its own `ext4.vhdx`:

```powershell
wsl.exe --unregister agnobet-zeek-9.0.2
```

2. Delete the working folder:

```powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\AgNobet\zeek-wsl"
```

To stop only this distribution and leave the rest of WSL running:

```powershell
wsl.exe --terminate agnobet-zeek-9.0.2
```
