#!/bin/sh
# Fè pake .deb la epi mete ajou depo APT a (dosye depo/)
set -e
cd "$(dirname "$0")"
V=$(awk '/^Version:/{print $2}' pake/DEBIAN/control)
rm -rf pake/usr
install -Dm644 src/helper.py      pake/usr/lib/helper/helper.py
install -Dm644 src/tradiksyon.py  pake/usr/lib/helper/tradiksyon.py
install -Dm644 src/fenet.py       pake/usr/lib/helper/fenet.py
install -Dm644 src/helper.desktop pake/usr/share/applications/helper.desktop
install -Dm644 src/helper.bash    pake/usr/share/bash-completion/completions/helper
chmod 755 pake/usr/lib/helper/helper.py
sed -i "s/^VERSION = .*/VERSION = \"$V\"/" pake/usr/lib/helper/helper.py
mkdir -p pake/usr/bin
ln -sf ../lib/helper/helper.py pake/usr/bin/helper
dpkg-deb --root-owner-group --build pake "depo/helper_${V}_all.deb"
cd depo
dpkg-scanpackages --multiversion . /dev/null 2>/dev/null > Packages
gzip -kf Packages
apt-ftparchive release . > Release
echo "Pake a pare : depo/helper_${V}_all.deb"
