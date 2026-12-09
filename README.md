# Shortest Path Blitz: Fastest Solver Wins

[![make.fun · u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/koejanvok-oss/shortest-path-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/koejanvok-oss/shortest-path-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Entry for the make.fun bounty
[Shortest Path Blitz: Fastest Solver Wins](https://make.fun/c/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6).

`main.py` (Python 3.13, standard library only) reads one case from
`/input/<id>.in` — `N M Q`, then `M` directed edges `u v w`, then `Q`
queries `s t` — and writes to `/output/<id>.out` the exact least total
weight of a directed `s -> t` path per query, or `-1` when `t` is
unreachable from `s` (`s == t` answers `0`). All arithmetic is exact
integer arithmetic, so totals past 2^53 stay precise.

## Algorithm

Queries are grouped by source, so each distinct source costs one
single-source run and repeated `(s, t)` pairs share one distance
table. Each run stops as soon as every distinct target of its source
is settled; target membership is a bytearray mark.

- **Dial's algorithm** with a circular bucket array of `maxw + 1`
  buckets when the largest edge weight is at most 128: pending
  distances always lie in `[current, current + maxw]`, so pushes and
  pops are plain list operations with no heap log factor.
- **Binary-heap Dijkstra** otherwise. Entries start as
  `(distance, node)` tuples (cheapest for narrow frontiers) and
  switch to single integer keys `(distance << 15) | node` once the
  heap passes 384 entries or the source has over 384 out-edges
  (cheaper comparisons in wide frontiers); the switch preserves heap
  order.
- **Distance storage adapts to the source count**: a fresh
  `[INF] * N` list per source when there are at most 24 sources, and
  one shared distance list with per-node source stamps when there are
  more, so hundreds of small searches pay neither allocation nor
  clearing.
- Input is parsed in one `map(int, data.split())` pass; adjacency is
  built from strided slices. The cyclic garbage collector is
  disabled (short-lived batch program, no reference cycles).

## How to run

    python3 main.py

Reads the single `.in` file in `/input/` and writes the matching
`.out` file in `/output/`.

## License

MIT — see `LICENSE`.
