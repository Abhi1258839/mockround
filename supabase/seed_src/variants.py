"""Five hand-written, verified problem variants for Phase 2 seed data.

Written in our own words (CLAUDE.md 8.1). Phase 3 replaces this with the /bank pipeline.
Each variant has a reference solution and a brute force. build_seed.py runs both on random
inputs, requires identical outputs, and computes the tricky inputs' expected outputs from
the reference solution, so no expected output is typed by hand.
"""

from __future__ import annotations

import random
from typing import Any, Callable

# ---------------------------------------------------------------- 1. Pair with gap

PAIR_REF = '''\
def find_pair(a, target, k):
    # Insert a[j-k] one step "late" so every stored index is at least k behind j.
    seen = {}
    for j in range(k, len(a)):
        v = a[j - k]
        if v not in seen:
            seen[v] = j - k
        need = target - a[j]
        if need in seen:
            return [seen[need], j]
    return [-1, -1]
'''


def pair_brute(a: list[int], target: int, k: int) -> list[int]:
    for j in range(len(a)):
        for i in range(j):
            if j - i >= k and a[i] + a[j] == target:
                return [i, j]
    return [-1, -1]


def pair_random(r: random.Random) -> tuple[Any, ...]:
    n = r.randint(2, 9)
    return ([r.randint(-4, 4) for _ in range(n)], r.randint(-6, 6), r.randint(1, n - 1))


# ---------------------------------------------------------------- 2. Longest window with limited repeats

WINDOW_REF = '''\
def longest_window(s, k):
    count = [0] * 26
    best = left = 0
    for right, ch in enumerate(s):
        c = ord(ch) - 97
        count[c] += 1
        while count[c] > k:
            count[ord(s[left]) - 97] -= 1
            left += 1
        best = max(best, right - left + 1)
    return best
'''


def window_brute(s: str, k: int) -> int:
    best = 0
    for i in range(len(s)):
        for j in range(i, len(s)):
            sub = s[i : j + 1]
            if all(sub.count(c) <= k for c in set(sub)):
                best = max(best, j - i + 1)
    return best


def window_random(r: random.Random) -> tuple[Any, ...]:
    n = r.randint(1, 10)
    s = "".join(r.choice("abc") for _ in range(n))
    return (s, r.randint(1, n))


# ---------------------------------------------------------------- 3. Count pairs below target

PAIRS_BELOW_REF = '''\
def count_pairs_below(a, target):
    # a is sorted. If a[i] + a[j] < target, every index between i and j also pairs with i.
    i, j, total = 0, len(a) - 1, 0
    while i < j:
        if a[i] + a[j] < target:
            total += j - i
            i += 1
        else:
            j -= 1
    return total
'''


def pairs_below_brute(a: list[int], target: int) -> int:
    return sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] + a[j] < target)


def pairs_below_random(r: random.Random) -> tuple[Any, ...]:
    n = r.randint(0, 10)
    return (sorted(r.randint(-5, 5) for _ in range(n)), r.randint(-8, 8))


# ---------------------------------------------------------------- 4. Total covered length

COVERED_REF = '''\
def covered_length(intervals):
    # Sort by start, merge overlaps, add up merged lengths. Touching intervals add nothing extra.
    total = 0
    cur_start = cur_end = None
    for s, e in sorted(intervals):
        if cur_end is None or s > cur_end:
            if cur_end is not None:
                total += cur_end - cur_start
            cur_start, cur_end = s, e
        else:
            cur_end = max(cur_end, e)
    if cur_end is not None:
        total += cur_end - cur_start
    return total
'''


def covered_brute(intervals: list[list[int]]) -> int:
    points: set[int] = set()
    for s, e in intervals:
        points.update(range(s, e))  # unit cells [x, x+1)
    return len(points)


def covered_random(r: random.Random) -> tuple[Any, ...]:
    out = []
    for _ in range(r.randint(0, 6)):
        s = r.randint(-5, 10)
        out.append([s, s + r.randint(0, 6)])
    return (out,)


