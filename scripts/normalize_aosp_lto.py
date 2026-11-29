#!/usr/bin/env python3
"""Apply the pinned AOSP GKI link-time optimisation mode to a config."""
import argparse
import pathlib
import re
import sys
from gki_profiles import parse_config, profile, require

LTO_KEYS = ("CONFIG_LTO_NONE", "CONFIG_LTO_CLANG_FULL", "CONFIG_LTO_CLANG_THIN")


def read_values(path):
    return parse_config(path)


def choices(mode):
    if mode not in ('thin', 'none'):
        raise ValueError('unsupported AOSP LTO mode')
    return {"CONFIG_LTO_NONE": "y" if mode == 'none' else "n",
            "CONFIG_LTO_CLANG_FULL": "n", "CONFIG_LTO_CLANG_THIN": "y" if mode == 'thin' else "n"}


def set_choice(path, mode="thin"):
    expected = choices(mode)
    text = pathlib.Path(path).read_text()
    text = re.sub(r"^# AOSP Kleaf lto=(thin|none) \(normalized before olddefconfig\)\n?", "", text, flags=re.MULTILINE)
    for key in LTO_KEYS:
        text = re.sub(rf"^{key}=.*\n?", "", text, flags=re.MULTILINE)
        text = re.sub(rf"^# {key} is not set\n?", "", text, flags=re.MULTILINE)
    if text and not text.endswith("\n"):
        text += "\n"
    text += f"# AOSP Kleaf lto={mode} (normalized before olddefconfig)\n"
    text += ''.join(f'{key}=y\n' if value == 'y' else f'# {key} is not set\n'
                    for key, value in expected.items())
    pathlib.Path(path).write_text(text)


def verify(path, mode="thin"):
    values = read_values(path)
    expected = choices(mode)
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
    parser.add_argument("--profile", required=True, type=pathlib.Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    p = profile(args.profile)
    require(p['route'] == 'aosp' and p.get('lto_mode') in ('thin', 'none'),
            'LTO normalization requires an enrolled AOSP build-mode profile')
    mode = p['lto_mode']
    if args.check:
        verify(args.config, mode)
    else:
        set_choice(args.config, mode)
        verify(args.config, mode)
    print(f"AOSP LTO: PASS (mode={mode}, config={args.config})")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"AOSP LTO: FAIL: {error}", file=sys.stderr)
        sys.exit(1)
