#!/usr/bin/env python3
"""Generate a U-Boot boot.scr legacy script image for Armbian on Amlogic S905X (1GB RAM)."""

import argparse
import struct
import zlib


def build_boot_scr(mmc_dev: int, root_uuid: str, output_path: str) -> None:
    script = (
        f"mmc dev {mmc_dev}\n"
        f"setenv fdt_high 0xffffffffffffffff\n"
        f"setenv initrd_high 0xffffffffffffffff\n"
        f"fatload mmc {mmc_dev}:1 0x08080000 zImage\n"
        f"fatload mmc {mmc_dev}:1 0x13000000 uInitrd\n"
        f"fatload mmc {mmc_dev}:1 0x01000000 dtb/amlogic/meson-gxl-s905x-p212.dtb\n"
        f'setenv bootargs "root=UUID={root_uuid} rootflags=data=writeback rw rootwait '
        f'rootfstype=ext4 console=ttyAML0,115200n8 no_console_suspend '
        f'fsck.fix=yes fsck.repair=yes net.ifnames=0"\n'
        f"booti 0x08080000 0x13000000 0x01000000\n"
    ).encode("ascii")

    body = struct.pack(">II", len(script), 0) + script
    dcrc = zlib.crc32(body) & 0xFFFFFFFF
    hdr_zero = struct.pack(
        ">IIIIIIIBBBB32s", 0x27051956, 0, 0, len(body), 0, 0, dcrc, 0, 0, 6, 0, b"armbian_boot"
    )
    hcrc = zlib.crc32(hdr_zero) & 0xFFFFFFFF
    hdr = struct.pack(
        ">IIIIIIIBBBB32s", 0x27051956, hcrc, 0, len(body), 0, 0, dcrc, 0, 0, 6, 0, b"armbian_boot"
    )

    with open(output_path, "wb") as f:
        f.write(hdr + body)
    print(f"Generated {output_path} ({len(hdr + body)} bytes) for mmc {mmc_dev}:1, UUID={root_uuid}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build U-Boot boot.scr for Amlogic S905X")
    parser.add_argument("--mmc", type=int, default=1, help="U-Boot MMC device index (1 for r3300l eMMC, 2 for p212 USB U-Boot eMMC)")
    parser.add_argument("--uuid", required=True, help="Root filesystem ext4 UUID")
    parser.add_argument("-o", "--output", default="boot.scr", help="Output boot.scr path")
    args = parser.parse_args()
    build_boot_scr(args.mmc, args.uuid, args.output)
