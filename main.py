"""Exact minimum vertex cover for batches of graphs with at most 40 vertices.

Method
------
For every graph the answer is N - alpha, where alpha is the size of a
maximum independent set, computed exactly (never approximated) with a
bit-parallel branch and bound:

* Adjacency is one Python int per vertex; bit v of adj[u] is set exactly
  when the edge u-v exists.  Duplicate edge lines are harmless because
  adjacency is built with bitwise OR.
* Kernel reductions first: an isolated vertex is always in some maximum
  independent set, and so is a leaf (taking the leaf and discarding its
  only neighbour).  Both moves repeat until neither applies; trees and
  forests are finished by this step alone.
* When the remaining graph is sparse (average degree at most 9) its
  vertices are relabelled in ascending degree order and compacted, which
  makes the colouring below noticeably tighter on regular and sparse
  instances.
* The search itself is a maximum-clique branch and bound on the
  complement graph (a clique there is an independent set here), in the
  bit-parallel style: candidates are greedily coloured with bit
  operations -- each colour class is a clique of the original graph, so
  the colour numbers bound how many more vertices any branch can take --
  and branches are explored from the highest colour down, pruning as
  soon as the bound cannot beat the incumbent.  A greedy independent set
  (vertices in ascending degree order) seeds the incumbent.

Parsing is a single C-speed tokenisation of the whole input, with tokens
converted through a small lookup table (every input number is at most
1560), which beats int() conversion on dense batches.
"""

import os
import sys

BIT = [1 << i for i in range(64)]

# Every number in the input is at most 1560 (the largest possible edge-line
# count), so tokens convert through this table faster than through int().
_TOKEN = {str(i).encode(): i for i in range(1561)}


def _alpha(adj, n):
    """Exact maximum independent set size of the graph given by adj."""
    full = (1 << n) - 1
    mask = full
    taken = 0
    # Kernel reductions: take isolated vertices and leaves.
    while True:
        progress = False
        m = mask
        while m:
            b = m & -m
            if mask & b:
                nb = adj[b.bit_length() - 1] & mask
                if not nb:
                    taken += 1
                    mask &= ~b
                    progress = True
                elif nb & (nb - 1) == 0:
                    taken += 1
                    mask &= ~(b | nb)
                    progress = True
            m ^= b
        if not progress:
            break
    if not mask:
        return taken

    # Sparse remainder: relabel ascending by degree and compact indices.
    verts = []
    deg_sum = 0
    m = mask
    while m:
        b = m & -m
        v = b.bit_length() - 1
        d = (adj[v] & mask).bit_count()
        verts.append((d, v))
        deg_sum += d
        m ^= b
    k = len(verts)
    if k >= 16 and deg_sum <= 9 * k:
        verts.sort()
        pos = {}
        for i, (_, v) in enumerate(verts):
            pos[v] = i
        new_adj = [0] * k
        for i, (_, v) in enumerate(verts):
            mm = adj[v] & mask
            nm = 0
            while mm:
                b = mm & -mm
                nm |= 1 << pos[b.bit_length() - 1]
                mm ^= b
            new_adj[i] = nm
        adj = new_adj
        n = k
        mask = (1 << k) - 1
        full = mask

    # Greedy incumbent: ascending degree order, take what is still free.
    order = []
    m = mask
    while m:
        b = m & -m
        order.append(((adj[b.bit_length() - 1] & mask).bit_count(), b))
        m ^= b
    order.sort()
    chosen = 0
    lb = 0
    for _, b in order:
        if not adj[b.bit_length() - 1] & chosen:
            chosen |= b
            lb += 1
    best = [lb]

    # Complement adjacency: adjh[v] = vertices that may join v in an
    # independent set (everyone except v and its neighbours).
    adjh = [full ^ adj[v] ^ (1 << v) for v in range(n)]

    def expand(cur, cand, adj=adj, adjh=adjh, best=best):
        # Greedy colouring of the complement graph with bit operations.
        # Each colour class is a clique of the original graph, so a
        # vertex coloured c can extend the current set by at most c.
        order = []
        colors = []
        oappend = order.append
        cappend = colors.append
        uncolored = cand
        color = 0
        while uncolored:
            color += 1
            avail = uncolored
            while avail:
                b = avail & -avail
                v = b.bit_length() - 1
                oappend(v)
                cappend(color)
                uncolored ^= b
                avail &= adj[v]
        for i in range(len(order) - 1, -1, -1):
            if cur + colors[i] <= best[0]:
                return
            v = order[i]
            new_cand = cand & adjh[v]
            if new_cand:
                expand(cur + 1, new_cand)
            elif cur + 1 > best[0]:
                best[0] = cur + 1
            cand &= ~(1 << v)

    expand(0, mask)
    return taken + best[0]


def solve_batch(data):
    """Return the list of exact cover sizes for one input batch."""
    nums = list(map(_TOKEN.get, data.split()))
    if None in nums:  # a number outside the brief's bounds; parse plainly
        nums = list(map(int, data.split()))
    if not nums:
        return []
    pos = 1
    answers = []
    bit = BIT
    for _ in range(nums[0]):
        n = nums[pos]
        m = nums[pos + 1]
        pos += 2
        adj = [0] * n
        end = pos + 2 * m
        it = iter(nums[pos:end])
        pos = end
        for u, v in zip(it, it):
            adj[u] |= bit[v]
            adj[v] |= bit[u]
        if n == 0:
            answers.append(0)
        else:
            answers.append(n - _alpha(adj, n))
    return answers


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = []
    try:
        names = [x for x in os.listdir(in_dir) if x.endswith(".in")]
    except OSError:
        names = []
    if names:
        name = sorted(names)[0]
        with open(in_dir + "/" + name, "rb") as fh:
            data = fh.read()
        answers = solve_batch(data)
        out = out_dir + "/" + name[:-3] + ".out"
        with open(out, "w") as fh:
            fh.write("\n".join(map(str, answers)))
            if answers:
                fh.write("\n")
    else:
        # Local sample check only; grading always provides /input.
        data = sys.stdin.buffer.read()
        answers = solve_batch(data)
        sys.stdout.write("\n".join(map(str, answers)))
        if answers:
            sys.stdout.write("\n")


if __name__ == "__main__":
    main()
