#!/usr/bin/env python3
"""Apply the pinned AOSP GKI link-time optimisation mode to a config."""
import argparse
import pathlib
import re
import sys

LTO_KEYS = ("CONFIG_LTO_NONE", "CONFIG_LTO_CLANG_FULL", "CONFIG_LTO_CLANG_THIN")


def read_values(path):
    values = {}
    for line in pathlib.Path(path).read_text().splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            values[line[2:-11]] = "n"
    return values


def set_choice(path, mode="thin"):
    if mode != "thin":
        raise ValueError("AOSP GKI currently permits only lto_mode: thin")
    text = pathlib.Path(path).read_text()
    text = re.sub(r"^# AOSP Kleaf lto=thin \(normalized before olddefconfig\)\n?", "", text, flags=re.MULTILINE)
    for key in LTO_KEYS:
        text = re.sub(rf"^CONFIG_{key[7:]}=.*\n?", "", text, flags=re.MULTILINE)
        text = re.sub(rf"^# {key} is not set\n?", "", text, flags=re.MULTILINE)
    if text and not text.endswith("\n"):
        text += "\n"
    text += "# AOSP Kleaf lto=thin (normalized before olddefconfig)\n"
    text += "# CONFIG_LTO_NONE is not set\n"
    text += "# CONFIG_LTO_CLANG_FULL is not set\n"
    text += "CONFIG_LTO_CLANG_THIN=y\n"
    pathlib.Path(path).write_text(text)


def verify(path, mode="thin"):
    values = read_values(path)
    expected = {"CONFIG_LTO_NONE": "n", "CONFIG_LTO_CLANG_FULL": "n", "CONFIG_LTO_CLANG_THIN": "y"}
    if mode != "thin":
        raise ValueError("AOSP GKI currently permits only lto_mode: thin")
    for key, value in expected.items():
        actual = values.get(key, "n")
        if actual != value:
            context = ", ".join(f"{name}={values.get(name, 'n')}" for name in
                                 ("CONFIG_HAS_LTO_CLANG", "CONFIG_CC_IS_CLANG",
                                  "CONFIG_LD_IS_LLD", "CONFIG_ARCH_SUPPORTS_LTO_CLANG",
                                  "CONFIG_ARCH_SUPPORTS_LTO_CLANG_THIN", "CONFIG_FTRACE_MCOUNT_USE_RECORDMCOUNT",
                                  "CONFIG_GCOV_KERNEL", "CONFIG_KASAN", "CONFIG_KASAN_HW_TAGS"))
            raise ValueError(f"{key}: expected={value} actual={actual} ({context})")
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=pathlib.Path)
    parser.add_argument("--mode", default="thin")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        verify(args.config, args.mode)
    else:
        set_choice(args.config, args.mode)
        verify(args.config, args.mode)
    print(f"AOSP LTO: PASS (mode={args.mode}, config={args.config})")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"AOSP LTO: FAIL: {error}", file=sys.stderr)
        sys.exit(1)
