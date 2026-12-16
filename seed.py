from datetime import datetime,timedelta,timezone
import json
from sqlalchemy.orm import Session
from app.database import engine
from app.models import TrackedPackage, RawSignal, IncidentAdvisory
from app.services.cache import invalidate_summary

now=datetime.now(timezone.utc)
with Session(engine) as db:
    for owner, name, status, ms, minutes in [
        ('rany2','edge-tts','breaking',246,2),
        ('tiangolo','fastapi','healthy',84,4),
        ('encode','httpx','healthy',117,6),
        ('celery','celery','degraded',831,8),
    ]:
        url=f'https://pypi.org/pypi/{name}/json'
        checked=now-timedelta(minutes=minutes)
        pkg=TrackedPackage(name=name,repo_owner=owner,repo_name=name,health_status=status,canary_url=url,last_checked_at=checked)
        db.add(pkg)
        db.flush()
        for j in range(12+minutes):
            code=503 if status=='degraded' and not j else 200
            db.add(RawSignal(package_id=pkg.id,source_type='canary',external_id=f'demo:{name}:{j}',title=f'HTTP {code}',url=url,
              body=json.dumps(dict(status_code=code,latency_ms=ms+(j*11)%31)),created_at=checked-timedelta(minutes=j*15)))
        if name=='edge-tts':
            issue='https://github.com/rany2/edge-tts/issues/'
            for n,title in [(286,'403 error again'),(287,'WSServerHandshakeError: 403'),(290,'403 error is back')]:
                db.add(RawSignal(package_id=pkg.id,source_type='issue',external_id=f'demo:{n}',title=title,url=issue+str(n),created_at=checked-timedelta(minutes=291-n)))
            db.add(IncidentAdvisory(package_id=pkg.id,severity='breaking',title='Speech synthesis fails with HTTP 403',
                root_cause='The speech service rejected WebSocket handshakes on 6.1.14. The maintainer recommended upgrading to 6.1.16 for this incident.',
                before_code='edge-tts==6.1.14',after_code='edge-tts==6.1.16',alternatives=['gTTS','pyttsx3'],
                source_urls=[issue+'286#issuecomment-2465234328',issue+'290'],detected_at=checked))
    db.commit()
invalidate_summary()
