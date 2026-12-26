"""Opt-in mix graph. Leave legacy audio levels untouched until enabled."""
import re
import project_store as db
import media


def filters(track,start,end):
    expr=[f"volume={0 if track['mute'] else track['volume']/100}"]
    if track['fade_in']: expr.append(f"afade=t=in:st={start}:d={track['fade_in']/1000}")
    if track['fade_out']: expr.append(f"afade=t=out:st={max(start,end-track['fade_out']/1000)}:d={track['fade_out']/1000}")
    return ','.join(expr)


def voice_windows(p,plan):
    spans=[]
    for row in plan:
        s=db.shot_for(p,row['shot'])
        if not s['voice']: continue
        t0=row['in']/p['fps']+s['voice_offset_ms']/1000
        trim=s.get('voice_trim_ms',0)/1000
        dur=min((s.get('voice_end_ms') or s['voice']['duration_ms'])/1000-trim,row['out']/p['fps']-t0)
        if dur<=0: continue
        path=db.file_path(p['id'],s['voice']['asset'])
        raw=media.run([media.FFMPEG,'-hide_banner','-ss',trim,'-i',path,'-t',dur,'-af',
            'silencedetect=noise=-40dB:d=0.2','-f','null','-'])
        first=0
        for kind,time in re.findall(r'silence_(start|end):\s*([0-9.]+)',raw.stderr):
            at=min(float(time),dur)
            if kind=='start' and at-first>.02: spans.append((t0+first,t0+at))
            if kind=='end': first=at
        if dur-first>.02: spans.append((t0+first,t0+dur))
    return spans


def graph(p,plan,duration,duck=None):
    cfg=p['mix']
    args=[]; chains=[]
    audios=['[0:a:0]']
    windows=voice_windows(p,plan) if (cfg.get('duck') if duck is None else duck) and not cfg['voice']['mute'] and cfg['voice']['volume'] else []
    for key in ('ambience','effect','music'):
        a=p.get(key)
        if not a or cfg[key]['mute']: continue
        path=db.file_path(p['id'],a['asset'])
        i=len(audios)
        args+=['-i',path]
        window=cfg if key=='music' else cfg[key]
        delay=window.get('offset',0)
        start=window.get('trim',0)/1000
        end=(window.get('end') or a['duration_ms'])/1000
        section=f'atrim=start={start}:end={end},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo'
        section+=f',adelay={delay}:all=1,'+filters(cfg[key],delay/1000,min(duration,delay/1000+end-start))
        if key=='music' and windows:
            gate='+'.join(f'between(t,{a:.4f},{b:.4f})' for a,b in windows)
            section+=f",volume=0.24:enable='{gate}'"
        chains.append(f'[{i}:a:0]{section}[a{i}]')
        audios.append(f'[a{i}]')
    if not chains: return ['-map','0:v:0','-map','0:a:0']
    chains.append(''.join(audios)+f'amix=inputs={len(audios)}:duration=first:normalize=0,alimiter=limit=0.95:level=false:latency=true[mix]')
    return args+['-filter_complex_threads','2','-filter_complex',';'.join(chains),'-map','0:v:0','-map','[mix]']


def audition(p,out,progress):
    from copy import deepcopy
    if not p['mix']: raise db.UserError('先启用混音。')
    q=deepcopy(p)
    # Reuse the audio under the picture, never submit a generation request.
    plan=db.timeline(q)
    names=[]
    for i,row in enumerate(plan):
        s=db.shot_for(q,row['shot'])
        v=db.active_variant(s)
        n=(row['out']-row['in'])/q['fps']
        path=out/f'track{i}.wav'
        names.append(f"file '{path.name}'")
        if s['voice'] or (v['audio'] and not s['mute']):
            voice=s['voice']
            src=db.file_path(q['id'],(voice or v)['asset'])
            seek=s.get('voice_trim_ms',0)/1000 if voice else s['start_ms']/1000
            args=['-ss',seek,'-i',src]
            delay=s['voice_offset_ms'] if voice else 0
            chain=f'adelay={delay}:all=1,'+filters(q['mix']['voice' if voice else 'source'],delay/1000,n)
            if voice and s.get('voice_end_ms'):
                chain=f"atrim=duration={s['voice_end_ms']/1000-seek},"+chain
        else:
            args=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo'];chain='anull'
        media.run([media.FFMPEG,'-v','error','-y',*args,'-af',chain+',apad','-t',n,'-ar',48000,'-ac',2,path])
    (out/'audio.txt').write_text('\n'.join(names),encoding='ascii')
    duration=plan[-1]['out']/q['fps']
    result={}
    for k,duck in [('before',False),('after',True)]:
        progress('生成对白避让试听 '+k)
        spec=graph(q,plan,duration,duck)
        spec.remove('-map');spec.remove('0:v:0')
        path=out/(k+'.m4a')
        media.run([media.FFMPEG,'-v','error','-y','-f','concat','-i','audio.txt',*spec,'-t',duration,'-c:a','aac','-b:a','192k',path],cwd=out)
        result[k]=media.relative(q,path)
    for file in out.glob('track*.wav'): file.unlink()
    return result
