#!/bin/sh
# ./build.sh       : compile les traductions, crée le .deb et met à jour le dépôt APT (depo/)
# ./build.sh pot   : régénère po/helper.pot et met à jour les fichiers .po
set -e
cd "$(dirname "$0")"
V=$(awk '/^Version:/{print $2}' pake/DEBIAN/control)
# Clé GPG qui signe le dépôt APT (clé publique : depo/helper.gpg)
CLE=C654A4DC7D5F29EABD6DAD146240D00D74B93336

if [ "$1" = pot ]; then
    xgettext --language=Python --keyword=T --keyword=N_ --from-code=UTF-8 \
        --package-name=helper --package-version="$V" --copyright-holder=GuyBastien \
        --msgid-bugs-address=https://github.com/GuyBastien/helper/issues \
        -o po/helper.pot src/helper.py src/fenet.py
    sed -i 's/charset=CHARSET/charset=UTF-8/' po/helper.pot
    for l in $(cat po/LINGUAS); do msgmerge -q -U --backup=none po/$l.po po/helper.pot; done
    echo "po/ mis à jour."
    exit 0
fi

# Traductions (.po -> .mo), pour le développement (locale/) et le paquet
rm -rf locale pake/usr
for l in $(cat po/LINGUAS); do
    mkdir -p locale/$l/LC_MESSAGES
    msgfmt --check -o locale/$l/LC_MESSAGES/helper.mo po/$l.po
    install -Dm644 locale/$l/LC_MESSAGES/helper.mo pake/usr/share/locale/$l/LC_MESSAGES/helper.mo
done

install -Dm644 src/helper.py      pake/usr/lib/helper/helper.py
install -Dm644 src/fenet.py       pake/usr/lib/helper/fenet.py
install -Dm644 src/helper.desktop pake/usr/share/applications/helper.desktop
install -Dm644 src/helper.svg     pake/usr/share/icons/hicolor/scalable/apps/helper.svg
install -Dm644 src/helper.bash    pake/usr/share/bash-completion/completions/helper
install -Dm644 src/copyright      pake/usr/share/doc/helper/copyright
install -Dm644 depo/helper.gpg    pake/usr/share/keyrings/helper.gpg
chmod 755 pake/usr/lib/helper/helper.py
sed -i "s/^VERSION = .*/VERSION = \"$V\"/" pake/usr/lib/helper/helper.py
mkdir -p pake/usr/bin
ln -sf ../lib/helper/helper.py pake/usr/bin/helper

dpkg-deb --root-owner-group --build pake "depo/helper_${V}_all.deb"
cd depo
dpkg-scanpackages --multiversion . /dev/null 2>/dev/null > Packages
gzip -kf Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin=helper -o APT::FTPArchive::Release::Label=helper release . > Release
rm -f InRelease Release.gpg
gpg --batch --yes --local-user "$CLE" --clearsign -o InRelease Release
gpg --batch --yes --local-user "$CLE" --armor --detach-sign -o Release.gpg Release
echo "Paquet prêt : depo/helper_${V}_all.deb"
