"""Screen real UI screenshots with calibrated regions. Flags require a visual check.
Uses Pillow, numpy and scipy. Never alters the input images. All rectangles are
[left, top, right, bottom) in unscaled image pixels. Case files stay private.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

def load_image(path):
    path=Path(path)
    with Image.open(path) as picture:
        rgba=np.asarray(picture.convert("RGBA"))
    return rgba,dict(file=str(path),sha256=sha256(path.read_bytes()).hexdigest(),
                     size=[int(rgba.shape[1]),int(rgba.shape[0])])

def crop(im,rect):
    x,y,r,b=rect
    if not (0<=x<r<=im.shape[1] and 0<=y<b<=im.shape[0]):
        raise ValueError("Box is empty or outside the original image")
    return im[y:b,x:r]

def mask(im,c):
    rgb=im[...,:3].astype(np.int16)
    if "color" in c:
        sel=np.max(np.abs(rgb-np.array(c["color"])),axis=2)<=int(c["tolerance"])
    else:
        sel=(rgb.min(2)>=c["min_light"]) & (np.ptp(rgb,axis=2)<=c["max_chroma"])
    return sel & (im[...,3]>=c.get("min_alpha",170))

def corner(ink,c):
    # An upright closing bracket should have a foot wider than its stem.
    # Reverse vertically for an opening bracket with a top arm.
    if c.get("side","bottom")=="top":
        ink=ink[::-1]
    ys=np.flatnonzero(ink.any(1))
    if len(ys)<6:raise ValueError("No usable bracket in the supplied box")
    widths=ink[ys].sum(1)
    stem=float(np.median(widths[len(ys)//4:3*len(ys)//4]))
    arm=int(widths[-max(2,len(ys)//5):].max())
    span=int(ys[-1]-ys[0]+1)
    if span<0.42*ink.shape[0]:raise ValueError("Check the region and the ink threshold")
    ratio=arm/stem
    return dict(stem=stem,arm=arm,arm_over_stem=round(ratio,3),span=span),(
        ["missing_corner"] if ratio<c["min_ratio"] else [])

def line_weight(ink,c):
    # Compare like-for-like Han within one style. The cross-section is a
    # proxy for stroke weight. It cannot identify an exact font family.
    text=c["text"]
    widths=c["advances"]
    if len(text)!=len(widths) or any(x<=0 for x in widths) or sum(widths)!=ink.shape[1]:
        raise ValueError("One measured advance per character must cover the line exactly")
    start=0
    values=[]
    findings=[]
    for index,(char,w) in enumerate(zip(text,widths)):
        a=ink[:,start:start+w].astype(np.int16)
        start+=w
        if not "\u3400"<=char<="\u9fff":continue
        if a.sum()<5:
            findings.append("empty_cell_"+str(index))
            continue
        # Count contiguous ink runs in both directions, with a zero border.
        padded=np.pad(a,1)
        runs=sum(int((np.diff(padded,axis=d)>0).sum()) for d in (0,1))
        weight=2*int(a.sum())/runs
        values.append(dict(index=index,char=char,weight=round(weight,4)))
    if len(values)<8:raise ValueError("Need at least eight clear same-style Han cells")
    lo,hi=np.percentile([r["weight"] for r in values],[10,90])
    if hi/lo>c["max_spread"]:findings.append("stroke_weight_spread")
    return dict(p90_over_p10=round(hi/lo,3),cells=values),findings

def ink_radius(ink):
    d=ndimage.distance_transform_edt(ink)
    peaks=d[(d==ndimage.maximum_filter(d,size=5)) & (d>1)]
    if peaks.size<20 or ink.mean()<.005 or ink.mean()>.75:
        raise ValueError("Ambiguous title mask. Isolate the ink and use the same relative region")
    return float(np.median(peaks))/ink.shape[0]

def measure(c,folder):
    im,meta=load_image(folder/c["file"])
    b=c["rect"]
    ink=mask(crop(im,b),c)
    kind=c["kind"]
    if kind=="bracket":
        values,issues=corner(ink,c)
    elif kind=="han":
        values,issues=line_weight(ink,c)
    elif kind=="title":
        ref,src=load_image(folder/c["reference"])
        original=ink_radius(mask(crop(ref,c["reference_rect"]),c.get("reference_ink",c)))
        now=ink_radius(ink)
        values=dict(original=src,baseline=round(original,6),actual=round(now,6),ratio=round(now/original,4))
        issues=["title_weight_shift"] if abs(now/original-1)>c["max_relative_delta"] else []
    elif kind=="padding":
        y,x=np.nonzero(ink)
        if x.size==0:raise ValueError("No foreground in padding region")
        room=[int(x.min()),int(y.min()),int(ink.shape[1]-x.max()-1),int(ink.shape[0]-y.max()-1)]
        values=dict(clearance=room)
        issues=["tight_"+edge for edge,a,v in zip(("left","top","right","bottom"),room,c["min_clearance"],strict=True) if a<v]
    else:raise ValueError("Unknown metric "+kind)
    return dict(**meta,kind=kind,rect=b,metrics=values,findings=issues,
                result="review" if issues else "screened")

def audit(config,folder):
    if not config.get("cases"):raise ValueError("No frame checks supplied")
    out=[]
    for c in config["cases"]:
        record=dict(id=c["id"])
        try:record.update(measure(c,folder))
        except (OSError,ValueError,KeyError,TypeError,IndexError) as ex:
            record.update(result="inconclusive",error=str(ex))
        out.append(record)
    if len({r["id"] for r in out})!=len(out):raise ValueError("Duplicate case identifiers")
    rc=2 if any(r["result"]=="inconclusive" for r in out) else int(any(r["result"]=="review" for r in out))
    return dict(cases=out,exit_code=rc,visual_review_required=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config",type=Path)
    args=ap.parse_args()
    try:report=audit(json.loads(args.config.read_text("utf-8-sig")),args.config.resolve().parent)
    except (ValueError,KeyError,TypeError,OSError) as ex:
        report=dict(exit_code=2,error=str(ex),visual_review_required=True)
    print(json.dumps(report,ensure_ascii=False))
    return report["exit_code"]
if __name__=="__main__":raise SystemExit(main())
