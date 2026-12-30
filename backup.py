"""Create a consistent SQLite snapshot, even if WAL mode is enabled."""
import sqlite3, sys
from pathlib import Path
from datetime import datetime
from app import DB
src=Path(DB).resolve()
out=Path(sys.argv[1] if len(sys.argv)>1 else 'backups').resolve()
out.mkdir(parents=True,exist_ok=True)
dest=out/('revenueguard-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.db')
with sqlite3.connect(src) as s, sqlite3.connect(dest) as d:
    s.backup(d)
    result=d.execute('PRAGMA integrity_check').fetchone()[0]
    if result!='ok': raise RuntimeError(result)
print('Verified backup:',dest)
