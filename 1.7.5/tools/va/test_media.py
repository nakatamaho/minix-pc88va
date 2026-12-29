"""Negative checks for an i86 image and the D88 sector map. No ROMs needed."""
import struct
import unittest

from check_media import OUT, check_executables, unpack_disk
from media import layout
from i86_disk import readfs


class MediaTests(unittest.TestCase):
    def test_truncated_or_extended_image(self):
        image = (OUT/"cross/image").read_bytes()
        for bad in (image[:511], image[:-1], image + bytes(512)):
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                layout(bad)

    def test_non_i86_or_invalid_header(self):
        image = (OUT/"cross/image").read_bytes()
        # Offsets in the kernel a.out header following the 64-byte name.
        for field, offset, fmt, value in (
                ("magic", 0, "<H", 0), ("cpu", 3, "B", 0x10),
                ("header size", 4, "B", 48), ("text", 8, "<I", 65537),
                ("bss", 16, "<I", 65536), ("entry", 20, "<I", 1),
                ("total", 24, "<I", 0)):
            bad = bytearray(image)
            struct.pack_into(fmt, bad, 64 + offset, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                layout(bad)

    def test_invalid_d88(self):
        disk = (OUT/"minix.d88").read_bytes()
        with self.assertRaises(ValueError):
            unpack_disk(disk[:-1])
        # Media type, track pointer, sector ID, density and data length.
        for offset in (0x1b, 0x20, 0x2b2, 0x2b6, 0x2be):
            bad = bytearray(disk)
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                unpack_disk(bad)

    def test_other_cpu_in_user_command(self):
        files = readfs((OUT/"minix.img").read_bytes())
        node = files["usr/bin/ed"]
        node.data = node.data[:3] + b"\x10" + node.data[4:]  # A_I80386
        with self.assertRaisesRegex(ValueError, "usr/bin/ed"):
            check_executables(files)


if __name__ == "__main__":
    unittest.main()
