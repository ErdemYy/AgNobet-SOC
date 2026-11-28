#!/bin/sh
# Local Debian-format packages, NOT vendor Debian security updates.
# Preserve the four package identities and every previously shipped runtime ELF.
set -eu
version=1.22.3+agnobet1
mkdir -p /out
for package in libkrb5support0 libk5crypto3 libkrb5-3 libgssapi-krb5-2; do
    destination="/packages/$package"
    mkdir -p "$destination/DEBIAN" "$destination/usr/share/doc/$package"
    dpkg -L "$package" | while IFS= read -r path; do
        case "$path" in
            /usr/lib/*)
                if [ -f "$path" ] || [ -L "$path" ]; then
                    test -e "/stage$path" || test -L "/stage$path"
                    mkdir -p "$destination$(dirname "$path")"
                    cp -a "/stage$path" "$destination$path"
                fi
                ;;
        esac
    done
    # Include upstream and inherited packaging licenses; no server/client tools.
    cp /src/krb5-1.22.3/NOTICE "$destination/usr/share/doc/$package/copyright"
    cp "/usr/share/doc/$package/copyright" "$destination/usr/share/doc/$package/debian-packaging-copyright"
    cp /src/krb5-1.22.3/README "$destination/usr/share/doc/$package/README.upstream"
    printf '%s\n' 'Local source build from MIT krb5 1.22.3; not a Debian vendor backport.' \
        'Archive SHA512 verified against the pinned official Alpine aports APKBUILD.' \
        > "$destination/usr/share/doc/$package/AGNOBET-PROVENANCE"
    dependencies=$(dpkg-query -W -f='${Depends}' "$package" | sed "s/1\.21\.3-5+deb13u1/$version/g")
    cat > "$destination/DEBIAN/control" <<EOF
Package: $package
Source: krb5 ($version)
Version: $version
Architecture: amd64
Multi-Arch: same
Maintainer: AgNobet local security build <security@invalid.local>
Section: libs
Priority: optional
Depends: $dependencies
Description: MIT krb5 1.22.3 runtime, locally built for the isolated AgNobet candidate
 This is not a Debian vendor security package. The source and binary package
 inventories remain visible to vulnerability scanners.
EOF
    dpkg-deb --build --root-owner-group "$destination" "/out/${package}_${version}_amd64.deb"
done
cd /out
sha256sum ./*.deb > SHA256SUMS
