"""Shortest Path Blitz: fastest solver.

Reads one case from /input/<id>.in and writes answers to
/output/<id>.out. For each query (s, t) the answer is the least total
weight of a directed s -> t path, or -1 when t is unreachable.

Method
------
Queries are grouped by source, so each distinct source costs one
single-source run no matter how many queries ask from it, and repeated
(s, t) pairs are answered from the same distance table. Each run
stops as soon as every distinct target of its source has been settled
(popped with its final distance); target membership is a bytearray
mark, and s == t queries are answered 0 without any search.

Engines (chosen per case / per source from the data):

* Dial's algorithm with a circular bucket array when the largest edge
  weight is at most 128. Pending distances always lie in
  [current, current + maxw], so maxw + 1 buckets suffice and every
  push/pop is a plain list append/pop -- no heap log factor, which is
  what many-ties (weights 0/1/2) graphs reward.

* Binary-heap Dijkstra otherwise. Heap entries start as (distance,
  node) tuples, which are cheapest while the frontier is narrow
  (chains, grids). Once the heap grows past 384 entries -- or the
  source itself has more than 384 out-edges -- entries switch to a
  single integer key (distance << 15) | node, whose comparisons are
  cheaper than tuple comparisons in a wide frontier. The switch is
  order-preserving, so the heap stays valid without re-heapifying.

Distance storage also adapts: with at most 24 distinct sources each
run gets a fresh [INF] * N list (C-speed allocation beats resetting
touched nodes when a run settles most of the graph). With more
sources, one distance list is shared and a per-node stamp marks
which source last set it, so hundreds of small searches pay neither
allocation nor clearing.

All arithmetic is exact integer arithmetic; weights up to 10^12 and
path totals past 2^53 stay precise. The cyclic garbage collector is
disabled: this is a short-lived batch program that builds no
reference cycles, and skipping collection scans is a measurable win.
"""

import gc
import os
from heapq import heappop, heappush

INF = 1 << 62
DIAL_MAXW = 128
HEAP_SWITCH = 384
STAMP_MIN_SOURCES = 24


def _heap_fresh(source, marks, adj, dist, remaining):
    dist[source] = 0
    push = heappush
    pop = heappop
    if len(adj[source]) > HEAP_SWITCH:
        heap = [source]
    else:
        heap = [(0, source)]
        while heap:
            d, u = pop(heap)
            if d != dist[u]:
                continue
            if marks[u]:
                remaining -= 1
                if remaining == 0:
                    return
            for v, w in adj[u]:
                nd = d + w
                if nd < dist[v]:
                    dist[v] = nd
                    push(heap, (nd, v))
            if len(heap) > HEAP_SWITCH:
                break
        else:
            return
        heap = [(d << 15) | u for d, u in heap]
    while heap:
        key = pop(heap)
        u = key & 32767
        d = key >> 15
        if d != dist[u]:
            continue
        if marks[u]:
            remaining -= 1
            if remaining == 0:
                return
        for v, w in adj[u]:
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                push(heap, (nd << 15) | v)


def _heap_stamp(source, marks, adj, dist, stamp, cur, remaining):
    dist[source] = 0
    stamp[source] = cur
    push = heappush
    pop = heappop
    if len(adj[source]) > HEAP_SWITCH:
        heap = [source]
    else:
        heap = [(0, source)]
        while heap:
            d, u = pop(heap)
            if d != dist[u]:
                continue
            if marks[u]:
                remaining -= 1
                if remaining == 0:
                    return
            for v, w in adj[u]:
                nd = d + w
                if stamp[v] != cur:
                    stamp[v] = cur
                    dist[v] = nd
                    push(heap, (nd, v))
                elif nd < dist[v]:
                    dist[v] = nd
                    push(heap, (nd, v))
            if len(heap) > HEAP_SWITCH:
                break
        else:
            return
        heap = [(d << 15) | u for d, u in heap]
    while heap:
        key = pop(heap)
        u = key & 32767
        d = key >> 15
        if d != dist[u]:
            continue
        if marks[u]:
            remaining -= 1
            if remaining == 0:
                return
        for v, w in adj[u]:
            nd = d + w
            if stamp[v] != cur:
                stamp[v] = cur
                dist[v] = nd
                push(heap, (nd << 15) | v)
            elif nd < dist[v]:
                dist[v] = nd
                push(heap, (nd << 15) | v)


