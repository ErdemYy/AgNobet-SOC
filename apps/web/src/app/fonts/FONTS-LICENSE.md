# Self-hosted fonts

All three families are licensed under the **SIL Open Font License, Version 1.1** (verified 2026-12-08):

- the copyright string (nameID 0) and license URL (nameID 14, `scripts.sil.org/OFL`) inside every WOFF2 file below;
- `license: "OFL"` in each family's `METADATA.pb` in the google/fonts repository;
- the license files themselves, taken unmodified from `google/fonts` (`ofl/<family>/OFL.txt`).

| Family | Copyright notice | License text (shipped) | Upstream source |
|---|---|---|---|
| Poppins | Copyright 2020 The Poppins Project Authors (https://github.com/itfoundry/Poppins) | [`Poppins-OFL.txt`](../../../../public/licenses/fonts/Poppins-OFL.txt) | https://github.com/googlefonts/Poppins @ `738d9d691b66` |
| Outfit (variable) | Copyright 2021 The Outfit Project Authors (https://github.com/Outfitio/Outfit-Fonts) | [`Outfit-OFL.txt`](../../../../public/licenses/fonts/Outfit-OFL.txt) | https://github.com/googlefonts/Outfit-Fonts @ `902773808eb3` |
| JetBrains Mono (variable) | Copyright 2020 The JetBrains Mono Project Authors (https://github.com/JetBrains/JetBrainsMono) | [`JetBrainsMono-OFL.txt`](../../../../public/licenses/fonts/JetBrainsMono-OFL.txt) | https://github.com/googlefonts/JetBrainsMono @ `19371302b95d` |

The license texts live in `apps/web/public/licenses/fonts/`. `deploy/professional-live/build.py` copies `public/` into
the Windows package and refuses to stage it if any font license is missing. The app also serves them at
`/licenses/fonts/<file>`. `fonts-manifest.json` there lists every bundled file with its SHA-256.

## Files

These are unmodified latin and latin-ext WOFF2 subsets, as served by Google Fonts. `next/font/google` had already
fetched them into the project's local build cache; they were copied from there and not downloaded again.
Version is the font's nameID 5.

| File | Family | Version | SHA-256 |
|---|---|---|---|
| `jetbrains-mono-latin-ext.woff2` | JetBrains Mono (variable) | 2.211 | `9c38cb2d0d2d93c1…` |
| `jetbrains-mono-latin.woff2` | JetBrains Mono (variable) | 2.211 | `2c32b9b3ee358c11…` |
| `outfit-latin-ext.woff2` | Outfit (variable) | 1.100 | `9e38b3f1575daba3…` |
| `outfit-latin.woff2` | Outfit (variable) | 1.100 | `92684e4acde79ef0…` |
| `poppins-300-latin-ext.woff2` | Poppins | 4.004 | `c2857fb5c3f971df…` |
| `poppins-300-latin.woff2` | Poppins | 4.004 | `643e38d8c288a1da…` |
| `poppins-400-latin-ext.woff2` | Poppins | 4.004 | `1fae5e73d2788ee1…` |
| `poppins-400-latin.woff2` | Poppins | 4.004 | `3dc5d0c52428fe16…` |
| `poppins-500-latin-ext.woff2` | Poppins | 4.004 | `f8f0c28661c88edb…` |
| `poppins-500-latin.woff2` | Poppins | 4.004 | `289e0afc8be731a8…` |
| `poppins-600-latin-ext.woff2` | Poppins | 4.004 | `72efc6a32cfd37c5…` |
| `poppins-600-latin.woff2` | Poppins | 4.004 | `872e862918591a9e…` |
