#!/usr/bin/env sh
set -eu

BLENDER_VERSION="${1:-4.3.2}"
DEST="${2:-/opt/blender}"
MAJOR_MINOR=$(echo "$BLENDER_VERSION" | cut -d. -f1,2)
TARBALL="blender-${BLENDER_VERSION}-linux-x64.tar.xz"
UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

if [ -x "${DEST}/blender" ]; then
  echo "[BLENDER] Already installed at ${DEST}/blender"
  "${DEST}/blender" --version | head -n 2
  exit 0
fi

mkdir -p "$DEST"
TMP_TXZ="/tmp/${TARBALL}"

URLS="
https://download.blender.org/release/Blender${MAJOR_MINOR}/${TARBALL}
https://mirrors.ocf.berkeley.edu/blender/release/Blender${MAJOR_MINOR}/${TARBALL}
https://mirror.clarkson.edu/blender/release/Blender${MAJOR_MINOR}/${TARBALL}
https://ftp.nluug.nl/pub/graphics/blender/release/Blender${MAJOR_MINOR}/${TARBALL}
https://mirror.freedif.org/blender/release/Blender${MAJOR_MINOR}/${TARBALL}
"

DOWNLOADED=0
for URL in $URLS; do
  echo "[BLENDER] Attempting download: ${URL}"
  rm -f "$TMP_TXZ"
  if curl -fSL --retry 3 --retry-delay 4 --connect-timeout 20 -A "$UA" -o "$TMP_TXZ" "$URL"; then
    # Verify valid XZ magic bytes before extracting
    if xz -t "$TMP_TXZ" 2>/dev/null; then
      echo "[BLENDER] Valid archive downloaded from ${URL}. Extracting..."
      tar -xJf "$TMP_TXZ" --strip-components=1 -C "$DEST"
      rm -f "$TMP_TXZ"
      DOWNLOADED=1
      break
    else
      echo "[BLENDER] Warning: Corrupt or non-XZ payload from ${URL}, trying next mirror..."
      rm -f "$TMP_TXZ"
    fi
  else
    echo "[BLENDER] Warning: Mirror failed (${URL}), trying next..."
  fi
done

if [ "$DOWNLOADED" -eq 0 ]; then
  echo "[BLENDER] All tarball mirrors failed; falling back to Ubuntu 26.04 apt blender package..."
  apt-get update && apt-get install -y --no-install-recommends blender
  ln -sf "$(command -v blender)" "${DEST}/blender"
fi

echo "[BLENDER] Verification:"
"${DEST}/blender" --version | head -n 2
