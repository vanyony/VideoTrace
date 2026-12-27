"""Local frame and source-time measurements. Scores never enter the scanner."""
import itertools



import numpy as np

WIDTH, HEIGHT = 480, 270
# Ignore the external subtitle strip when locating unexpected motion.
ACTIVE = 240


def runs(flags, minimum):
    start = 0
    for value, items in itertools.groupby(flags):
        stop = start + sum(1 for _ in items)
        if value and stop-start >= minimum:
            yield start, stop
        start = stop


def source_spans(rows, count, source_count=None, fps=24, source_fps=24):
    """Detect forward-playback anomalies. Holds and speed are observations, not failures."""
    groups = []
    for frame, index in rows:
        if not 0 <= frame < count or index < 0 or (source_count is not None and index >= source_count):
            raise ValueError('Source or output index outside the timeline')
        if groups and frame <= groups[-1][-1][0]:
            raise ValueError('Expected one source per frame in increasing order')
        if not groups or groups[-1][-1][0]+1 != frame:
            groups.append([])
        groups[-1].append((frame, index))
    result = []
    for group in groups:
        indexes = [x[1] for x in group]
        delta = np.diff(indexes)
        rate = (indexes[-1]-indexes[0])*fps/(source_fps*max(1,len(group)-1))
        hold = max(sum(1 for _ in g) for _,g in itertools.groupby(indexes))
        result.append(dict(first=group[0][0],last=group[-1][0],sourceFirst=indexes[0],
                           sourceLast=indexes[-1],unique=len(set(indexes)),longestHold=hold,
                           backwards=int(np.sum(delta<0)),speed=round(rate,3)))
    return result


def frame_metrics(gray, prev):
    active = gray[:ACTIVE]
    delta = np.abs(active-prev[:ACTIVE])>22
    # Six horizontal bands: a thin line appearing in one band may be invisible to a global average.
    tiles = delta.reshape(6,40,WIDTH)
    spread = (tiles.sum(axis=1)>=2).mean(axis=1)
    ratio = tiles.mean(axis=(1,2))
    return float(delta.mean()),spread,ratio


def scan_frames(stream, fps, count):
    changes, spans, ratios, black, snapshots = [], [], [], [], []
    for i,gray in enumerate(stream):
        if gray.shape!=(HEIGHT,WIDTH):
            raise ValueError('Unexpected analysis dimensions')
        gray=gray.astype(np.int16)
        step,w,r=frame_metrics(gray,prev if i else gray)
        changes.append(step)
        spans.append(w)
        ratios.append(r)
        black.append(float((gray[:ACTIVE]<9).mean())>.995)
        if i%fps==fps//2:
            snapshots.append((i,gray[:ACTIVE].copy()))
        prev=gray
    if len(changes)!=count:
        raise ValueError(f'Incomplete video: {len(changes)}/{count} frames')
    changes=np.array(changes)
    spans=np.array(spans)
    ratios=np.array(ratios)
    candidates=[]
    for i in range(1,count):
        j=int(np.argmax(spans[i]))
        extent=float(spans[i,j])
        if extent<.22 and changes[i]<.12:
            continue
        window=spans[max(0,i-6):i+7,j]
        excess=extent-float(np.median(window))
        if excess<.18 and changes[i]<.12:
            continue
        candidates.append(dict(frame=i,band=j+1,width=round(extent,3),
                               changed=round(float(changes[i]),4),bandChange=round(float(ratios[i,j]),4),
                               excess=round(excess,3)))
    def top(events,key,limit):
        selected=[]
        for event in sorted(events,key=key,reverse=True):
            if all(abs(old['frame']-event['frame'])>=fps for old in selected):
                selected.append(event)
                if len(selected)==limit:
                    break
        return selected
    jumps=top(candidates,lambda x:x['excess']*(1-x['changed']),4)
    # A textured but static block alongside movement can indicate a stale label.
    stationary=[]
    for (i,start),(j,end) in zip(snapshots,snapshots[2:]):
        moving=np.abs(start-end)>20
        if moving.mean()<.003: continue
        for col in range(3):
            for row in range(3):
                tile=np.s_[80*row:80*(row+1),160*col:160*(col+1)]
                contrast=float((np.abs(np.diff(start[tile],axis=1))>45).mean())
                if contrast>.012 and moving[tile].mean()<.0008:
                    stationary.append(dict(frame=i,last=j,row=row+1,col=col+1,
                                           contrast=round(contrast,4)))
    return dict(frames=count,fps=fps,jumps=jumps,
                stationary=top(stationary,lambda x:x['contrast'],3),
                dark=list(runs(black,max(1,fps//6))),
                still=[(max(0,a-1),b) for a,b in runs(changes<.00025,2*fps)],
                changes=[round(float(x),5) for x in changes])



