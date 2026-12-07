"""Every inline <script> on every deployable page must at least parse.

A single unescaped apostrophe in a JS string once broke a whole page (Health
Camps) without any other test noticing. Uses Node to parse; skipped if absent.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "apps/sevenseed/backend/static"
SKIP_DIRS = {"_next", "static", "advance-site"}

CHECKER = r"""
const fs = require('fs');
const files = JSON.parse(fs.readFileSync(0, 'utf8'));
const bad = [];
for (const f of files) {
  const s = fs.readFileSync(f, 'utf8');
  const re = /<script(?![^>]*\bsrc=)([^>]*)>([\s\S]*?)<\/script>/gi;
  let m;
  while ((m = re.exec(s))) {
    const attrs = m[1].toLowerCase();
    if (/type\s*=\s*["']?(application\/(ld\+)?json|text\/(template|x-|babel|plain)|module|importmap)/.test(attrs)) continue;
    try { new Function(m[2]); }
    catch (e) { bad.push(f + ' (line ' + s.slice(0, m.index).split('\n').length + '): ' + e.message); }
  }
}
process.stdout.write(JSON.stringify(bad));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_inline_scripts_parse():
    files = [str(p) for p in STATIC.rglob("*.html")
             if not (set(p.relative_to(STATIC).parts[:-1]) & SKIP_DIRS)]
    out = subprocess.run(["node", "-e", CHECKER], input=json.dumps(files), capture_output=True,
                         text=True, timeout=300, encoding="utf-8")
    bad = json.loads(out.stdout or "[]")
    assert not bad, "\n".join(bad[:20])
