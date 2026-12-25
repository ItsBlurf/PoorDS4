#!/usr/bin/env bash
# Build an isolated release SDK. Never modify an existing installation.
set -euo pipefail
if [[ $# != 1 || -z $1 || $1 == *[[:space:]]* ]]; then
    echo "Usage: bash tools/prepare_sdk.sh NEW_DIRECTORY_WITHOUT_SPACES" >&2
    exit 2
fi
tools=$(cd "$(dirname "$0")" && pwd)
revision=dfcd88c5b30c6afd60a8ee771e46fef23e6a6aa0
mkdir -- "$1"
cd -- "$1"
curl -fsSL --retry 2 -o sdk.zip \
    https://github.com/ps5-payload-dev/sdk/releases/download/v0.50/ps5-payload-sdk.zip
curl -fsSL --retry 2 -o sdk-source.tar.gz \
    "https://codeload.github.com/ps5-payload-dev/sdk/tar.gz/$revision"
sha256sum -c - <<'HASHES'
2993a69e52fea04a32bf1753318fc60b3f918ab635bdf946870e7d1849557bb2  sdk.zip
f7c0c8f221c4634355576b4e12d83bda072df0f0614e77147828bc43c6cb1955  sdk-source.tar.gz
HASHES
unzip -q sdk.zip
mkdir source
tar -xzf sdk-source.tar.gz --strip-components=1 -C source
# Only crt/ changed upstream between v0.50 and this revision.
make -C source/crt CC=clang-18 crt1.o
install -m 644 source/crt/crt1.o ps5-payload-sdk/target/lib/crt1.o
python3 "$tools/check_sdk.py" ps5-payload-sdk
