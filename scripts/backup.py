import sqlite3,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);
if not src.is_file() or dst.exists():raise SystemExit('Source missing or destination exists')
with sqlite3.connect(str(src)) as s,sqlite3.connect(str(dst)) as d:s.backup(d)
