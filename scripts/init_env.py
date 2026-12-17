from pathlib import Path
import secrets
p=Path('.env')
if p.exists():raise SystemExit('Refusing to overwrite .env')
p.write_text('\n'.join(f'SYSTEMSIQ_{r}_TOKEN={secrets.token_urlsafe(32)}' for r in ('ADMIN','ENGINEER','REVIEWER','VIEWER'))+'\nSYSTEMSIQ_ARTIFACT_KEY='+secrets.token_urlsafe(48)+'\nSYSTEMSIQ_DB=data/systemsiq.db\n');p.chmod(0o600)
print('Created .env; keep private.')
