# -*- coding: utf-8 -*-
"""AVP Emart PC build checker: compatibility rules run on user-entered specs; blanks stay unknown."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parent.parent / "apps" / "sevenseed" / "backend" / "static" / "avp-emart" / "pc-build.html"


def run(build):
    s = PAGE.read_text(encoding="utf-8")
    code = s[s.index("/* CHECK-START */"):s.index("/* CHECK-END */")]
    js = code + "\nconsole.log(JSON.stringify(checkBuild(" + json.dumps(build) + ")));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def levels(res, word):
    return [r["level"] for r in res if word.lower() in r["text"].lower()]


def test_empty_build_is_unknown_not_ok():
    res = run({})
    assert res and all(r["level"] == "unknown" for r in res)


def test_mismatches_are_caught():
    res = run({"cpu": {"socket": "AM5", "mem_types": "DDR5", "tdp_w": "105", "igpu": "no"},
               "board": {"socket": "LGA 1700", "mem_type": "DDR4", "form_factor": "ATX", "ram_slots": "2", "max_ram_gb": "64", "m2_slots": "0"},
               "ram": {"mem_type": "DDR5", "modules": "4", "gb_per_module": "32"},
               "storage": {"interface": "M.2 NVMe"}, "psu": {"watts": "150"},
               "case": {"form_factors": "Micro-ATX, Mini-ITX", "max_cooler_mm": "150"},
               "cooler": {"sockets": "LGA1700", "height_mm": "160"}})
    bad = " ".join(r["text"] for r in res if r["level"] == "bad")
    for word in ("Socket mismatch", "Memory mismatch", "slot(s)", "Total memory", "does not fit", "Cooler 160", "does not list socket", "has none", "no display", "too small"):
        assert word.lower() in bad.lower(), word


def test_good_build_passes():
    res = run({"cpu": {"socket": "AM5", "mem_types": "DDR5", "tdp_w": "65", "igpu": "yes"},
               "board": {"socket": "am5", "mem_type": "DDR5", "form_factor": "Micro-ATX", "ram_slots": "4", "max_ram_gb": "192", "m2_slots": "2"},
               "ram": {"mem_type": "ddr5", "modules": "2", "gb_per_module": "16"},
               "gpu": {"length_mm": "300", "power_w": "200"}, "storage": {"interface": "M.2 NVMe"}, "psu": {"watts": "650"},
               "case": {"form_factors": "ATX, Micro-ATX", "max_gpu_mm": "330", "max_cooler_mm": "165"},
               "cooler": {"sockets": "AM4, AM5", "height_mm": "155"}})
    assert all(r["level"] == "ok" for r in res), [r for r in res if r["level"] != "ok"]
