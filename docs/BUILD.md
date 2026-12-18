# Building PoorDS4

## Requirements

- ps5-payload-sdk **v0.43**.
- LLVM/Clang and LLD compatible with that SDK; current Linux and Windows builds use **23.1.3**.
- GNU Make.
- Python 3.10 or newer and GCC/Clang for host tests.

Download the SDK from its [official release](https://github.com/ps5-payload-dev/sdk/releases/tag/v0.43).
Keep the SDK outside the repository. The SDK's `toolchain/prospero.mk` selects
the PS5 compiler and linker on Linux/WSL.

## Linux or WSL

```sh
export PS5_PAYLOAD_SDK=/absolute/path/to/ps5-payload-sdk
export LLVM_CONFIG=/absolute/path/to/llvm-23.1.3/bin/llvm-config
make -C payload
make -C payload status stop
```

For distributable binaries:

```sh
make -C payload release
```

The release target removes debug information from all three payloads.
Set `LLVM_CONFIG` explicitly when several LLVM versions are installed; the SDK
can otherwise select an older version even when Clang 23 is on PATH.
Outputs are written to `payload/` and ignored by Git.
The main payload is `PoorDS4.elf`; its runtime reports identify the release
version declared in `payload/version.h`.

### Verify a release build

Run the following checks from the repository root with the selected LLVM
tools on your path. Each command must succeed. Keep the two code reports
outside the source tree or under the ignored `build/` directory.

```sh
set -e
mkdir -p build
for elf in payload/PoorDS4.elf payload/PoorDS4-status.elf payload/PoorDS4-stop.elf
do
    python3 tools/check_elf.py "$elf"
done
for kind in game reader
do
    python3 tools/check_copied_code.py payload/PoorDS4.elf --kind "$kind" --output "build/$kind.json"
done
```

To verify the downloaded bundle on Linux, extract it, enter its directory
and run `sha256sum -c SHA256SUMS.txt`. On Windows, use
`Get-FileHash -Algorithm SHA256 .\PoorDS4.elf` in PowerShell and compare
the result with the matching line of the checksum file.

## Native Windows

Native Windows requires a working PS5 SDK adapter providing `ps5-clang.cmd`
and `llvm-strip` on PATH. It must target `x86_64-sie-ps5`, use the SDK sysroot
and linker script, and supply emulated TLS and the PS5 CRT. The upstream SDK's
shell scripts cannot be run directly by `cmd.exe`; use WSL for an upstream-only
setup.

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
