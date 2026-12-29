"""Fit an operating point on development probes and evaluate it once on unseen identities.

Input CSV contains pseudonymous identity, split, use and path. Probe photos
must contain one consenting adult, with reference and probe captures distinct.
No descriptors, paths, scores tied to identities or example images are emitted.
"""
import argparse
import base64
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from ai_engine import vision, audio


def evaluate_trials(trials, threshold, margin):
    score, gap, known, correct = trials.T
    accept = (score>=threshold) & (gap>=margin)
    target = known.astype(bool)
    right = correct.astype(bool)
    true_p = int((accept & target & right).sum())
    wrong = int((accept & target & ~right).sum())
    false_p = int((accept & ~target).sum())
    false_n = int((~accept & target).sum())
    true_n = int((~accept & ~target).sum())
    precision = true_p/max(1,true_p+wrong+false_p)
    recall = true_p/max(1,int(target.sum()))
    far = false_p/max(1,false_p+true_n)
    return dict(precision=precision,recall=recall,f1=2*precision*recall/max(1e-12,precision+recall),
                far=far,unknown_rejection=1-far,frr=false_n/max(1,int(target.sum())),
                wrong_id_rate=wrong/max(1,int(target.sum())),
                counts=dict(known_correct=true_p,wrong_id=wrong,unknown_accepted=false_p,
                            known_rejected=false_n,unknown_rejected=true_n))


def candidates(values):
    valid = np.unique(values[values>0])
    if not len(valid):
        raise ValueError("No separable positive operating point.")
    return np.unique(np.quantile(valid,np.linspace(0,1,min(len(valid),60))))


def fit(dev, max_far):
    best = None
    for threshold in candidates(dev[:,0]):
        for margin in candidates(dev[:,1]):
            m = evaluate_trials(dev,threshold,margin)
            if m["far"]>max_far or m["wrong_id_rate"]>max_far or not m["recall"]:
                continue
            choice=(m["recall"],m["precision"],threshold,margin)
            if not best or choice>best:
                best=choice
    if not best:
        raise ValueError("No operating point meets the requested error budget.")
    return best[2:]


def data(path, voice):
    sets={"dev":[], "test":[]}
    identities, fingerprints = {},set()
    with path.open(encoding="utf-8-sig") as source:
        for r in csv.DictReader(source):
            who,split,use=r["identity"],r["split"],r["use"]
            if not who or split not in sets or use not in ("ref","probe","unknown"):
                raise ValueError("Expected identity, split (dev/test) and use (ref/probe/unknown).")
            if identities.setdefault(who,split)!=split:
                raise ValueError("Identity overlap between splits.")
            raw=(path.parent/r["path"]).read_bytes()
            fingerprint=hashlib.sha256(raw).digest()
            if fingerprint in fingerprints:
                raise ValueError("A sample is reused.")
            fingerprints.add(fingerprint)
            b64=base64.b64encode(raw)
            try:
                vec=audio.embed(b64) if voice else vision.single(vision.decode(b64))["vector"]
            except ValueError:
                if use=="ref":
                    raise ValueError("Retake rejected reference samples.")
                vec=None
            sets[split].append((who,use,vec))
    return sets


def trials(rows):
    refs=defaultdict(list)
    for who,use,v in rows:
        if use=="ref":
            refs[who].append(v)
    if len(refs)<2 or any(len(r)!=3 for r in refs.values()):
        raise ValueError("Use exactly three references for each of at least two enrolled people per split.")
    results=[]
    for who,use,v in rows:
        if use=="ref":
            continue
        if (who in refs)!=(use=="probe"):
            raise ValueError("Check enrolled and unknown identities.")
        if v is None:
            results.append((-2,0,use=="probe",False))
            continue
        scores=vision.scores([v],refs)[0].clip(-1,1)
        top=np.argsort(scores)[-2:]
        results.append((scores[top[1]],scores[top[1]]-scores[top[0]],use=="probe",list(refs)[top[1]]==who))
    if {row[2] for row in results}!={False,True}:
        raise ValueError("Each split needs both known probes and unknown probes.")
    return np.asarray(results,dtype=float)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--max-far",required=True,type=float)
    parser.add_argument("--voice",action="store_true")
    args=parser.parse_args()
    if not 0<=args.max_far<1:
        parser.error("Specify a false-accept budget between zero and one.")
    sets=data(args.manifest,args.voice)
    dev=trials(sets["dev"])
    threshold,margin=fit(dev,args.max_far)
    test=trials(sets["test"])
    roc=[]
    for cutoff in np.r_[1.001,np.unique(test[:,0][test[:,0]>=-1])[::-1],-1]:
        point=evaluate_trials(test,cutoff,margin)
        roc.append(dict(threshold=cutoff,far=point["far"],true_id_rate=point["recall"],frr=point["frr"]))
    nearest=min(roc,key=lambda row:abs(row["far"]-row["frr"]))
    result=dict(version=audio.VERSION if args.voice else vision.VERSION,threshold=threshold,margin=margin,
                approved=False,dev=evaluate_trials(dev,threshold,margin),test=evaluate_trials(test,threshold,margin),
                quality_or_detection_rejections=int((test[:,0]==-2).sum()),
                approximate_eer=(nearest["far"]+nearest["frr"])/2,roc=roc)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