# ---------------------------------------------------------------- 5. Islands with diagonal links

ISLANDS_REF = '''\
def count_islands_diagonal(grid):
    # Land cells touching in any of 8 directions belong to the same island. Iterative DFS.
    if not grid:
        return 0
    rows, cols = len(grid), len(grid[0])
    seen = [[False] * cols for _ in range(rows)]
    islands = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == 1 and not seen[r][c]:
                islands += 1
                seen[r][c] = True
                stack = [(r, c)]
                while stack:
                    x, y = stack.pop()
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == 1 and not seen[nx][ny]:
                                seen[nx][ny] = True
                                stack.append((nx, ny))
    return islands
'''


def islands_brute(grid: list[list[int]]) -> int:
    # Union-find over every pair of land cells: slow but obviously right.
    cells = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v == 1]
    parent = {p: p for p in cells}

    def find(p: tuple[int, int]) -> tuple[int, int]:
        while parent[p] != p:
            p = parent[p]
        return p

    for p in cells:
        for q in cells:
            if max(abs(p[0] - q[0]), abs(p[1] - q[1])) == 1:
                parent[find(p)] = find(q)
    return len({find(p) for p in cells})


def islands_random(r: random.Random) -> tuple[Any, ...]:
    rows, cols = r.randint(1, 5), r.randint(1, 5)
    return ([[1 if r.random() < 0.45 else 0 for _ in range(cols)] for _ in range(rows)],)


# ---------------------------------------------------------------- catalogue

