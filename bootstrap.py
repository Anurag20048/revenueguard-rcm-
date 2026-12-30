"""Create initial local administrator without echoing or storing plaintext password."""
import os, getpass
from app import db
with db() as c:
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='accounts'").fetchone()
    active=exists and c.execute("SELECT 1 FROM accounts WHERE role='admin' AND active=1").fetchone()
if not active:
    p=getpass.getpass('Choose a local admin password (12+ characters): ')
    if len(p)<12 or p!=getpass.getpass('Confirm password: '):
        raise SystemExit('Password too short or confirmation did not match.')
    os.environ['RCM_ADMIN_PASSWORD']=p
    from rcm_v2 import db
    # Existing disabled admin cannot be silently reactivated.
    with db() as c:
        if not c.execute("SELECT 1 FROM accounts WHERE role='admin' AND active=1").fetchone():
            raise SystemExit('No active administrator; use a verified recovery/backup process.')
else:
    import rcm_v2
print('Database ready. Run seed.bat separately for synthetic sample data.')
