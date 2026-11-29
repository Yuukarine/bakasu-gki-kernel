#!/usr/bin/env python3
"""Extract real CRCs from a pinned Google STG/XML; names-only lists are never ABI proof."""
import argparse
import hashlib
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET


def extract(data):
    text = data.decode('utf-8')
    if text.lstrip().startswith('<abi-corpus'):
        rows = ET.fromstring(text).findall('.//elf-symbol')
        symbols = {}
        for row in rows:
            name, crc = row.get('name'), row.get('crc')
            if row.get('is-defined') != 'yes' or not name or not crc or not re.fullmatch('0x[0-9a-fA-F]{1,8}', crc):
                raise ValueError('incomplete Google XML exported symbol/CRC record')
            if name in symbols:
                raise ValueError('duplicate Google XML symbol: ' + name)
            symbols[name] = int(crc, 16)
        if not symbols:
            raise ValueError('Google XML has no ELF exports with CRCs')
        return ''.join(f'0x{value:08x}\t{name}\tgoogle-kmi\tEXPORT_SYMBOL\n'
                       for name, value in sorted(symbols.items()))
    blocks = re.findall(r'^elf_symbol \{\n(.*?)^\}', text, re.M | re.S)
    if not blocks:
        raise ValueError('Google STG elf_symbol records with CRCs required; not a name list')
    symbols = {}
    for block in blocks:
        name = re.search(r'^  name: "([A-Za-z0-9_.$]+)"$', block, re.M)
        crc = re.search(r'^  crc: (0x[0-9a-fA-F]{1,8})$', block, re.M)
        if '  is_defined: true' not in block or not name or not crc:
            raise ValueError('incomplete STG exported symbol/CRC record')
        symbol, value = name.group(1), int(crc.group(1), 16)
        if symbol in symbols:
            raise ValueError('duplicate STG symbol: ' + symbol)
        symbols[symbol] = value
    return ''.join(f'0x{value:08x}\t{name}\tgoogle-kmi\tEXPORT_SYMBOL\n'
                   for name, value in sorted(symbols.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', type=pathlib.Path, required=True)
    ap.add_argument('--url', required=True)
    ap.add_argument('--source-commit', required=True)
    ap.add_argument('--sha256', required=True)
    ap.add_argument('--output', type=pathlib.Path, required=True)
    ns = ap.parse_args()
    prefix = 'https://android.googlesource.com/kernel/common/+/' + ns.source_commit + '/'
    if not re.fullmatch('[0-9a-f]{40}', ns.source_commit) or not ns.url.startswith(prefix):
        raise ValueError('exact Google source commit URL required')
    data = ns.input.read_bytes()
    if hashlib.sha256(data).hexdigest() != ns.sha256:
        raise ValueError('Google ABI input hash mismatch')
    table = extract(data).encode()
    ns.output.mkdir(parents=True, exist_ok=True)
    (ns.output / 'stock.symvers').write_bytes(table)
    provenance = dict(source_commit=ns.source_commit, url=ns.url, abi_reference_sha256=ns.sha256,
                      derived_symvers_sha256=hashlib.sha256(table).hexdigest(), symbols=len(table.splitlines()),
                      method='Defined Google ELF symbol records and their explicit CRC fields; no candidate inputs')
    (ns.output / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    print('GOOGLE ABI ENROLLMENT: PASS symbols=' + str(provenance['symbols']))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, ET.ParseError) as error:
        print('GOOGLE ABI ENROLLMENT: FAIL: ' + str(error), file=sys.stderr)
        sys.exit(1)