def _dial_fresh(source, marks, adj, dist, remaining, maxw):
    size = maxw + 1
    buckets = [[] for _ in range(size)]
    dist[source] = 0
    buckets[0].append(source)
    pending = 1
    cur = 0
    idx = 0
    while pending:
        bucket = buckets[idx]
        while not bucket:
            cur += 1
            idx += 1
            if idx == size:
                idx = 0
            bucket = buckets[idx]
        while bucket:
            u = bucket.pop()
            pending -= 1
            if dist[u] != cur:
                continue
            if marks[u]:
                remaining -= 1
                if remaining == 0:
                    return
            for v, w in adj[u]:
                nd = cur + w
                if nd < dist[v]:
                    dist[v] = nd
                    j = idx + w
                    if j >= size:
                        j -= size
                    buckets[j].append(v)
                    pending += 1


def _dial_stamp(source, marks, adj, dist, stamp, cur, remaining, maxw):
    size = maxw + 1
    buckets = [[] for _ in range(size)]
    dist[source] = 0
    stamp[source] = cur
    buckets[0].append(source)
    pending = 1
    dcur = 0
    idx = 0
    while pending:
        bucket = buckets[idx]
        while not bucket:
            dcur += 1
            idx += 1
            if idx == size:
                idx = 0
            bucket = buckets[idx]
        while bucket:
            u = bucket.pop()
            pending -= 1
            if dist[u] != dcur:
                continue
            if marks[u]:
                remaining -= 1
                if remaining == 0:
                    return
            for v, w in adj[u]:
                nd = dcur + w
                if stamp[v] != cur:
                    stamp[v] = cur
                    dist[v] = nd
                    j = idx + w
                    if j >= size:
                        j -= size
                    buckets[j].append(v)
                    pending += 1
                elif nd < dist[v]:
                    dist[v] = nd
                    j = idx + w
                    if j >= size:
                        j -= size
                    buckets[j].append(v)
                    pending += 1


def solve(data):
    ints = list(map(int, data.split()))
    n = ints[0]
    m = ints[1]
    q = ints[2]
    answers = [-1] * q
    base = 3 + 3 * m
    groups = {}
    sources = ints[base:base + 2 * q:2]
    targets_all = ints[base + 1:base + 2 * q:2]
    for idx, (s, t) in enumerate(zip(sources, targets_all)):
        if s == t:
            answers[idx] = 0
        else:
            group = groups.get(s)
            if group is None:
                groups[s] = [idx]
            else:
                group.append(idx)
    del sources
    if groups and m:
        adj = [[] for _ in range(n)]
        us = ints[3:base:3]
        vs = ints[4:base:3]
        ws = ints[5:base:3]
        for u, v, w in zip(us, vs, ws):
            adj[u].append((v, w))
        maxw = max(ws)
        del us, vs, ws, ints
        marks = bytearray(n)
        use_dial = maxw <= DIAL_MAXW
        if len(groups) > STAMP_MIN_SOURCES:
            dist = [0] * n
            stamp = [0] * n
            cur = 0
            for source, idxs in groups.items():
                if not adj[source]:
                    continue
                targets = list({targets_all[i] for i in idxs})
                for t in targets:
                    marks[t] = 1
                cur += 1
                if use_dial:
                    _dial_stamp(source, marks, adj, dist, stamp, cur,
                                len(targets), maxw)
                else:
                    _heap_stamp(source, marks, adj, dist, stamp, cur,
                                len(targets))
                for t in targets:
                    marks[t] = 0
                for i in idxs:
                    t = targets_all[i]
                    if stamp[t] == cur:
                        answers[i] = dist[t]
        else:
            for source, idxs in groups.items():
                if not adj[source]:
                    continue
                targets = list({targets_all[i] for i in idxs})
                for t in targets:
                    marks[t] = 1
                dist = [INF] * n
                if use_dial:
                    _dial_fresh(source, marks, adj, dist, len(targets), maxw)
                else:
                    _heap_fresh(source, marks, adj, dist, len(targets))
                for t in targets:
                    marks[t] = 0
                for i in idxs:
                    d = dist[targets_all[i]]
                    if d != INF:
                        answers[i] = d
    return "\n".join(map(str, answers))


def main():
    gc.disable()
    name = None
    for entry in os.listdir("/input"):
        if entry.endswith(".in"):
            name = entry
            break
    with open("/input/" + name, "rb") as fh:
        data = fh.read()
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open("/output/" + out_name, "w") as fh:
        fh.write(solve(data))
        fh.write("\n")


if __name__ == "__main__":
    main()
