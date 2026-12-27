"""Writes a copy of the APK that also starts on GitHub's Intel emulator; the copy is only for that test.

    python3 emulator-copy.py <app.apk> <copy.apk>

The APK holds libraries for phones (ARM) only and loads them from inside the file. On an Intel emulator, React Native
then looks for Intel libraries and stops. This turns on android:extractNativeLibs, so Android unpacks the ARM libraries
at installation. Nothing else changes. The copy still has to be aligned and signed.
"""

import struct
import sys
import zipfile

EXTRACT_NATIVE_LIBS = 0x010104EA
RESOURCE_MAP, START_ELEMENT = 0x0180, 0x0102


def unpack_libraries(manifest: bytes) -> bytes:
    data = bytearray(manifest)
    position, attribute, changed = 8, None, 0
    while position < len(data):
        kind, header, size = struct.unpack_from("<HHI", data, position)
        if kind == RESOURCE_MAP:
            ids = struct.unpack_from(f"<{(size - header) // 4}I", data, position + header)
            attribute = ids.index(EXTRACT_NATIVE_LIBS)
        elif kind == START_ELEMENT:
            start, length, count = struct.unpack_from("<HHH", data, position + 24)
            for number in range(count):
                entry = position + 16 + start + number * length
                if struct.unpack_from("<I", data, entry + 4)[0] == attribute:
                    struct.pack_into("<I", data, entry + 16, 0xFFFFFFFF)  # true
                    changed += 1
        position += size
    if changed != 1:
        raise SystemExit(f"expected extractNativeLibs once in the manifest, found it {changed} times")
    return bytes(data)


source, copy = sys.argv[1:]
with zipfile.ZipFile(source) as old, zipfile.ZipFile(copy, "w") as new:
    for item in old.infolist():
        content = old.read(item)
        if item.filename == "AndroidManifest.xml":
            content = unpack_libraries(content)
        new.writestr(item, content, compress_type=item.compress_type)
