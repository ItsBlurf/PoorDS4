# Building PoorDS4

## Requirements

- [PS5 payload SDK v0.50](https://github.com/ps5-payload-dev/sdk/releases/tag/v0.50)
  with the upstream startup object from [dfcd88c](https://github.com/ps5-payload-dev/sdk/commit/dfcd88c5b30c6afd60a8ee771e46fef23e6a6aa0).
- LLVM **23.1.3** with LLD, GNU Make and Python 3.
- For SDK preparation, use Ubuntu 24.04 with the distribution's
  `clang-18` (18.1.3), Bash, curl, sha256sum, tar and unzip.
- Python 3.10 or newer and GCC/Clang for host tests.

The v0.50 ZIP alone recognizes firmware through 14.22. Only `crt/`
changed between v0.50 and the pinned revision. The preparation script
checks both downloads, builds the upstream startup object without patches
and verifies its SHA-256. SDK v0.43 remains the baseline for v0.3.0.

## Linux or WSL

Run from the repository root. Choose a new directory outside the checkout
with no spaces in its path. Preparation runs once per SDK installation.

```sh
export LLVM_CONFIG=/absolute/path/to/llvm-23.1.3/bin/llvm-config
export PATH="$(dirname "$LLVM_CONFIG"):$PATH"
bash tools/prepare_sdk.sh "$HOME/poords4-sdk-dfcd88c"
export PS5_PAYLOAD_SDK="$HOME/poords4-sdk-dfcd88c/ps5-payload-sdk"
```

For the release build, keep the same environment and run

```sh
make -C payload release
```

The release target checks the startup object and builds one distributable
file, `payload/PoorDS4.elf`. The build embeds `web/index.html` using Python.
It needs no JavaScript packages or external network assets. Only package
this ELF for beta 5. Use `make -B -C payload all` for a
debug build. The explicit `status` and `stop` targets remain available for
developer checks and are excluded from the release build.
Set `LLVM_CONFIG` explicitly when several LLVM versions are installed; the SDK
can otherwise select an older version even when Clang 23 is on PATH.
Outputs are written to `payload/` and ignored by Git.
Runtime reports identify the version declared in `payload/version.h`.

### Verify a release build

Run the following checks from the repository root with the selected LLVM
tools on your path. Each command must succeed. Keep the two code reports
outside the source tree or under the ignored `build/` directory.

```sh
set -e
mkdir -p build
python3 tools/check_elf.py payload/PoorDS4.elf
for kind in game reader
do
    python3 tools/check_copied_code.py payload/PoorDS4.elf --kind "$kind" --output "build/$kind.json"
done
```

To verify the standalone `PoorDS4.elf`, compare its SHA-256 hash with
the matching line in the release’s `SHA256SUMS.txt`. Use
`sha256sum PoorDS4.elf` on Linux or
`Get-FileHash -Algorithm SHA256 .\PoorDS4.elf` in PowerShell.

The ZIP is optional. It also includes the guides and offline report page.
To verify all its files on Linux, run `sha256sum -c SHA256SUMS.txt` in
the extracted directory.

## Native Windows

Native Windows requires a working PS5 SDK adapter providing `ps5-clang.cmd`
and `llvm-strip` on PATH. It must target `x86_64-sie-ps5`, use the SDK sysroot
and linker script, and supply emulated TLS and the PS5 CRT. The upstream SDK's
shell scripts cannot be run directly by `cmd.exe`; use WSL for an upstream-only
setup. Point the adapter at the prepared SDK, including the verified
`target/lib/crt1.o`. The release check requires `python3` or `PYTHON=python`.

```powershell
$env:PS5_PAYLOAD_SDK = 'C:\ps5-payload-sdk'
make -C payload release
```

## Host checks

These checks compile production controller code with modeled Sony/transport
calls. They do not require the PS5 SDK or a console.

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Select a host compiler with `POORDS4_HOST_CC`. Keep host compilers separate from
the PS5 compiler used for payloads. See [testing](TESTING.md) for coverage and
[architecture](ARCHITECTURE.md) for the source layout.
