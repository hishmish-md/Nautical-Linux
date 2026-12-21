#!/usr/bin/env bash
# Build a private staging directory. This script has no upload step.
set -euo pipefail
export LC_ALL=C
umask 077

if (( $# != 4 )); then
    echo "Usage: GNUPGHOME=/secure/signing bash stage-feed.sh PACKAGES PUBLIC_KEYRING NEW_DIRECTORY REVIEWED_SHA256SUMS" >&2
    exit 2
fi

: "${GNUPGHOME:?Set GNUPGHOME to the protected release key directory}"
[[ $GNUPGHOME = /* && -d $GNUPGHOME ]] || exit 2
helper=$(realpath -e -- "$(dirname -- "$0")/nautical-online.py")
source_dir=$(realpath -e -- "$1")
ring=$(realpath -e -- "$2")
dest=$(realpath -m -- "$3")
[[ -d $source_dir && -f $ring && ! -e $dest && ! -L $3 && -d $(dirname -- "$dest") ]] || {
    echo "Expected a source folder, an existing public keyring and a new destination." >&2
    exit 2
}
readonly key=6B8C60CC7160056619ED750CE2E11BBAD7624097
readonly ring_sha=f946f4cabac913d953c7737c3cab058158ff5dec381903344479e561cb81550e
readonly helper_sha=280c6cae1a452be4c748e562d03d837a7aaf61b87199d8e9b484a5cbb7364b37
[[ $(sha256sum < "$ring") = "$ring_sha  -" ]] || {
    echo "Unexpected public keyring." >&2
    exit 1
}

# Pin the reviewed, signed ISO payload without embedding a future build digest.
declare -A allow=()
while read -r hash filename extra; do
    [[ -z $extra && $hash =~ ^[a-f0-9]{64}$ &&
       $filename =~ ^nautical-(handbook|keyring|recovery)-0\.1\.0-27-x86_64\.pkg\.tar\.zst$ ]] ||
        { echo "Unexpected package manifest entry." >&2; exit 1; }
    [[ ! -v allow[$filename] ]] || exit 1
    allow[$filename]=$hash
done < "$4"
(( ${#allow[@]} == 3 )) || { echo "Expected all three reviewed package hashes." >&2; exit 1; }

verify() {
    local status
    status=$(gpgv --keyring "$ring" --weak-digest SHA1 --status-fd=1 "$1.sig" "$1")
    grep -Fq "[GNUPG:] VALIDSIG $key " <<<"$status"
}

work=$(mktemp -d -- "$(dirname -- "$dest")/.nautical-feed.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir output
for pkg in "${!allow[@]}"; do
    for file in "$pkg" "$pkg.sig"; do
        [[ -f $source_dir/$file && ! -L $source_dir/$file ]] || exit 1
        install -m644 -- "$source_dir/$file" "$file"
    done
    printf '%s  %s\n' "${allow[$pkg]}" "$pkg" | sha256sum -c -
    verify "$pkg"
    bsdtar -xOf "$pkg" .PKGINFO | grep -Fx "license = Apache-2.0"
    install -m644 -- "$pkg" "$pkg.sig" output/
done

repo-add --nocolor --include-sigs --sign --key "$key!" nautical-online.db.tar.gz ./*.pkg.tar.zst
for name in nautical-online.db nautical-online.files; do
    verify "$name"
    install -m644 -- "$name" "$name.sig" output/
done
install -m644 -- "$helper" output/nautical-online.py
cd output
printf '%s  %s\n' "$helper_sha" nautical-online.py | sha256sum -c -
gpg --batch --no-auto-key-retrieve --local-user "$key!" --detach-sign nautical-online.py
verify nautical-online.py
chmod 644 nautical-online.py.sig
sha256sum -- nautical-* > SHA256SUMS
gpg --batch --no-auto-key-retrieve --local-user "$key!" --detach-sign SHA256SUMS
verify SHA256SUMS
chmod 644 SHA256SUMS SHA256SUMS.sig
sha256sum -c --strict SHA256SUMS
cd ..
mv --no-clobber --no-target-directory -- output "$dest"
[[ ! -e output ]]
echo "Private feed staged. Inspect the release notice and verify the feed before publication."
