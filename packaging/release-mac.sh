#!/bin/bash
# Run locally from a trusted checkout. No background service or incoming jobs.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
tag=${1:?Usage: packaging/release-mac.sh vX.Y.Z [--publish]}
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$(uname -sm)" == "Darwin arm64" ]]
version=${tag#v}
commit=$(git rev-parse --verify "refs/tags/$tag^{commit}")
repo=exstazer12/E90-Diagnostics
root=$PWD
work=$(mktemp -d)
trap 'if mount | grep -Fq " on $work/mount "; then hdiutil detach "$work/mount" || exit 1; fi; rm -rf "$work"' EXIT
mkdir "$work/src" "$work/assets"
git archive "$commit" | tar -xf - -C "$work/src"
cd "$work/src"
grep -Fx "VERSION = '$version'" updater.py
python3.12 -m venv "$work/venv"
export PATH="$work/venv/bin:$PATH"
python -m pip install -q -r requirements-build.txt dmgbuild==1.6.7
python -m unittest -v
python main.py --self-test
pyinstaller --noconfirm --clean --windowed --name 'E90 Diagnostics' \
  --osx-bundle-identifier com.e90diagnostics.desktop --icon assets/e90-diagnostics.icns \
  --add-data 'assets/car.png:assets' --add-data 'assets/e90-paints.png:assets' --add-data 'assets/e90-top.png:assets' --add-data 'assets/modules23.png:assets' --add-data 'assets/studio-top.png:assets' --add-data 'assets/winter.png:assets' --add-data 'assets/crimson.png:assets' --add-data 'assets/winter.html:assets' --add-data 'assets/e90-diagnostics.png:assets' main.py
dmg="E90Diagnostics-$version-macOS-arm64.dmg"
dmgbuild -s packaging/dmg.py 'E90 Diagnostics' "$work/assets/$dmg"
hdiutil attach "$work/assets/$dmg" -readonly -nobrowse -mountpoint "$work/mount"
"$work/mount/E90 Diagnostics.app/Contents/MacOS/E90 Diagnostics" --self-test
"$work/mount/E90 Diagnostics.app/Contents/MacOS/E90 Diagnostics" --self-test --web-test
hdiutil detach "$work/mount"
mkdir -p "$root/dist"
cp "$work/assets/$dmg" "$root/dist/$dmg"
echo "Mac OK: $root/dist/$dmg"
[[ "${2:-}" == '--publish' ]] || exit 0
cd "$root"
test -s "releases/$tag.md"
run=$(gh run list -R "$repo" -w release.yml -e push -c "$commit" --json databaseId,headBranch --jq ".[] | select(.headBranch==\"$tag\") | .databaseId" | head -1)
test -n "$run"
gh run watch "$run" -R "$repo" --exit-status
for group in windows-installer linux-installers; do
  gh run download "$run" -R "$repo" -n "$group" -D "$work/assets"
done
files=()
for asset in "$dmg" "E90Diagnostics-Setup-$version.exe" "E90Diagnostics-$version-amd64.deb" "E90Diagnostics-$version-Linux-x64.tar.gz"; do
  test -s "$work/assets/$asset"
  files+=("$work/assets/$asset")
done
gh release create "$tag" -R "$repo" --verify-tag --title "$tag" --notes-file "releases/$tag.md" "${files[@]}"