VARIANTS: list[dict[str, Any]] = [
    {
        "problem": {"slug": "two-sum", "title": "Two sum", "pattern": "arrays_hashing", "difficulty": "easy"},
        "twist_type": "constraint",
        "title": "Pair with gap",
        "difficulty": "medium",
        "statement": (
            "Given an array a and an integer target, return indices i < j such that a[i] + a[j] == target and j - i >= k.\n\n"
            "Return [-1, -1] if no such pair exists. If several pairs exist, return the one with the smallest j, "
            "and for that j the smallest i."
        ),
        "examples": [
            {"input": "a = [1, 4, 2, 3], target = 5, k = 2", "output": "[0, 3]", "explanation": "a[0] + a[3] = 5 and 3 - 0 >= 2."},
            {"input": "a = [2, 3], target = 5, k = 2", "output": "[-1, -1]"},
        ],
        "constraints": "2 ≤ n ≤ 10^5\n1 ≤ k < n\n-10^9 ≤ a[i], target ≤ 10^9",
        "starter_code": {
            "cpp": "vector<int> findPair(vector<int>& a, int target, int k) {\n    \n}\n",
            "java": "int[] findPair(int[] a, int target, int k) {\n    \n}\n",
            "python": "def find_pair(a: list[int], target: int, k: int) -> list[int]:\n    pass\n",
            "javascript": "function findPair(a, target, k) {\n  \n}\n",
        },
        "reference": PAIR_REF, "fn": "find_pair", "brute": pair_brute, "random": pair_random,
        "optimal_time": "O(n)", "optimal_space": "O(n)",
        "tricky": [
            (([1, 4, 2, 3], 5, 2), "Example from the statement"),
            (([2, 3], 5, 2), "No valid pair because the only pair is too close"),
            (([1, 2], 3, 1), "k = n - 1: only the first and last element can pair"),
            (([-1, -1, -1], -2, 1), "Duplicates and negatives: smallest i must win"),
            (([3, 3, 3, 3], 6, 3), "Pair exists only at the widest gap"),
            (([5, 1, 1, 5], 10, 2), "Closest equal values are too close; the outer pair counts"),
        ],
        "followups": [
            {"question": "Walk me through what happens when k equals n - 1.", "key_points": ["Only j = n-1 is checked", "Only a[0] is in the map at that time", "Returns [0, n-1] or [-1,-1]"]},
            {"question": "Why insert a[j - k] before the lookup rather than after?", "key_points": ["Keeps every stored index at least k behind j", "Inserting after would miss pairs at exactly distance k"]},
            {"question": "What would change if the array were sorted? Could you use less space?", "key_points": ["Two pointers do not handle the gap directly", "Binary search per j over the prefix ending at j-k gives O(n log n) time, O(1) space"]},
            {"question": "How would you return all valid pairs instead of one?", "key_points": ["Map value to list of indices", "Output can be O(n^2) in the worst case"]},
        ],
        "hints": [
            "Think about which earlier elements are allowed to pair with a[j].",
            "Only elements at index j - k or earlier are valid partners. Can you add them to a lookup structure one step late?",
            "Before checking a[j], insert a[j - k] into a hash map from value to index, then look up target - a[j].",
        ],
    },
    {
        "problem": {"slug": "longest-substring-without-repeats", "title": "Longest substring without repeats", "pattern": "sliding_window", "difficulty": "medium"},
        "twist_type": "condition",
        "title": "Longest window with limited repeats",
        "difficulty": "medium",
        "statement": "Given a string s and an integer k, return the length of the longest substring in which no character appears more than k times.",
        "examples": [
            {"input": 's = "aabbbc", k = 2', "output": "4", "explanation": '"aabb" has every character at most twice.'},
            {"input": 's = "abc", k = 1', "output": "3"},
        ],
        "constraints": "1 ≤ |s| ≤ 10^5\ns has lowercase English letters only\n1 ≤ k ≤ |s|",
        "starter_code": {
            "cpp": "int longestWindow(string s, int k) {\n    \n}\n",
            "java": "int longestWindow(String s, int k) {\n    \n}\n",
            "python": "def longest_window(s: str, k: int) -> int:\n    pass\n",
            "javascript": "function longestWindow(s, k) {\n  \n}\n",
        },
        "reference": WINDOW_REF, "fn": "longest_window", "brute": window_brute, "random": window_random,
        "optimal_time": "O(n)", "optimal_space": "O(1)",
        "tricky": [
            (("aabbbc", 2), "Example from the statement"),
            (("a", 1), "Single character"),
            (("aaaa", 1), "All the same character: window length stays 1"),
            (("abab", 4), "k larger than any count: whole string"),
            (("abcabcabc", 2), "Shrinking must remove exactly one copy"),
            (("zzzzzzzzzz", 3), "Long run of one letter: off-by-one check"),
        ],
        "followups": [
            {"question": "Trace your code on \"aaaa\" with k = 1. What does it return?", "key_points": ["Window shrinks after every new 'a'", "Answer is 1"]},
            {"question": "Why is the total work O(n) even though there's a loop inside a loop?", "key_points": ["Left pointer only moves forward", "Each index enters and leaves the window at most once"]},
            {"question": "How would you change this for Unicode strings?", "key_points": ["Hash map instead of a 26-slot array", "Space becomes O(distinct characters)"]},
            {"question": "What if k could be different for each character?", "key_points": ["Store a limit per character", "Same shrink rule using that character's limit"]},
        ],
        "hints": [
            "Keep a window and count characters inside it.",
            "When a count goes above k, move the left edge until it's back to k.",
            "Each index enters and leaves the window once, so the whole scan is O(n).",
        ],
    },
    {
        "problem": {"slug": "two-sum-sorted", "title": "Two sum on a sorted array", "pattern": "two_pointers", "difficulty": "easy"},
        "twist_type": "output",
        "title": "Count pairs below target",
        "difficulty": "easy",
        "statement": (
            "Given an array a sorted in non-decreasing order and an integer target, return how many pairs of indices "
            "i < j have a[i] + a[j] < target."
        ),
        "examples": [
            {"input": "a = [-1, 1, 2, 3], target = 2", "output": "2", "explanation": "(-1, 1) sums to 0 and (-1, 2) sums to 1; every other pair sums to 2 or more."},
            {"input": "a = [1, 1, 1], target = 3", "output": "3"},
        ],
        "constraints": "0 ≤ n ≤ 10^5\n-10^9 ≤ a[i], target ≤ 10^9\na is sorted",
        "starter_code": {
            "cpp": "long long countPairsBelow(vector<int>& a, int target) {\n    \n}\n",
            "java": "long countPairsBelow(int[] a, int target) {\n    \n}\n",
            "python": "def count_pairs_below(a: list[int], target: int) -> int:\n    pass\n",
            "javascript": "function countPairsBelow(a, target) {\n  \n}\n",
        },
        "reference": PAIRS_BELOW_REF, "fn": "count_pairs_below", "brute": pairs_below_brute, "random": pairs_below_random,
        "optimal_time": "O(n)", "optimal_space": "O(1)",
        "tricky": [
            (([], 5), "Empty array"),
            (([7], 100), "Single element: no pairs"),
            (([1, 1, 1, 1], 3), "All duplicates, every pair counts"),
            (([-5, -3, 0, 2, 9], -1), "Negatives"),
            (([2, 2, 2], 4), "Sum equal to target must not count"),
            (([1, 2, 3, 4, 5, 6], 100), "Every pair counts: n(n-1)/2"),
        ],
        "followups": [
            {"question": "Why can you add j - i in one step instead of counting pairs one by one?", "key_points": ["Array is sorted", "If a[i] + a[j] < target then a[i] + a[m] < target for all i < m ≤ j"]},
            {"question": "What's the largest possible answer, and does it fit in a 32-bit int?", "key_points": ["n(n-1)/2 ≈ 5·10^9 for n = 10^5", "Needs 64-bit"]},
            {"question": "What if the array weren't sorted?", "key_points": ["Sort first: O(n log n)", "Order of pairs doesn't matter for a count"]},
            {"question": "How would you count pairs with a sum inside a range [lo, hi)?", "key_points": ["count(< hi) - count(< lo)"]},
        ],
        "hints": [
            "The array is sorted. Start with one pointer at each end.",
            "If a[i] + a[j] < target, what can you say about a[i] with every element between i and j?",
            "When the sum is small, add j - i and move i forward; otherwise move j back.",
        ],
    },
    {
        "problem": {"slug": "merge-intervals", "title": "Merge intervals", "pattern": "intervals", "difficulty": "medium"},
        "twist_type": "output",
        "title": "Total covered length",
        "difficulty": "easy",
        "statement": (
            "You're given a list of half-open intervals [start, end) on a number line. They may overlap and are in no particular order. "
            "Return the total length of the line covered by at least one interval."
        ),
        "examples": [
            {"input": "intervals = [[1, 4], [2, 6], [8, 10]]", "output": "7", "explanation": "[1, 6) has length 5 and [8, 10) has length 2."},
            {"input": "intervals = [[0, 2], [2, 3]]", "output": "3"},
        ],
        "constraints": "0 ≤ n ≤ 10^5\n-10^9 ≤ start ≤ end ≤ 10^9",
        "starter_code": {
            "cpp": "long long coveredLength(vector<vector<int>>& intervals) {\n    \n}\n",
            "java": "long coveredLength(int[][] intervals) {\n    \n}\n",
            "python": "def covered_length(intervals: list[list[int]]) -> int:\n    pass\n",
            "javascript": "function coveredLength(intervals) {\n  \n}\n",
        },
        "reference": COVERED_REF, "fn": "covered_length", "brute": covered_brute, "random": covered_random,
        "optimal_time": "O(n log n)", "optimal_space": "O(n)",
        "tricky": [
            (([[1, 4], [2, 6], [8, 10]],), "Example from the statement"),
            (([],), "No intervals"),
            (([[3, 3]],), "Empty interval adds nothing"),
            (([[0, 2], [2, 3]],), "Touching intervals"),
            (([[1, 10], [2, 3], [4, 5]],), "Intervals inside another interval"),
            (([[5, 8], [-3, 1], [0, 6]],), "Unsorted with negatives"),
        ],
        "followups": [
            {"question": "Why do you need to sort first?", "key_points": ["Merging only works when overlaps are next to each other", "Sorting by start puts them together"]},
            {"question": "What happens with an interval fully inside the current one?", "key_points": ["Use max(end) so the current end does not shrink"]},
            {"question": "Could you avoid sorting if coordinates were small?", "key_points": ["Difference array over coordinates", "O(n + range)"]},
            {"question": "What if intervals arrive one by one and you need the total after each?", "key_points": ["Balanced tree or sorted map of merged intervals", "O(log n) amortised per insert"]},
        ],
        "hints": [
            "Overlapping intervals should be counted once. What order makes overlaps easy to see?",
            "Sort by start. Keep the interval you're currently growing.",
            "If the next start is past the current end, close the current interval and add its length.",
        ],
    },
    {
        "problem": {"slug": "number-of-islands", "title": "Number of islands", "pattern": "graphs", "difficulty": "medium"},
        "twist_type": "condition",
        "title": "Islands with diagonal links",
        "difficulty": "medium",
        "statement": (
            "You're given a grid of 0s (water) and 1s (land). Two land cells belong to the same island if they touch "
            "horizontally, vertically or diagonally. Return the number of islands."
        ),
        "examples": [
            {"input": "grid = [[1,0,0],[0,1,0],[0,0,1]]", "output": "1", "explanation": "The three cells touch diagonally."},
            {"input": "grid = [[1,0,1],[0,0,0],[1,0,1]]", "output": "4"},
        ],
        "constraints": "0 ≤ rows, cols ≤ 300\ngrid[r][c] is 0 or 1",
        "starter_code": {
            "cpp": "int countIslands(vector<vector<int>>& grid) {\n    \n}\n",
            "java": "int countIslands(int[][] grid) {\n    \n}\n",
            "python": "def count_islands_diagonal(grid: list[list[int]]) -> int:\n    pass\n",
            "javascript": "function countIslands(grid) {\n  \n}\n",
        },
        "reference": ISLANDS_REF, "fn": "count_islands_diagonal", "brute": islands_brute, "random": islands_random,
        "optimal_time": "O(rows·cols)", "optimal_space": "O(rows·cols)",
        "tricky": [
            (([[1, 0, 0], [0, 1, 0], [0, 0, 1]],), "Only diagonal links"),
            (([],), "Empty grid"),
            (([[0]],), "Single water cell"),
            (([[1, 0, 1], [0, 0, 0], [1, 0, 1]],), "Four corners, none touching"),
            (([[1, 1, 1], [1, 0, 1], [1, 1, 1]],), "A ring with a lake: one island"),
            (([[1, 0, 1, 0, 1, 0, 1]],), "Single row: diagonals don't exist"),
        ],
        "followups": [
            {"question": "What's the worst-case depth of a recursive DFS here, and why does it matter?", "key_points": ["Up to rows·cols = 90,000 deep", "Stack overflow risk; use an explicit stack or BFS"]},
            {"question": "How would you solve it with union-find instead?", "key_points": ["Union each land cell with land neighbours", "Count distinct roots", "Near O(rows·cols) with path compression"]},
            {"question": "Can you do it without the extra visited array?", "key_points": ["Mark visited land by overwriting it with 0", "Mutates the input"]},
            {"question": "Cells turn into land one at a time. How do you report the island count after each?", "key_points": ["Union-find", "Each new land cell adds one island, minus each distinct neighbouring root merged"]},
        ],
        "hints": [
            "It's the classic islands problem with more neighbours.",
            "From each unvisited land cell, flood-fill everything reachable, counting one island.",
            "Use 8 directions: all (dx, dy) with dx, dy in {-1, 0, 1} except (0, 0).",
        ],
    },
]

Fn = Callable[..., Any]
