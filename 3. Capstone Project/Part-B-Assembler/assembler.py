#!/usr/bin/env python3
"""Two-pass Hack assembler. Extra feature for K mod 3 = 1:
reports invalid instructions with original source line numbers and warns on duplicate labels."""
import argparse
import re
import sys
from pathlib import Path

PREDEFINED = {
    "SP": 0, "LCL": 1, "ARG": 2, "THIS": 3, "THAT": 4,
    "SCREEN": 16384, "KBD": 24576,
}
for i in range(16):
    PREDEFINED[f"R{i}"] = i

COMP = {
    "0":"0101010", "1":"0111111", "-1":"0111010",
    "D":"0001100", "A":"0110000", "M":"1110000",
    "!D":"0001101", "!A":"0110001", "!M":"1110001",
    "-D":"0001111", "-A":"0110011", "-M":"1110011",
    "D+1":"0011111", "A+1":"0110111", "M+1":"1110111",
    "D-1":"0001110", "A-1":"0110010", "M-1":"1110010",
    "D+A":"0000010", "D+M":"1000010",
    "D-A":"0010011", "D-M":"1010011",
    "A-D":"0000111", "M-D":"1000111",
    "D&A":"0000000", "D&M":"1000000",
    "D|A":"0010101", "D|M":"1010101",
}
DEST = {"":"000","M":"001","D":"010","MD":"011","A":"100",
        "AM":"101","AD":"110","AMD":"111"}
JUMP = {"":"000","JGT":"001","JEQ":"010","JGE":"011",
        "JLT":"100","JNE":"101","JLE":"110","JMP":"111"}
SYMBOL_RE = re.compile(r"^[A-Za-z_.$:][\w.$:]*$")

def clean_source(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line_no, raw in enumerate(f, 1):
            code = raw.split("//", 1)[0].strip()
            if code:
                rows.append((line_no, re.sub(r"\s+", "", code)))
    return rows

def assemble(source_path, output_path, symbols_path):
    rows = clean_source(source_path)
    symbols = dict(PREDEFINED)
    rom = 0
    errors = []
    # Pass 1: labels.
    for line_no, line in rows:
        if line.startswith("(") and line.endswith(")"):
            label = line[1:-1]
            if not SYMBOL_RE.match(label):
                errors.append(f"Line {line_no}: invalid label")
            elif label in symbols and label not in PREDEFINED:
                print(f"Warning: Line {line_no}: duplicate label '{label}' (first address retained)")
            elif label in PREDEFINED:
                print(f"Warning: Line {line_no}: label '{label}' conflicts with predefined symbol")
            else:
                symbols[label] = rom
        else:
            rom += 1

    next_variable = 16
    machine = []
    # Pass 2: encode instructions.
    for line_no, line in rows:
        if line.startswith("(") and line.endswith(")"):
            continue
        try:
            if line.startswith("@"):
                value = line[1:]
                if value.isdigit():
                    address = int(value)
                else:
                    if not SYMBOL_RE.match(value):
                        raise ValueError("invalid instruction")
                    if value not in symbols:
                        symbols[value] = next_variable
                        next_variable += 1
                    address = symbols[value]
                if not 0 <= address <= 32767:
                    raise ValueError("A-instruction address must be between 0 and 32767")
                machine.append(f"{address:016b}")
            else:
                if line.count("=") > 1 or line.count(";") > 1:
                    raise ValueError("invalid instruction")
                if ";" in line:
                    left, jump = line.split(";")
                else:
                    left, jump = line, ""
                if "=" in left:
                    dest, comp = left.split("=")
                else:
                    dest, comp = "", left
                if comp not in COMP or dest not in DEST or jump not in JUMP:
                    raise ValueError("invalid instruction")
                machine.append("111" + COMP[comp] + DEST[dest] + JUMP[jump])
        except ValueError as exc:
            msg = str(exc) or "invalid instruction"
            errors.append(f"Line {line_no}: {msg}")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return False

    Path(output_path).write_text("\n".join(machine) + "\n", encoding="utf-8")
    # Extra feature: symbol table export is NOT selected for K=97 (K mod 3 = 1).
    # Keep a symbols file for convenience; required feature is line-numbered errors + duplicate-label warnings.
    if symbols_path:
        Path(symbols_path).write_text(
            "\n".join(f"{name}={address}" for name, address in sorted(symbols.items(),
                      key=lambda item: (item[1], item[0]))) + "\n", encoding="utf-8")
    print(f"Assembly successful: {len(machine)} instructions -> {output_path}")
    return True

def main():
    parser = argparse.ArgumentParser(description="Hack assembler")
    parser.add_argument("input", help="input .asm file")
    parser.add_argument("-o", "--output", help="output .hack file")
    parser.add_argument("--symbols", default=None, help="optional symbol table output")
    args = parser.parse_args()
    out = args.output or str(Path(args.input).with_suffix(".hack"))
    ok = assemble(args.input, out, args.symbols)
    raise SystemExit(0 if ok else 1)

if __name__ == "__main__":
    main()
