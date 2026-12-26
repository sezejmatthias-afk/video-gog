"""Persistent, approved, bounded generation. No replay after an ambiguous POST."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation, ROUND_UP
from datetime import datetime
from threading import Event, Thread
import time
import project_store as db
import studio, services, wire

WORKERS=ThreadPoolExecutor(max_workers=4,thread_name_prefix='gog-shots')
EVENT=Event()
PENDING=set()
ACTIVE=set()


def amount(n):
    if n in (None,''): return None
    try:
        x=Decimal(str(n))
        if not x.is_finite() or not 0<=x<=1000000 or x.as_tuple().exponent < -4: raise ValueError()
    except (ValueError, InvalidOperation):
        raise db.UserError('金额请填写 0 到 100 万之间的数字，最多 4 位小数。')
    return x


def limits(body,rows,cfg):
    now=int(time.time())
    after=body.get('after') or 0
    if after: db.integer(after,now-30,now+31*86400,'排程时间')
    count=db.integer(body.get('parallel',1),1,4,'并发数')
    cap=amount(body.get('budget'))
    rate=amount(0 if cfg['protocol']=='Mock' else cfg.get('price'))
    price=None if rate is None else sum((rate*Decimal(str(r['seconds'])) for r in rows),Decimal(0)).quantize(Decimal('.01'),rounding=ROUND_UP)
    if rows and cap is not None and (price is None or price>cap):
        raise db.UserError('超出本批预算或服务单价未知，已阻止提交。请核对视频服务单价与本次上限。')
    return dict(after=after,parallel=count,autopoll=bool(body.get('autopoll') is True and cfg['protocol']!='Mock'),budget=str(cap) if cap is not None else '',
                price=str(rate) if rate is not None else '',estimate=str(price) if price is not None else '',
                when=datetime.fromtimestamp(after).strftime('%Y-%m-%d %H:%M:%S') if after else '立即')


def wake(pid):
    with db.LOCK: PENDING.add(pid)
    EVENT.set()


def check(p,j):
    cfg=j['provider_config']
    s=db.shot_for(p,j['shot'])
    if not wire.unchanged(cfg,services.get(cfg['id'])): raise db.UserError('服务配置已变化，请重新预检。')
    if s['locked'] or (s['approved'] and not j.get('approved_edit')): raise db.UserError('镜头已受保护。')
    if j['fingerprint']!=studio.fingerprint(p,'generate',j['shot']) or p['ratio']!=j['snapshot']['parameters']['ratio'] or p['fps']!=j['snapshot']['parameters']['fps']:
        raise db.UserError('镜头或规格已变化，已停止旧任务。')
    if p['policy'].get('pair') and j['snapshot']['parameters']['mode']=='首尾帧' and any(k in j['snapshot']['parameters']['extra'] for k in ('ratio','reference_audio')):
        raise db.UserError('首尾帧限制已变化。')


def run(p,j):
    import tasks
    try: tasks.execute(p,j)
    finally:
        with db.LOCK: ACTIVE.discard(j['id'])
        wake(p['id'])


def tick(pid):
    import tasks
    with db.LOCK:
        now=time.time()
        jobs=tasks.read_jobs(pid)
        waiting=[a for a in jobs if a['state'] in ('scheduled','queued') and a['kind']=='generate' and a.get('batch')]
        delay=20
        watch=[a for a in jobs if a['state']=='remote' and a.get('remote_id') and not a.get('restored_receipt')
               and (a.get('batch') or {}).get('autopoll') and a.get('poll_until',0)>now]
        for j in watch:
            if j.get('next_check',0)>now:
                delay=min(delay,j['next_check']-now)
                continue
            try:
                if not wire.unchanged(j['provider_config'],services.get(j['provider_config']['id'])): raise db.UserError('配置已变，请手动核对。')
                tasks.poll(pid,j['id'])
            except db.UserError as error:
                tasks.change_job(pid,j['id'],message=str(error),poll_until=0)
        if not waiting and not watch:
            PENDING.discard(pid)
            return 3600
        p=None
        for j in waiting:
            opts=j['batch']
            if opts['after']>now:
                delay=min(delay,opts['after']-now)
                continue
            if len(ACTIVE)>=4: break
            outstanding=sum(1 for a in jobs if a['kind']=='generate' and a.get('offer')==j['offer'] and
                        (a['state'] in ('running','remote') or a.get('uncertain') or (a['state']=='failed' and a.get('remote_id'))))
            if outstanding>=opts['parallel']: continue
            try:
                if j.get('attempted') or j.get('restored_receipt'): raise db.UserError('已尝试的任务不可重发。')
                if opts['after'] and now-opts['after']>21600: raise db.UserError('排程已过期超过 6 小时，请重新核准。')
                p=p or db.get(pid)
                check(p,j)
            except db.UserError as e:
                tasks.change_job(pid,j['id'],state='failed',message=str(e))
                continue
            j.update(state='running')
            tasks.change_job(pid,j['id'],state='running',message='已分配生成任务')
            ACTIVE.add(j['id'])
            WORKERS.submit(run,p,j)
        return max(.1,delay)


def monitor():
    while True:
        EVENT.clear()
        with db.LOCK: ids=list(PENDING)
        delay=3600
        for pid in ids:
            try: delay=min(delay,tick(pid))
            except Exception:
                import traceback
                traceback.print_exc()
                delay=min(delay,20)
        EVENT.wait(delay)


def start():
    Thread(target=monitor,name='gog-schedule',daemon=True).start()


def control(pid,body):
    import tasks
    with db.LOCK:
        p=db.get(pid)
        studio.check_rev(p,body)
        j=tasks.find_job(pid,body['job'])
        if j['kind']!='generate' or j.get('attempted') or j['state'] not in ('queued','scheduled') or not j.get('batch'):
            raise db.UserError('仅能取消尚未开始的生成。')
        tasks.change_job(pid,j['id'],state='cancelled',message='已在提交前取消')
        wake(pid)
        return dict(ok=True)
