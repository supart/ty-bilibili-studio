"""Build local narration, storyboard, subtitles and a private playback sheet from one script."""
import argparse
import csv
from html import escape
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import subtitle_tools as sub

FIELDS = ('question', 'action', 'evidence', 'limit', 'check')


def required(item, key):
    if not isinstance(item, dict) or not isinstance(item.get(key), str) or not item[key].strip():
        raise ValueError(f'缺少文字字段 {key}')
    return item[key].strip()


def seconds(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'无效时间 {value}')
    return float(value)


def sheet(data, supplied):
    duration = seconds(data['duration'])
    lines, beats, terms = data['lines'], data['beats'], data.get('terms', [])
    if not lines or not beats or duration <= 0:
        raise ValueError('请填入口播、观察任务和正数时长')
    if not isinstance(terms, list) or not all(isinstance(t, str) for t in terms):
        raise ValueError('terms 应为技术词数组')
    required(data, 'title')
    if data['scope'] not in ('整片','片段','试样') or data['timing'] not in ('估时','试读','实录'):
        raise ValueError('请注明交付范围和时码来源')
    tasks = {}
    for b in beats:
        n = b['first']
        if type(n) != int or not (max(tasks, default=0) < n <= len(lines)):
            raise ValueError('first 必须按顺序指向有效的起始句')
        tasks[n] = [required(b, k) for k in FIELDS]
    if 1 not in tasks:
        raise ValueError('首组观察任务请从第 1 句开始')
    rows, cues, prev = [], [], 0
    for i, line in enumerate(lines, 1):
        if i in tasks:
            group = i
        a, b = seconds(line['start']), seconds(line['end'])
        if not prev <= a < b <= duration:
            raise ValueError(f'第 {i} 句与相邻口播重叠或超出时长')
        prev = b
        spoken = required(line,'spoken')
        read = required(line,'read') if 'read' in line else spoken
        labels = [sub.clean_text(t, terms) for t in required(line,'caption').split('|')]
        if supplied is None:
            times = [a] + [a+seconds(t) for t in line.get('cuts',[])] + [b]
            if len(times) != len(labels)+1:
                raise ValueError(f'第 {i} 句需提供 {len(labels)-1} 个句内切点或使用 --cues')
            chunk = [dict(start=x,end=y,text=t) for x,y,t in zip(times,times[1:],labels)]
        else:
            chunk = supplied[len(cues):len(cues)+len(labels)]
            if [c['text'] for c in chunk] != labels:
                raise ValueError(f'第 {i} 句和已有字幕不一致，请核对版本或断句')
        for c in chunk:
            start,end = seconds(c['start']),seconds(c['end'])
            if start >= b or end <= a:
                raise ValueError(f'第 {i} 句与对应字幕不在同一时间段')
            cues.append(dict(start=round(start,2),end=round(end,2),text=c['text']))
        rows.append([i, a, b, read, spoken, '|'.join(labels), str(line.get('style','')), group, *tasks[group]])
    if supplied is not None and len(cues) != len(supplied):
        raise ValueError('已有字幕包含多余条目')
    errors = sub.validate_cues(cues, duration, terms)
    if errors:
        raise ValueError(' / '.join(errors))
    return rows, cues


def clock(t):
    return sub.srt_timestamp(t).replace(',', '.')


def safe_cell(value):
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
        return "'"+value
    return value


def build(src, out, existing):
    data = json.loads(src.read_text(encoding='utf-8-sig'))
    rows,cues = sheet(data, sub.read_cues(existing) if existing else None)
    title = data['title']
    note = f"{data['scope']} · {data['timing']} · {len(rows)} 句 · {len(cues)} 条字幕 · {data['duration']} 秒"
    reader = [title,note,'']
    blocks=[]
    for i,a,b,read,spoken,labels,style,group,q,action,evidence,limit,check in rows:
        if group == i:
            blocks.append(f'<h2>{escape(q)}</h2><p>{escape(action)}</p><details><summary>证据与自查</summary><p>依据　{escape(evidence)}</p><p>范围　{escape(limit)}</p><p>核对　{escape(check)}</p></details>')
        blocks.append(f'<button data-at="{a}" data-end="{b}"><time>{clock(a)}</time><span>{escape(read)}</span></button>')
        reader.append(f'{i:02}  {clock(a)} – {clock(b)}　{read}')
        if style:
            reader.append('    录音提示　'+style)
    reader.append(f"末句后余量　{data['duration']-rows[-1][2]:.3f} 秒")
    template=(Path(__file__).resolve().parents[1]/'assets'/'explainer-review.html').read_text(encoding='utf-8')
    html=template.replace('@@DURATION@@',str(seconds(data['duration']))).replace('@@CONTENT@@',
          '<h1>'+escape(title)+'</h1><small>'+escape(note)+'</small>'+''.join(blocks))
    files={'Dubbing.txt':'\n'.join(row[3] for row in rows)+'\n',
           'ReadAlong.txt':'\n'.join(reader)+'\n',
           'Review.html':html,
           'Captions.srt':sub.write_srt(cues),'Captions.ass':sub.write_ass(cues),
           'Captions.cues.json':json.dumps({'cues':cues},ensure_ascii=False,indent=2)}
    for name,parser in [('Captions.srt',sub.parse_srt),('Captions.ass',sub.parse_ass)]:
        actual = parser(files[name])
        for cue in actual:
            for k in ('start','end'):
                cue[k] = round(cue[k], 3)
        if actual != cues:
            raise ValueError(f'{name} 回读有差异，检查字幕字符及时间精度')
    out.mkdir(parents=True,exist_ok=False)
    for name,text in files.items():
        (out/name).write_text(text,encoding='utf-8' if name.endswith(('.json','.html')) else 'utf-8-sig')
    with (out/'Takes.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow('句序 入点秒 出点秒 读稿 试读发音 字幕 录音提示 组首句 问题 画面动作 依据 范围 自查'.split())
        writer.writerows([safe_cell(c) for c in row] for row in rows)
    print(note, ' 标题字数',len(title), ' 输出',out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('script',type=Path)
    p.add_argument('--out',type=Path,required=True,help='新建目录，避免覆盖上次成果')
    p.add_argument('--cues',type=Path,help='沿用已有同稿 SRT、ASS 或 cues JSON，精度百分之一秒')
    args=p.parse_args()
    try:
        build(args.script,args.out,args.cues)
    except (ValueError,KeyError,TypeError,OSError) as exc:
        p.error(str(exc))
