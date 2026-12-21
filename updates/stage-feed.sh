#!/usr/bin/env bash
# Build a private staging directory. This script has no upload step.
set -euo pipefail
export LC_ALL=C
umask 077

if (( $# != 3 )); then
    echo "Usage: GNUPGHOME=/secure/signing bash stage-feed.sh PACKAGES PUBLIC_KEYRING NEW_DIRECTORY" >&2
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
readonly helper_sha=13624b5b3d2ba76fdc3454f9c40084a80cc563cb769dbd968ddb95a22858a248
[[ $(sha256sum < "$ring") = "$ring_sha  -" ]] || {
    echo "Unexpected public keyring." >&2
    exit 1
}

# Only reviewed packages belong in this feed. Pin exact names and bytes.
declare -Ar allow=(
    [nautical-handbook-0.1.0-24-x86_64.pkg.tar.zst]=388686019d2295ceadf21aaf4269fc5a5ba4eab7cbfa1eeefb7e27622057ee06
    [nautical-keyring-0.1.0-24-x86_64.pkg.tar.zst]=1822ad8eebc4d0be422843a5a1db6eaa1effc9f4e7bb92aee06032fb64e6767d
    [nautical-recovery-0.1.0-24-x86_64.pkg.tar.zst]=ad9b1acde04cfe6e62f16d2aec488f1b9446b1e7c0040065e28a4dc88a1cc568
)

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
