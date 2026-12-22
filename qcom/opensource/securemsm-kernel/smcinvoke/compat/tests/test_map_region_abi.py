#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compile the real mapping-info declaration and predicate as host tests."""

import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest


class MapRegionAbiTest(unittest.TestCase):
    source_path = Path(__file__).resolve().parents[1] / "smcinvoke.c"

    @classmethod
    def setUpClass(cls):
        source = cls.source_path.read_text()
        function = source.split(
            "static int32_t smcinvoke_process_map_mem_region_req(", 1
        )[1].split("\nstatic ", 1)[0]
        declaration = re.search(
            r"struct\s*\{[^}]+\}\s*(?:__packed\s+)?\*ob\s*=\s*NULL;",
            function,
        )
        predicate = re.search(
            r'if\s*\((.*?)\)\s*\{\s*pr_err\("Invalid counts received '
            r'for mapping mem obj\\n"\);',
            function,
            re.DOTALL,
        )
        if declaration is None or predicate is None:
            raise ValueError("Cannot extract map-region declaration/predicate")
        cls.declaration = declaration.group(0)
        cls.predicate = predicate.group(1)

    def compile_and_run(self, program):
        with tempfile.TemporaryDirectory(prefix="smcinvoke-abi-") as directory:
            path = Path(directory)
            source = path / "test.c"
            executable = path / "test"
            source.write_text(
                "#include <stddef.h>\n"
                "#include <stdint.h>\n"
                "#include <stdio.h>\n"
                "#define __packed __attribute__((__packed__))\n"
                "#define OBJECT_COUNTS_PACK(bi, bo, oi, oo) "
                "((bi) | ((bo) << 4) | ((oi) << 8) | ((oo) << 12))\n"
                + program
            )
            compiler = shlex.split(os.environ.get("CC", "cc"))
            compiled = subprocess.run(
                compiler
                + [
                    "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                    str(source), "-o", str(executable),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run(
                [str(executable)], capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_layout(self):
        self.compile_and_run(
            "int main(void) {\n"
            + self.declaration
            + "\n"
            '_Static_assert(sizeof(void *) == 8, "Run on an LP64 host");\n'
            '_Static_assert(sizeof(*ob) == 20, "QTEE mapping-info is 20 bytes");\n'
            '_Static_assert(offsetof(__typeof__(*ob), p_addr) == 0, "p_addr");\n'
            '_Static_assert(offsetof(__typeof__(*ob), len) == 8, "len");\n'
            '_Static_assert(offsetof(__typeof__(*ob), perms) == 16, "perms");\n'
            "return 0;\n}\n"
        )

    def test_descriptor_validation(self):
        self.compile_and_run(
            "static int rejected(uint32_t counts, uint32_t offset, "
            "uint32_t size, size_t buf_len) {\n"
            + self.declaration
            + "\n"
            "struct metadata {\n"
            "    struct { uint32_t counts; } hdr;\n"
            "    struct { struct { uint32_t offset, size; } b; } args[1];\n"
            "} request = { .hdr.counts = counts, "
            ".args[0].b = { offset, size } };\n"
            "struct metadata *msg = &request;\n"
            "return ("
            + self.predicate
            + ");\n}\n"
            "int main(void) {\n"
            "    const struct {\n"
            "        uint32_t counts, offset, size;\n"
            "        size_t total;\n"
            "        int reject;\n"
            "    } cases[] = {\n"
            "        {0x1110, 40, 20, 4096, 0},\n"
            "        {0x1110, 40, 24, 4096, 0},\n"
            "        {0x1110, 40, 0, 4096, 1},\n"
            "        {0x1110, 40, 19, 4096, 1},\n"
            "        {0x1110, 4076, 20, 4096, 0},\n"
            "        {0x1110, 4077, 20, 4096, 1},\n"
            "        {0x1110, 4097, 20, 4096, 1},\n"
            "        {0x1110, UINT32_MAX, 20, 4096, 1},\n"
            "        {0x1110, 40, UINT32_MAX, 4096, 1},\n"
            "        {0x1110, 40, 20, 32, 1},\n"
            "        {0x1110, 0, 20, 0, 1},\n"
            "        {0, 40, 20, 4096, 1},\n"
            "        {0x110, 40, 20, 4096, 1},\n"
            "    };\n"
            "    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {\n"
            "        int actual = !!rejected(cases[i].counts, cases[i].offset,\n"
            "                                cases[i].size, cases[i].total);\n"
            "        if (actual != cases[i].reject) {\n"
            '            fprintf(stderr, "case %zu: rejected=%d expected=%d\\n",\n'
            "                    i, actual, cases[i].reject);\n"
            "            return 1;\n"
            "        }\n"
            "    }\n"
            "    return 0;\n}\n"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=MapRegionAbiTest.source_path)
    args, remaining = parser.parse_known_args()
    MapRegionAbiTest.source_path = args.source
    unittest.main(argv=[__file__] + remaining)
