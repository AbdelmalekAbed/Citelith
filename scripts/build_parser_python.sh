#!/usr/bin/env bash
# Ubuntu 26.04 amd64. No sudo, system installation or project environment changes.
set -euo pipefail
umask 077
prefix="${HOME}/.local/share/evidoc/p51e/python"
[[ ! -e "$prefix" && ! -L "$prefix" ]] || { echo "Use a fresh prefix" >&2; exit 1; }
# The same rule as evidoc.parsing.contract: Expat 2.7.4 at security revision 6 or later.
for package in libexpat1 libexpat1-dev; do
    version=$(dpkg-query -W -f='${Version}' "$package:amd64")
    [[ $version =~ ^2\.7\.4-1ubuntu0\.([1-9][0-9]{0,3})$ ]] && (( BASH_REMATCH[1] >= 6 )) || {
        echo "Unsupported $package $version. Install the latest Ubuntu updates." >&2
        exit 1
    }
done
[[ $(dpkg-query -W -f='${Version}' libffi8:amd64) == 3.5.2-4 ]]
work=$(mktemp -d /tmp/evidoc-python-XXXXXX)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
unset PYTHONHOME PYTHONPATH
curl --fail --silent --show-error --location --proto '=https' --retry 3 \
    https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz -o python.tar.xz
echo 'abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68  python.tar.xz' | sha256sum -c -
curl --fail --silent --show-error --location --proto '=https' --retry 3 \
    https://archive.ubuntu.com/ubuntu/pool/main/libf/libffi/libffi-dev_3.5.2-4_amd64.deb -o ffi.deb
echo '6f594146dc6f5d77694811c38c6743a99424e5bdd2e955afa82fcd19883f42cc  ffi.deb' | sha256sum -c -
dpkg-deb -x ffi.deb ffi
tar -xf python.tar.xz
cd Python-3.13.18
LIBFFI_CFLAGS="-I$work/ffi/usr/include/x86_64-linux-gnu" LIBFFI_LIBS="-l:libffi.so.8" \
    ./configure --prefix="$prefix" --with-system-expat --without-ensurepip
make -j8
./python -IB -c 'import ctypes, ssl, pyexpat; print(pyexpat.EXPAT_VERSION)'
make -j4 altinstall
"$prefix/bin/python3.13" -IB -c 'import ctypes, ssl, pyexpat, sys; print(sys.version, pyexpat.EXPAT_VERSION)'
