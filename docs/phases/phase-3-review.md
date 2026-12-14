## How many copies in a sorted list?  (first-occurrence--count)

| | Base problem | Variant |
|---|---|---|
| Title | First position of a value in a sorted list | How many copies in a sorted list? |
| Twist | - | output: Return how many times x appears, in O(log n). |
| Difficulty | easy | easy |
| Statement | a is sorted in non-decreasing order and may contain duplicates. Return the first index where x appears,
or -1 if x isn't in a. Aim for O(log n). | A library stores book IDs in a sorted list a (non-decreasing, with duplicates for copies of the same book).
Return how many copies of book x the library has. Aim for O(log n). |
| Example | - | a = [1, 3, 3, 3, 8], x = 3 -> 3; a = [1, 3, 8], x = 5 -> 0 |
| Optimal | Binary search for the leftmost position whose value is at least x (lower bound), then check it. | O(log n), O(1) |

## First position in a falling list  (first-occurrence--descending)

| | Base problem | Variant |
|---|---|---|
| Title | First position of a value in a sorted list | First position in a falling list |
| Twist | - | input: The list is sorted in non-increasing order instead of non-decreasing. |
| Difficulty | easy | easy |
| Statement | a is sorted in non-decreasing order and may contain duplicates. Return the first index where x appears,
or -1 if x isn't in a. Aim for O(log n). | A leaderboard keeps scores in a list a sorted from highest to lowest (non-increasing, ties allowed).
Return the first index where score x appears, or -1 if nobody has that score. Aim for O(log n). |
| Example | - | a = [90, 75, 75, 60, 10], x = 75 -> 1; a = [90, 75, 60], x = 80 -> -1 |
| Optimal | Binary search for the leftmost position whose value is at least x (lower bound), then check it. | O(log n), O(1) |

## Closest available size  (first-occurrence--closest)

| | Base problem | Variant |
|---|---|---|
| Title | First position of a value in a sorted list | Closest available size |
| Twist | - | condition: If x is missing, return the position of the closest value instead of -1. |
| Difficulty | easy | easy |
| Statement | a is sorted in non-decreasing order and may contain duplicates. Return the first index where x appears,
or -1 if x isn't in a. Aim for O(log n). | A shoe shop keeps the sizes in stock in a sorted list a (non-decreasing, duplicates allowed). A customer asks
for size x. Return the index of the first occurrence of the size closest to x. If two sizes are equally
close, choose the smaller size. |
| Example | - | a = [3, 5, 5, 9], x = 7 -> 1; a = [3, 5, 5, 9], x = 9 -> 3 |
| Optimal | Binary search for the leftmost position whose value is at least x (lower bound), then check it. | O(log n), O(1) |

## Shortest path with one hammer blow  (grid-shortest-path--break-one-wall)

| | Base problem | Variant |
|---|---|---|
| Title | Fewest steps through a grid | Shortest path with one hammer blow |
| Twist | - | condition: You may knock down at most one wall on the way. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 0s (open) and 1s (wall). Moving one cell up, down, left or right costs one step.
Return the fewest steps from the top-left cell to the bottom-right cell, or -1 if it can't be reached
(including when either corner is a wall). | grid is a rectangle of 0s (open) and 1s (wall). You start at the top-left cell and want to reach the
bottom-right cell, moving up, down, left or right one cell per step. You may knock down at most one wall along
the way and walk through it. Return the fewest steps, or -1 if it's impossible. The corner cells are always open. |
| Example | - | grid = [[0, 1, 0], [1, 1, 0], [0, 1, 0]] -> 4; grid = [[0, 1, 1], [1, 1, 1], [1, 1, 0]] -> -1 |
| Optimal | Breadth-first search from the start; the first time BFS reaches a cell is via a shortest path. | O(rows * cols), O(rows * cols) |

## Distance to the nearest charger  (grid-shortest-path--nearest-exit)

| | Base problem | Variant |
|---|---|---|
| Title | Fewest steps through a grid | Distance to the nearest charger |
| Twist | - | structure: Many starting points at once; return the distance from every open cell to its nearest source. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 0s (open) and 1s (wall). Moving one cell up, down, left or right costs one step.
Return the fewest steps from the top-left cell to the bottom-right cell, or -1 if it can't be reached
(including when either corner is a wall). | A warehouse floor is a grid: 0 = open cell, 1 = wall, 2 = charging station. A robot moves up, down, left or
right. For every cell, return the fewest steps to the nearest charging station (0 for a station itself).
Use -1 for walls and for open cells that can't reach any station. |
| Example | - | grid = [[2, 0, 0], [1, 1, 0], [0, 0, 2]] -> [[0, 1, 2], [-1, -1, 1], [2, 1, 0]]; grid = [[0, 1, 2]] -> [[-1, -1, 0]] |
| Optimal | Breadth-first search from the start; the first time BFS reaches a cell is via a shortest path. | O(rows * cols), O(rows * cols) |

## How many shortest routes?  (grid-shortest-path--count-shortest)

| | Base problem | Variant |
|---|---|---|
| Title | Fewest steps through a grid | How many shortest routes? |
| Twist | - | output: Count how many different shortest paths there are. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 0s (open) and 1s (wall). Moving one cell up, down, left or right costs one step.
Return the fewest steps from the top-left cell to the bottom-right cell, or -1 if it can't be reached
(including when either corner is a wall). | grid is a rectangle of 0s (open) and 1s (wall). Moving up, down, left or right costs one step. Count the
different shortest paths from the top-left cell to the bottom-right cell, modulo 1000000007. Return 0 if the
target can't be reached or either corner is a wall. |
| Example | - | grid = [[0, 0, 0], [0, 1, 0], [0, 0, 0]] -> 2; grid = [[0, 0], [0, 0]] -> 2 |
| Optimal | Breadth-first search from the start; the first time BFS reaches a cell is via a shortest path. | O(rows * cols), O(rows * cols) |

## Best pick around a circle  (house-robber--circle)

| | Base problem | Variant |
|---|---|---|
| Title | Best non-adjacent pick | Best pick around a circle |
| Twist | - | structure: The houses stand in a circle, so the first and last are neighbours. |
| Difficulty | medium | medium |
| Statement | v[i] is the value of house i in a row. You may pick any set of houses as long as no two picked houses are
next to each other. Return the largest total value you can pick. | n stalls stand in a circle at a fair; v[i] is the profit of running stall i. You can run any set of stalls as
long as no two of them are next to each other, and stall 0 and stall n-1 are next to each other.
Return the largest total profit. |
| Example | - | v = [2, 3, 2] -> 3; v = [1, 2, 3, 1] -> 4 |
| Optimal | DP where best[i] = max(best[i-1], best[i-2] + v[i]); only the last two values are needed. | O(n), O(1) |

## Picks spaced more than k apart  (house-robber--gap-k)

| | Base problem | Variant |
|---|---|---|
| Title | Best non-adjacent pick | Picks spaced more than k apart |
| Twist | - | constraint: Chosen houses must be more than k positions apart, not just non-adjacent. |
| Difficulty | medium | medium |
| Statement | v[i] is the value of house i in a row. You may pick any set of houses as long as no two picked houses are
next to each other. Return the largest total value you can pick. | v[i] is the value of house i in a row. Pick any set of houses so that any two picked houses i < j satisfy
j - i > k. Return the largest total value. (k = 1 is the usual "no two next to each other" rule.) |
| Example | - | v = [5, 1, 1, 5, 9], k = 2 -> 14; v = [3, 7, 2], k = 2 -> 7 |
| Optimal | DP where best[i] = max(best[i-1], best[i-2] + v[i]); only the last two values are needed. | O(n), O(n), or O(k) with a ring buffer |

## Which houses to pick  (house-robber--which-houses)

| | Base problem | Variant |
|---|---|---|
| Title | Best non-adjacent pick | Which houses to pick |
| Twist | - | output: Return the chosen house positions, not just the best total. |
| Difficulty | medium | medium |
| Statement | v[i] is the value of house i in a row. You may pick any set of houses as long as no two picked houses are
next to each other. Return the largest total value you can pick. | v[i] is the (positive) value of house i in a row. Choose houses with the largest possible total such that no two
chosen houses are next to each other. Return the chosen positions in increasing order. If several choices give
the same largest total, return the lexicographically smallest list of positions. |
| Example | - | v = [2, 7, 9, 3, 1] -> [0, 2, 4]; v = [3, 3, 3, 3] -> [0, 2] |
| Optimal | DP where best[i] = max(best[i-1], best[i-2] + v[i]); only the last two values are needed. | O(n), O(n) |

## Fewest hops to the end  (jump-game--min-jumps)

| | Base problem | Variant |
|---|---|---|
| Title | Can you reach the end? | Fewest hops to the end |
| Twist | - | output: Return the fewest jumps to the end (or -1), not just whether it is reachable. |
| Difficulty | medium | medium |
| Statement | You start at index 0 of an array of non-negative integers jump. From index i you may move forward by any
number of positions from 1 to jump[i]. Return true if you can reach the last index. | You start at index 0 of an array jump of non-negative integers. From index i you may move forward by 1 to jump[i]
positions. Return the fewest moves needed to reach the last index, or -1 if it can't be reached. |
| Example | - | jump = [2, 3, 1, 1, 4] -> 2; jump = [3, 2, 1, 0, 4] -> -1 |
| Optimal | Greedy farthest-reach scan; if the current index is ever beyond the farthest reachable index, the end can't be reached. | O(n), O(1) |

## Hop to a resting stone  (jump-game--both-directions)

| | Base problem | Variant |
|---|---|---|
| Title | Can you reach the end? | Hop to a resting stone |
| Twist | - | condition: Each move is exactly jump[i] to the left or right, and the goal is any zero. |
| Difficulty | medium | medium |
| Statement | You start at index 0 of an array of non-negative integers jump. From index i you may move forward by any
number of positions from 1 to jump[i]. Return true if you can reach the last index. | Stones are in a row; stone i has the number jump[i] painted on it. From stone i you must hop exactly jump[i]
stones to the left or to the right (staying inside the row). Starting at stone start, can you reach any stone
painted 0? Return true or false. |
| Example | - | jump = [4, 2, 3, 0, 3, 1, 2], start = 5 -> True; jump = [3, 0, 2, 1, 2], start = 2 -> False |
| Optimal | Greedy farthest-reach scan; if the current index is ever beyond the farthest reachable index, the end can't be reached. | O(n), O(n) |

## Reach the end over broken tiles  (jump-game--blocked-cells)

| | Base problem | Variant |
|---|---|---|
| Title | Can you reach the end? | Reach the end over broken tiles |
| Twist | - | constraint: Some cells are blocked and you can't land on them. |
| Difficulty | medium | medium |
| Statement | You start at index 0 of an array of non-negative integers jump. From index i you may move forward by any
number of positions from 1 to jump[i]. Return true if you can reach the last index. | You start at index 0 of an array jump of non-negative integers. From index i you may move forward by 1 to jump[i]
positions, but you can't land on a broken tile: blocked[i] is true for broken tiles (tile 0 is never broken).
Return true if you can land on the last index. |
| Example | - | jump = [2, 9, 1, 1], blocked = [false, true, false, false] -> True; jump = [1, 3, 1, 1], blocked = [false, true, false, false] -> False |
| Optimal | Greedy farthest-reach scan; if the current index is ever beyond the farthest reachable index, the end can't be reached. | O(n), O(1) |

## K-th largest across sorted rows  (kth-largest--sorted-rows)

| | Base problem | Variant |
|---|---|---|
| Title | K-th largest value | K-th largest across sorted rows |
| Twist | - | structure: The values come as several rows, each sorted in non-decreasing order. |
| Difficulty | medium | medium |
| Statement | Return the k-th largest value in an integer array a (counting duplicates separately, so in [5, 5, 4]
the 2nd largest is 5). | A tournament has several groups; rows[i] holds the scores of group i sorted in non-decreasing order (rows may
have different lengths, and some may be empty). Return the k-th largest score over all groups, counting
duplicates separately. |
| Example | - | rows = [[1, 5, 9], [2, 9], [4]], k = 2 -> 9; rows = [[1, 5, 9], [2, 9], [4]], k = 4 -> 4 |
| Optimal | Keep a min-heap of size k; its top is the k-th largest. O(n log k). | O((r + k) log r), O(r) |

## Most common values  (kth-largest--top-k-frequent)

| | Base problem | Variant |
|---|---|---|
| Title | K-th largest value | Most common values |
| Twist | - | output: Return the k most frequent values instead of the k-th largest value. |
| Difficulty | medium | medium |
| Statement | Return the k-th largest value in an integer array a (counting duplicates separately, so in [5, 5, 4]
the 2nd largest is 5). | a lists the product IDs of today's orders. Return the k IDs ordered most often, sorted by count from highest
to lowest; when counts tie, the smaller ID comes first. |
| Example | - | a = [4, 1, 4, 2, 2, 4, 3], k = 2 -> [4, 2]; a = [5, 6, 5, 6, 7], k = 2 -> [5, 6] |
| Optimal | Keep a min-heap of size k; its top is the k-th largest. O(n log k). | O(n + d log k), O(d) |

## K-th best so far  (kth-largest--running)

| | Base problem | Variant |
|---|---|---|
| Title | K-th largest value | K-th best so far |
| Twist | - | combine: Report the k-th largest after every new value (a stream), combining heaps with a scan. |
| Difficulty | medium | medium |
| Statement | Return the k-th largest value in an integer array a (counting duplicates separately, so in [5, 5, 4]
the 2nd largest is 5). | Scores arrive one at a time: a[0], a[1], ... After each score arrives, report the k-th largest score seen so
far (counting duplicates separately), or -1 if fewer than k scores have arrived. Return the list of reports. |
| Example | - | a = [5, 1, 7, 3, 7], k = 2 -> [-1, 1, 5, 5, 7]; a = [4, 4], k = 1 -> [4, 4] |
| Optimal | Keep a min-heap of size k; its top is the k-th largest. O(n log k). | O(n log k), O(k) |

## What you see from the right  (level-order--right-view)

| | Base problem | Variant |
|---|---|---|
| Title | Binary tree level by level | What you see from the right |
| Twist | - | output: Return only the last value of each level. |
| Difficulty | medium | medium |
| Statement | Return the values of a binary tree level by level, from the root down and left to right within a level,
as a list of lists. | Imagine standing to the right of a binary tree. On each level you can only see the rightmost node.
Return the values you see, from the root level down. |
| Example | - | root = [1, 2, 3, null, 5, null, 4] -> [1, 3, 4]; root = [1, 2, 3, 4] -> [1, 3, 4] |
| Optimal | Breadth-first search with a queue, processing one level (the current queue length) at a time. | O(n), O(width) |

## Zigzag levels  (level-order--zigzag)

| | Base problem | Variant |
|---|---|---|
| Title | Binary tree level by level | Zigzag levels |
| Twist | - | condition: Alternate direction on each level (left to right, then right to left). |
| Difficulty | medium | medium |
| Statement | Return the values of a binary tree level by level, from the root down and left to right within a level,
as a list of lists. | Return the values of a binary tree level by level as a list of lists. The root level is read left to right,
the next level right to left, then left to right again, and so on. |
| Example | - | root = [3, 9, 20, null, null, 15, 7] -> [[3], [20, 9], [15, 7]]; root = [1, 2, 3, 4, 5, 6, 7] -> [[1], [3, 2], [4, 5, 6, 7]] |
| Optimal | Breadth-first search with a queue, processing one level (the current queue length) at a time. | O(n), O(width) |

## Tree by columns  (level-order--columns)

| | Base problem | Variant |
|---|---|---|
| Title | Binary tree level by level | Tree by columns |
| Twist | - | structure: Group nodes by column (horizontal position) instead of by level. |
| Difficulty | medium | medium |
| Statement | Return the values of a binary tree level by level, from the root down and left to right within a level,
as a list of lists. | Give the root column 0; a left child is one column to the left (column - 1) of its parent and a right child one
column to the right (column + 1). Return the values grouped by column, from the leftmost column to the
rightmost. Within a column, list nodes from top to bottom; nodes in the same column and the same row are
listed in the order a level-by-level, left-to-right traversal meets them. |
| Example | - | root = [3, 9, 20, null, null, 15, 7] -> [[9], [3, 15], [20], [7]]; root = [1, 2, 3, 4, 5, 6, 7] -> [[4], [2], [1, 5, 6], [3], [7]] |
| Optimal | Breadth-first search with a queue, processing one level (the current queue length) at a time. | O(n), O(n) |

## Longest non-falling subsequence  (longest-increasing-subsequence--non-decreasing)

| | Base problem | Variant |
|---|---|---|
| Title | Longest increasing subsequence | Longest non-falling subsequence |
| Twist | - | condition: Equal neighbours are allowed (non-decreasing instead of strictly increasing). |
| Difficulty | medium | medium |
| Statement | Return the length of the longest strictly increasing subsequence of an integer array a (elements kept in
their original order, not necessarily next to each other). | a[i] is a runner's finishing time in race i. Find the longest sequence of races (in their original order, not
necessarily consecutive) in which the times never go down; equal times are fine. Return its length. |
| Example | - | a = [3, 1, 2, 2, 5, 1] -> 4; a = [4, 4, 4] -> 3 |
| Optimal | O(n^2) DP over "longest ending at i", or patience sorting with binary search for O(n log n). | O(n log n), O(n) |

## How many longest climbs?  (longest-increasing-subsequence--count)

| | Base problem | Variant |
|---|---|---|
| Title | Longest increasing subsequence | How many longest climbs? |
| Twist | - | output: Count how many longest increasing subsequences exist. |
| Difficulty | medium | medium |
| Statement | Return the length of the longest strictly increasing subsequence of an integer array a (elements kept in
their original order, not necessarily next to each other). | Return the number of strictly increasing subsequences of a that have the maximum possible length. Subsequences
are told apart by their positions, so equal values at different positions give different subsequences. |
| Example | - | a = [1, 3, 5, 4, 7] -> 2; a = [2, 2, 2] -> 3 |
| Optimal | O(n^2) DP over "longest ending at i", or patience sorting with binary search for O(n log n). | O(n^2), O(n) |

## Gentle climb  (longest-increasing-subsequence--bounded-step)

| | Base problem | Variant |
|---|---|---|
| Title | Longest increasing subsequence | Gentle climb |
| Twist | - | constraint: Each step up may be at most d. |
| Difficulty | medium | medium |
| Statement | Return the length of the longest strictly increasing subsequence of an integer array a (elements kept in
their original order, not necessarily next to each other). | a[i] is the altitude of checkpoint i along a trail. Choose checkpoints in their original order so that each
chosen altitude is strictly higher than the previous one, but by at most d. Return the largest number of
checkpoints you can choose. |
| Example | - | a = [1, 5, 2, 3, 9, 4], d = 2 -> 4; a = [10, 1], d = 3 -> 1 |
| Optimal | O(n^2) DP over "longest ending at i", or patience sorting with binary search for O(n log n). | O(n^2), or O(n log n) with a segment tree over values, O(n) |

## Longest stretch with few kinds of letters  (longest-substring-without-repeats--k-distinct)

| | Base problem | Variant |
|---|---|---|
| Title | Longest stretch with no repeated character | Longest stretch with few kinds of letters |
| Twist | - | condition: Characters may repeat, but the substring may use at most k different letters. |
| Difficulty | medium | medium |
| Statement | Given a string s of lowercase letters, return the length of the longest contiguous substring in which
no character appears twice. | A string s records which machine (a lowercase letter) handled each job, in order. Find the longest run of
consecutive jobs handled by at most k different machines, and return its length. |
| Example | - | s = "abaccc", k = 2 -> 4; s = "abc", k = 3 -> 3 |
| Optimal | Sliding window with a last-seen map or counts; move the left edge past the previous copy of the repeated character. | O(n), O(1) (at most 26 counts) |

## Longest repeat-free stretch that includes a letter  (longest-substring-without-repeats--must-contain)

| | Base problem | Variant |
|---|---|---|
| Title | Longest stretch with no repeated character | Longest repeat-free stretch that includes a letter |
| Twist | - | constraint: The repeat-free substring must also contain a given letter. |
| Difficulty | medium | medium |
| Statement | Given a string s of lowercase letters, return the length of the longest contiguous substring in which
no character appears twice. | s is a string of lowercase letters and x is one lowercase letter. Return the length of the longest substring
of s in which no letter appears twice and which contains x. Return 0 if x doesn't appear in s. |
| Example | - | s = "abcxdbex", x = "x" -> 5; s = "abc", x = "z" -> 0 |
| Optimal | Sliding window with a last-seen map or counts; move the left edge past the previous copy of the repeated character. | O(n), O(1) (26 letters) |

## How many repeat-free substrings?  (longest-substring-without-repeats--count-substrings)

| | Base problem | Variant |
|---|---|---|
| Title | Longest stretch with no repeated character | How many repeat-free substrings? |
| Twist | - | output: Count every repeat-free substring instead of finding the longest. |
| Difficulty | medium | medium |
| Statement | Given a string s of lowercase letters, return the length of the longest contiguous substring in which
no character appears twice. | Count the substrings of s (by position, so equal substrings at different positions count separately) in which
no character appears twice. |
| Example | - | s = "abca" -> 9; s = "aa" -> 2 |
| Optimal | Sliding window with a last-seen map or counts; move the left edge past the previous copy of the repeated character. | O(n), O(1) (26 letters) |

## Free slots between meetings  (merge-intervals--free-gaps)

| | Base problem | Variant |
|---|---|---|
| Title | Merge overlapping intervals | Free slots between meetings |
| Twist | - | output: Return the gaps between the merged intervals instead of the merged intervals. |
| Difficulty | medium | medium |
| Statement | Each interval is a pair [start, end] with start ≤ end. Merge all intervals that overlap or touch and
return the result sorted by start. | Each meeting is [start, end] with start < end, in minutes. Meetings may overlap or touch. Return the free gaps
strictly between the first start and the last end: the intervals [a, b] with a < b where no meeting is running,
sorted by start. |
| Example | - | intervals = [[1, 3], [6, 7], [2, 4]] -> [[4, 6]]; intervals = [[1, 2], [2, 5]] -> [] |
| Optimal | Sort by start, then sweep, extending the current merged interval while the next one starts at or before its end. | O(n log n), O(n) for sorting |

## Merge only real overlaps  (merge-intervals--strict-overlap)

| | Base problem | Variant |
|---|---|---|
| Title | Merge overlapping intervals | Merge only real overlaps |
| Twist | - | condition: Intervals that only touch at an end point are not merged. |
| Difficulty | medium | medium |
| Statement | Each interval is a pair [start, end] with start ≤ end. Merge all intervals that overlap or touch and
return the result sorted by start. | Each booking is [start, end] with start < end. Two bookings overlap only if they share more than a single
instant, that is max(start1, start2) < min(end1, end2). Merge bookings that overlap, directly or through a chain
of overlaps, and return the merged intervals sorted by start. Bookings that only touch (one ends exactly when
the other starts) stay separate. |
| Example | - | intervals = [[1, 3], [3, 5], [4, 6]] -> [[1, 3], [3, 6]]; intervals = [[1, 4], [2, 3]] -> [[1, 4]] |
| Optimal | Sort by start, then sweep, extending the current merged interval while the next one starts at or before its end. | O(n log n), O(n) |

## Add one booking to a clean calendar  (merge-intervals--insert)

| | Base problem | Variant |
|---|---|---|
| Title | Merge overlapping intervals | Add one booking to a clean calendar |
| Twist | - | input: The existing intervals are already sorted and disjoint; insert one new interval in O(n). |
| Difficulty | medium | medium |
| Statement | Each interval is a pair [start, end] with start ≤ end. Merge all intervals that overlap or touch and
return the result sorted by start. | cal is a calendar of disjoint, non-touching intervals [start, end] sorted by start. Insert the interval new_iv,
merging it with every interval it overlaps or touches, and return the updated calendar (still sorted, disjoint
and non-touching). Aim for O(n) without sorting. |
| Example | - | cal = [[1, 2], [5, 7], [9, 12]], new_iv = [3, 9] -> [[1, 2], [3, 12]]; cal = [[1, 2], [5, 7]], new_iv = [3, 4] -> [[1, 2], [3, 4], [5, 7]] |
| Optimal | Sort by start, then sweep, extending the current merged interval while the next one starts at or before its end. | O(n), O(n) for the output |

## Merge without repeats  (merge-sorted-lists--drop-duplicates)

| | Base problem | Variant |
|---|---|---|
| Title | Merge two sorted linked lists | Merge without repeats |
| Twist | - | condition: The merged list must keep each value only once. |
| Difficulty | easy | easy |
| Statement | Two singly linked lists are each sorted in non-decreasing order. Splice their nodes into one sorted
list and return its head. | Two singly linked lists are each sorted in non-decreasing order and may contain repeated values. Merge them
into one list sorted in increasing order in which every value appears exactly once. Reuse the existing nodes
and return the head. |
| Example | - | a = [1, 3, 3, 7], b = [2, 3, 8] -> [1, 2, 3, 7, 8]; a = [], b = [4, 4] -> [4] |
| Optimal | Dummy head plus a tail pointer; repeatedly attach the smaller front node of the two lists. | O(n + m), O(1) |

## Merge many sorted lists  (merge-sorted-lists--k-sorted-lists)

| | Base problem | Variant |
|---|---|---|
| Title | Merge two sorted linked lists | Merge many sorted lists |
| Twist | - | structure: Merge k sorted lists (given as arrays) instead of two. |
| Difficulty | easy | medium |
| Statement | Two singly linked lists are each sorted in non-decreasing order. Splice their nodes into one sorted
list and return its head. | Each of k exam halls sends its scores as a list sorted in non-decreasing order. lists[i] is hall i's list.
Return one list with every score from every hall, sorted in non-decreasing order. |
| Example | - | lists = [[1, 4, 9], [2, 3], [], [4]] -> [1, 2, 3, 4, 4, 9]; lists = [] -> [] |
| Optimal | Dummy head plus a tail pointer; repeatedly attach the smaller front node of the two lists. | O(N log k), O(k) besides the output |

## K-th value of two sorted lists  (merge-sorted-lists--kth-of-merged)

| | Base problem | Variant |
|---|---|---|
| Title | Merge two sorted linked lists | K-th value of two sorted lists |
| Twist | - | output: Return only the k-th smallest value of the merged list, without building it. |
| Difficulty | easy | easy |
| Statement | Two singly linked lists are each sorted in non-decreasing order. Splice their nodes into one sorted
list and return its head. | Two singly linked lists are each sorted in non-decreasing order. If you merged them, what would the k-th
value (1-based) of the merged list be? Return it without changing or building any list. |
| Example | - | a = [1, 4, 6], b = [2, 3, 9], k = 4 -> 4; a = [], b = [5, 7], k = 2 -> 7 |
| Optimal | Dummy head plus a tail pointer; repeatedly attach the smaller front node of the two lists. | O(k), O(1) |

## Days until a higher price  (next-greater--wait-days)

| | Base problem | Variant |
|---|---|---|
| Title | Next taller to the right | Days until a higher price |
| Twist | - | output: Return how many steps until a greater value instead of the value itself. |
| Difficulty | medium | medium |
| Statement | For each position i of an integer array a, find the first value to the right of i that is strictly
greater than a[i]. Return those values, using -1 where no such value exists. | p[i] is a stock's closing price on day i. For each day, return how many days you have to wait until a day
with a strictly higher price. Use 0 if no later day has a higher price. |
| Example | - | p = [7, 3, 5, 8, 2] -> [3, 1, 1, 0, 0]; p = [4, 4, 4] -> [0, 0, 0] |
| Optimal | Monotonic stack of indices whose answer is still unknown; each new value pops and answers every smaller value on the stack. | O(n), O(n) |

## Next taller around the circle  (next-greater--circular)

| | Base problem | Variant |
|---|---|---|
| Title | Next taller to the right | Next taller around the circle |
| Twist | - | structure: The array is circular, so the search wraps around to the start. |
| Difficulty | medium | medium |
| Statement | For each position i of an integer array a, find the first value to the right of i that is strictly
greater than a[i]. Return those values, using -1 where no such value exists. | n people stand in a circle; a[i] is the height of person i, and person (i + 1) % n stands to the right of
person i. For each person, walk to the right around the circle and find the first person strictly taller.
Return their heights, using -1 if nobody in the circle is taller. |
| Example | - | a = [2, 5, 1, 3] -> [5, -1, 3, 5]; a = [4, 4] -> [-1, -1] |
| Optimal | Monotonic stack of indices whose answer is still unknown; each new value pops and answers every smaller value on the stack. | O(n), O(n) |

## Next jump of at least k  (next-greater--by-margin)

| | Base problem | Variant |
|---|---|---|
| Title | Next taller to the right | Next jump of at least k |
| Twist | - | condition: The next value to the right must be greater by at least k, not just greater. |
| Difficulty | medium | medium |
| Statement | For each position i of an integer array a, find the first value to the right of i that is strictly
greater than a[i]. Return those values, using -1 where no such value exists. | a[i] is a player's rating after game i. For each game i, find the first later game j > i where the rating is at
least k points higher (a[j] >= a[i] + k). Return a list with a[j] for each i, or -1 if there is no such game. |
| Example | - | a = [10, 12, 11, 20, 13], k = 5 -> [20, 20, 20, -1, -1]; a = [5, 1, 7, 9], k = 3 -> [9, 7, -1, -1] |
| Optimal | Monotonic stack of indices whose answer is still unknown; each new value pops and answers every smaller value on the stack. | O(n log n), O(n) |

## Biggest island  (number-of-islands--largest-area)

| | Base problem | Variant |
|---|---|---|
| Title | Count islands in a grid | Biggest island |
| Twist | - | output: Return the size of the biggest island instead of the number of islands. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 1s (land) and 0s (water). Land cells that share an edge belong to the same
island. Return the number of islands. | grid is a map of 1s (land) and 0s (water). Land cells sharing an edge belong to the same island. Return the
number of cells in the largest island, or 0 if there is no land. |
| Example | - | grid = [[1, 1, 0], [0, 1, 0], [1, 0, 1]] -> 3; grid = [[0, 0], [0, 0]] -> 0 |
| Optimal | Scan every cell; each unvisited land cell starts a BFS/DFS that marks its whole island. | O(rows * cols), O(rows * cols) |

## Islands away from the edge  (number-of-islands--closed)

| | Base problem | Variant |
|---|---|---|
| Title | Count islands in a grid | Islands away from the edge |
| Twist | - | condition: Only count islands that don't touch the edge of the map. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 1s (land) and 0s (water). Land cells that share an edge belong to the same
island. Return the number of islands. | grid is a map of 1s (land) and 0s (water); the area outside the map is open sea. Land cells sharing an edge form
an island. Count the islands that have no cell on the border of the map (first or last row or column). |
| Example | - | grid = [[1, 0, 0, 0], [0, 1, 1, 0], [0, 0, 0, 1]] -> 1; grid = [[0, 0, 0], [0, 1, 0], [0, 0, 0]] -> 1 |
| Optimal | Scan every cell; each unvisited land cell starts a BFS/DFS that marks its whole island. | O(rows * cols), O(rows * cols) |

## Islands big enough to settle  (number-of-islands--min-size)

| | Base problem | Variant |
|---|---|---|
| Title | Count islands in a grid | Islands big enough to settle |
| Twist | - | constraint: Only islands with at least m cells count. |
| Difficulty | medium | medium |
| Statement | grid is a rectangle of 1s (land) and 0s (water). Land cells that share an edge belong to the same
island. Return the number of islands. | grid is a map of 1s (land) and 0s (water). Land cells sharing an edge form an island. A settlement needs an
island of at least m cells. Return how many islands are big enough. |
| Example | - | grid = [[1, 1, 0, 1], [0, 1, 0, 0], [0, 0, 1, 1]], m = 2 -> 2; grid = [[1, 0, 1]], m = 1 -> 2 |
| Optimal | Scan every cell; each unvisited land cell starts a BFS/DFS that marks its whole island. | O(rows * cols), O(rows * cols) |

## Reverse in blocks of k  (reverse-list--groups-of-k)

| | Base problem | Variant |
|---|---|---|
| Title | Reverse a linked list | Reverse in blocks of k |
| Twist | - | structure: Reverse the list in groups of k nodes; a final group shorter than k stays as it is. |
| Difficulty | easy | medium |
| Statement | Reverse a singly linked list and return the new head. | Given the head of a singly linked list and an integer k, reverse the nodes in each consecutive block of k
nodes. If the last block has fewer than k nodes, leave it in its original order. Rearrange the nodes
themselves (don't just swap values) and return the new head. |
| Example | - | head = [1, 2, 3, 4, 5], k = 2 -> [2, 1, 4, 3, 5]; head = [1, 2, 3, 4, 5], k = 3 -> [3, 2, 1, 4, 5] |
| Optimal | Walk the list once, re-pointing each node's next to the previous node, using three pointers (prev, cur, next). | O(n), O(1) |

## Reverse a section of a list  (reverse-list--between)

| | Base problem | Variant |
|---|---|---|
| Title | Reverse a linked list | Reverse a section of a list |
| Twist | - | constraint: Reverse only the nodes from position l to position r. |
| Difficulty | easy | medium |
| Statement | Reverse a singly linked list and return the new head. | A playlist is a singly linked list of song IDs. Reverse the order of the songs from position l to position r
(1-based, inclusive) in one pass and return the head of the playlist. Positions outside l..r keep their
places. |
| Example | - | head = [10, 20, 30, 40, 50], l = 2, r = 4 -> [10, 40, 30, 20, 50]; head = [5], l = 1, r = 1 -> [5] |
| Optimal | Walk the list once, re-pointing each node's next to the previous node, using three pointers (prev, cur, next). | O(n), O(1) |

## Flip the back half  (reverse-list--second-half)

| | Base problem | Variant |
|---|---|---|
| Title | Reverse a linked list | Flip the back half |
| Twist | - | condition: Reverse only the second half of the list. |
| Difficulty | easy | easy |
| Statement | Reverse a singly linked list and return the new head. | Given the head of a singly linked list with n nodes, reverse the order of its last n // 2 nodes and leave the
first n - n // 2 nodes (which includes the middle node when n is odd) where they are. Return the head. |
| Example | - | head = [1, 2, 3, 4, 5] -> [1, 2, 3, 5, 4]; head = [1, 2, 3, 4] -> [1, 2, 4, 3] |
| Optimal | Walk the list once, re-pointing each node's next to the previous node, using three pointers (prev, cur, next). | O(n), O(1) |

## How far was it rotated?  (rotated-search--rotation-count)

| | Base problem | Variant |
|---|---|---|
| Title | Search a rotated sorted list | How far was it rotated? |
| Twist | - | output: Return how far the list was rotated (the index of the smallest value). |
| Difficulty | medium | medium |
| Statement | A list of distinct integers was sorted in increasing order and then rotated (its first part moved to the
end). Given the rotated list a and a value x, return the index of x in a, or -1. Aim for O(log n). | A list of distinct integers was sorted in increasing order and then rotated: its first r elements were moved,
in order, to the end (0 ≤ r < n). Given the rotated list a, return r. Aim for O(log n). |
| Example | - | a = [15, 18, 2, 3, 6, 12] -> 4; a = [1, 2, 3] -> 0 |
| Optimal | In each binary-search step one half is sorted; decide whether x lies in the sorted half and discard the other. | O(log n), O(1) |

## Search a rotated list with repeats  (rotated-search--contains-duplicates)

| | Base problem | Variant |
|---|---|---|
| Title | Search a rotated sorted list | Search a rotated list with repeats |
| Twist | - | input: Values may repeat; return whether x is present. |
| Difficulty | medium | medium |
| Statement | A list of distinct integers was sorted in increasing order and then rotated (its first part moved to the
end). Given the rotated list a and a value x, return the index of x in a, or -1. Aim for O(log n). | A list of integers (repeats allowed) was sorted in non-decreasing order and then rotated (its first part moved
to the end). Given the rotated list a and a value x, return true if x is in a.
Try to make it O(log n) when there aren't many repeats. |
| Example | - | a = [4, 5, 5, 1, 2, 4], x = 1 -> True; a = [2, 2, 3, 2, 2], x = 4 -> False |
| Optimal | In each binary-search step one half is sorted; decide whether x lies in the sorted half and discard the other. | O(log n) typical, O(n) worst case, O(1) |

## How many values are below x?  (rotated-search--count-below)

| | Base problem | Variant |
|---|---|---|
| Title | Search a rotated sorted list | How many values are below x? |
| Twist | - | combine: Combine finding the rotation point with lower-bound counting. |
| Difficulty | medium | medium |
| Statement | A list of distinct integers was sorted in increasing order and then rotated (its first part moved to the
end). Given the rotated list a and a value x, return the index of x in a, or -1. Aim for O(log n). | A list of distinct integers was sorted in increasing order and then rotated. Given the rotated list a and a
value x, return how many elements of a are strictly less than x. Aim for O(log n). |
| Example | - | a = [6, 9, 1, 3, 4], x = 5 -> 3; a = [6, 9, 1, 3, 4], x = 1 -> 0 |
| Optimal | In each binary-search step one half is sorted; decide whether x lies in the sorted half and discard the other. | O(log n), O(1) |

## Long enough stretches with sum k  (subarray-sum-k--min-length)

| | Base problem | Variant |
|---|---|---|
| Title | Count subarrays with a given sum | Long enough stretches with sum k |
| Twist | - | constraint: Only subarrays of length at least L count. |
| Difficulty | medium | medium |
| Statement | Given an integer array a (values may be negative) and an integer k, count the contiguous non-empty
subarrays whose elements add up to exactly k. | a[i] is a shop's profit (possibly negative) on day i. Count the stretches of consecutive days that are
at least L days long and whose total profit is exactly k. |
| Example | - | a = [2, -1, 1, 2, 0], k = 2, l = 2 -> 4; a = [5], k = 5, l = 1 -> 1 |
| Optimal | Prefix sums with a hash map counting how often each prefix sum has appeared; a subarray (i, j] sums to k when prefix[j] - prefix[i] == k. | O(n), O(n) |

## Longest run with sum k  (subarray-sum-k--longest)

| | Base problem | Variant |
|---|---|---|
| Title | Count subarrays with a given sum | Longest run with sum k |
| Twist | - | output: Return the length of the longest subarray with sum k instead of counting them. |
| Difficulty | medium | medium |
| Statement | Given an integer array a (values may be negative) and an integer k, count the contiguous non-empty
subarrays whose elements add up to exactly k. | a[i] is the change in a player's score in round i (it can be negative). Find the longest run of
consecutive rounds whose changes add up to exactly k, and return its length. Return 0 if there is none. |
| Example | - | a = [1, -1, 5, -2, 3], k = 3 -> 4; a = [2, 4], k = 1 -> 0 |
| Optimal | Prefix sums with a hash map counting how often each prefix sum has appeared; a subarray (i, j] sums to k when prefix[j] - prefix[i] == k. | O(n), O(n) |

## Stretches divisible by m  (subarray-sum-k--divisible)

| | Base problem | Variant |
|---|---|---|
| Title | Count subarrays with a given sum | Stretches divisible by m |
| Twist | - | condition: Count subarrays whose sum is divisible by m instead of equal to k. |
| Difficulty | medium | medium |
| Statement | Given an integer array a (values may be negative) and an integer k, count the contiguous non-empty
subarrays whose elements add up to exactly k. | A machine logs signed readings a[0..n-1]. Count the stretches of consecutive readings whose total is
divisible by m (a total of 0 counts as divisible). |
| Example | - | a = [4, 5, 0, -2, -3, 1], m = 5 -> 7; a = [3], m = 2 -> 0 |
| Optimal | Prefix sums with a hash map counting how often each prefix sum has appeared; a subarray (i, j] sums to k when prefix[j] - prefix[i] == k. | O(n), O(m) |

## Every way to make the total  (subset-sum-count--list-subsets)

| | Base problem | Variant |
|---|---|---|
| Title | Count subsets with a target sum | Every way to make the total |
| Twist | - | output: List the subsets themselves (as index lists) instead of counting them. |
| Difficulty | medium | medium |
| Statement | Given a list of positive integers a (n ≤ 20) and a target t, count the subsets of positions whose values
add up to exactly t. Different positions count as different subsets even if the values are equal. | a lists the prices of items (positive integers). List every set of items whose prices add up to exactly t.
Describe each set by its item positions in increasing order, and return the sets in lexicographic order
(compare position lists element by element; a list that is a prefix of another comes first). |
| Example | - | a = [2, 3, 5, 1], t = 5 -> [[0, 1], [2]]; a = [1, 1, 1], t = 2 -> [[0, 1], [0, 2], [1, 2]] |
| Optimal | Backtracking include/exclude over each position, pruning when the running sum passes t (values are positive). | O(2^n * n), O(n) besides the output |

## Exactly m items, exact total  (subset-sum-count--exactly-m-items)

| | Base problem | Variant |
|---|---|---|
| Title | Count subsets with a target sum | Exactly m items, exact total |
| Twist | - | constraint: The subset must contain exactly m items. |
| Difficulty | medium | medium |
| Statement | Given a list of positive integers a (n ≤ 20) and a target t, count the subsets of positions whose values
add up to exactly t. Different positions count as different subsets even if the values are equal. | a lists the weights of n parcels (positive integers). A box must hold exactly m parcels with a total weight of
exactly t. Count the different sets of parcel positions that work. |
| Example | - | a = [1, 2, 3, 4], m = 2, t = 5 -> 2; a = [5, 5, 5], m = 2, t = 10 -> 3 |
| Optimal | Backtracking include/exclude over each position, pruning when the running sum passes t (values are positive). | O(2^n) worst case with pruning, or O(n * m * t) DP, O(n) recursion, or O(m * t) for the DP |

## Ways to pay with unlimited coins  (subset-sum-count--unlimited-reuse)

| | Base problem | Variant |
|---|---|---|
| Title | Count subsets with a target sum | Ways to pay with unlimited coins |
| Twist | - | condition: Each value may be used any number of times; count combinations of values. |
| Difficulty | medium | medium |
| Statement | Given a list of positive integers a (n ≤ 20) and a target t, count the subsets of positions whose values
add up to exactly t. Different positions count as different subsets even if the values are equal. | A machine accepts coins with the distinct values in a, and you have as many of each as you like. Count the
different combinations of coins that add up to exactly t. Order doesn't matter: 2 + 3 and 3 + 2 are the same
combination. Paying 0 (t = 0) has exactly one combination: no coins. |
| Example | - | a = [1, 2, 5], t = 5 -> 4; a = [2], t = 3 -> 0 |
| Optimal | Backtracking include/exclude over each position, pruning when the running sum passes t (values are positive). | O(n * t), O(t) |

## Nearest leaf from the root  (tree-depth--shortest-leaf)

| | Base problem | Variant |
|---|---|---|
| Title | Height of a binary tree | Nearest leaf from the root |
| Twist | - | output: Return the number of nodes on the shortest root-to-leaf path instead of the longest. |
| Difficulty | easy | easy |
| Statement | Return the number of nodes on the longest path from the root of a binary tree down to a leaf.
An empty tree has height 0. | A leaf is a node with no children. Return the number of nodes on the shortest path from the root of a binary
tree down to a leaf. An empty tree returns 0. |
| Example | - | root = [3, 9, 20, null, null, 15, 7] -> 2; root = [1, null, 2, null, 3] -> 3 |
| Optimal | Recursive (or BFS level count) depth = 1 + max(depth(left), depth(right)). | O(n), O(width of the tree) |

## Longest path in a tree  (tree-depth--longest-path)

| | Base problem | Variant |
|---|---|---|
| Title | Height of a binary tree | Longest path in a tree |
| Twist | - | condition: The path may start and end at any nodes, not only go down from the root. |
| Difficulty | easy | medium |
| Statement | Return the number of nodes on the longest path from the root of a binary tree down to a leaf.
An empty tree has height 0. | A path in a binary tree is a sequence of nodes where each pair of neighbours is connected by an edge, and no
node repeats. The path doesn't have to pass through the root. Return the number of edges on the longest path.
An empty tree or a single node returns 0. |
| Example | - | root = [1, 2, 3, 4, 5] -> 3; root = [1, 2, null, 3, 4, 5, null, null, 6] -> 4 |
| Optimal | Recursive (or BFS level count) depth = 1 + max(depth(left), depth(right)). | O(n), O(h) for the stack and heights |

## Deepest safe path from the root  (tree-depth--under-cap)

| | Base problem | Variant |
|---|---|---|
| Title | Height of a binary tree | Deepest safe path from the root |
| Twist | - | constraint: Only nodes with value at most cap may be used on the downward path from the root. |
| Difficulty | easy | easy |
| Statement | Return the number of nodes on the longest path from the root of a binary tree down to a leaf.
An empty tree has height 0. | Each node of a binary tree holds a danger level. Starting at the root you may walk down to a child, but only
through nodes whose danger level is at most cap (the root too). You may stop at any node. Return the largest
number of nodes on such a walk, or 0 if the root itself is too dangerous or the tree is empty. |
| Example | - | root = [2, 5, 1, 1, null, 3, 0], cap = 2 -> 3; root = [9, 1, 1], cap = 5 -> 0 |
| Optimal | Recursive (or BFS level count) depth = 1 + max(depth(left), depth(right)). | O(n), O(width) for BFS |

## Close pair with a target sum  (two-sum--within-k)

| | Base problem | Variant |
|---|---|---|
| Title | Pair with a target sum | Close pair with a target sum |
| Twist | - | constraint: The two positions may be at most k apart, and the nearest partner wins. |
| Difficulty | easy | easy |
| Statement | You are given a list of integers a and an integer target. Find two different positions i < j with
a[i] + a[j] == target. If several pairs work, return the one with the smallest j, and for that j the
smallest i. Return [-1, -1] if there is none. | A sensor writes one integer reading per second into a list a. You want two readings taken close together
whose sum is exactly target: positions i < j with a[i] + a[j] == target and j - i <= k.

Return [i, j]. If several pairs work, choose the smallest j, and for that j the largest i (the nearest
earlier reading). Return [-1, -1] if no pair works. |
| Example | - | a = [3, 1, 4, 2, 3], target = 6, k = 2 -> [2, 3]; a = [5, 0, 0, 5], target = 10, k = 2 -> [-1, -1] |
| Optimal | Scan once and keep a hash map from value to earliest index, looking up target - a[j] before inserting a[j]. | O(n), O(n) |

## How many pairs make the target?  (two-sum--count-pairs)

| | Base problem | Variant |
|---|---|---|
| Title | Pair with a target sum | How many pairs make the target? |
| Twist | - | output: Count every pair that sums to the target instead of returning one. |
| Difficulty | easy | easy |
| Statement | You are given a list of integers a and an integer target. Find two different positions i < j with
a[i] + a[j] == target. If several pairs work, return the one with the smallest j, and for that j the
smallest i. Return [-1, -1] if there is none. | A shop sells items with prices a[0..n-1]. A gift card is worth exactly target. Count the pairs of
different items (positions i < j) whose prices add up to exactly target. |
| Example | - | a = [1, 5, 3, 3, 7], target = 6 -> 2; a = [2, 2, 2], target = 4 -> 3 |
| Optimal | Scan once and keep a hash map from value to earliest index, looking up target - a[j] before inserting a[j]. | O(n), O(n) |

## One from each list  (two-sum--two-lists)

| | Base problem | Variant |
|---|---|---|
| Title | Pair with a target sum | One from each list |
| Twist | - | structure: The two numbers come from two different lists. |
| Difficulty | easy | easy |
| Statement | You are given a list of integers a and an integer target. Find two different positions i < j with
a[i] + a[j] == target. If several pairs work, return the one with the smallest j, and for that j the
smallest i. Return [-1, -1] if there is none. | Two teams post their task estimates: team A's estimates are a, team B's are b. Pair one task from A with
one from B so that a[i] + b[j] == target.

Return [i, j]. If several pairs work, choose the smallest i, and for that i the smallest j.
Return [-1, -1] if no pair works. |
| Example | - | a = [4, 1, 6], b = [5, 6, 3], target = 7 -> [0, 2]; a = [3, 8], b = [1, 9], target = 100 -> [-1, -1] |
| Optimal | Scan once and keep a hash map from value to earliest index, looking up target - a[j] before inserting a[j]. | O(n + m), O(m) |

## Where do the brackets break?  (valid-brackets--first-error)

| | Base problem | Variant |
|---|---|---|
| Title | Balanced brackets | Where do the brackets break? |
| Twist | - | output: Return the position where the string first goes wrong instead of true or false. |
| Difficulty | easy | easy |
| Statement | A string s contains only the characters ( ) [ ] { }. Return true if every opening bracket is closed by
the same kind of bracket in the correct order, and false otherwise. | A code editor highlights the first bracket error. s contains only ( ) [ ] { }. Read s from left to right:
- if a closing bracket has no matching opening bracket waiting (none open, or the most recent open one is of
  a different kind), return its index;
- if you reach the end with brackets still open, return len(s);
- if s is balanced, return -1. |
| Example | - | s = "([)]" -> 2; s = "{[]" -> 3; s = "()[]{}" -> -1 |
| Optimal | Push opening brackets on a stack; each closing bracket must match the top of the stack; the stack must be empty at the end. | O(n), O(n) |

## Brackets with jokers  (valid-brackets--wildcards)

| | Base problem | Variant |
|---|---|---|
| Title | Balanced brackets | Brackets with jokers |
| Twist | - | condition: Only round brackets, plus * which can stand for (, ) or nothing. |
| Difficulty | easy | medium |
| Statement | A string s contains only the characters ( ) [ ] { }. Return true if every opening bracket is closed by
the same kind of bracket in the correct order, and false otherwise. | s contains only '(', ')' and '*'. Each '*' is a joker that you may replace with '(' or ')' or remove.
Return true if there is some way to replace the jokers so that the result is a balanced bracket string
(the empty string counts as balanced). |
| Example | - | s = "(*))" -> True; s = ")*(" -> False |
| Optimal | Push opening brackets on a stack; each closing bracket must match the top of the stack; the stack must be empty at the end. | O(n), O(1) |

## Balanced and not too deep  (valid-brackets--max-depth)

| | Base problem | Variant |
|---|---|---|
| Title | Balanced brackets | Balanced and not too deep |
| Twist | - | constraint: Balanced is not enough; nesting may never go deeper than d. |
| Difficulty | easy | easy |
| Statement | A string s contains only the characters ( ) [ ] { }. Return true if every opening bracket is closed by
the same kind of bracket in the correct order, and false otherwise. | A config format allows nested brackets but the parser has a small stack. s contains only ( ) [ ] { }.
Return true if s is balanced (every opener closed by the same kind in the right order) AND at no point are
more than d brackets open at once. |
| Example | - | s = "([]{})", d = 2 -> True; s = "([{}])", d = 2 -> False |
| Optimal | Push opening brackets on a stack; each closing bracket must match the top of the stack; the stack must be empty at the end. | O(n), O(min(n, d)) |

## Tank with a minimum width  (widest-container--min-gap)

| | Base problem | Variant |
|---|---|---|
| Title | Two walls holding the most water | Tank with a minimum width |
| Twist | - | constraint: The two walls must be at least d positions apart. |
| Difficulty | medium | medium |
| Statement | h[i] is the height of a vertical wall at position i. Pick two walls i < j; together with the floor they
hold (j - i) * min(h[i], h[j]) units of water. Return the largest amount any pair can hold. | h[i] is the height of a wall at position i. A pair of walls i < j holds (j - i) * min(h[i], h[j]) units of
water. Safety rules say the walls of a tank must be at least d positions apart (j - i >= d).
Return the most water any allowed pair holds, or 0 if no pair is allowed. |
| Example | - | h = [5, 9, 1, 2, 6], d = 3 -> 20; h = [3, 3], d = 2 -> 0 |
| Optimal | Two pointers from both ends, always moving the shorter wall inward, because the shorter wall limits every pair it is part of. | O(n), O(1) |

## Thick walls  (widest-container--thick-walls)

| | Base problem | Variant |
|---|---|---|
| Title | Two walls holding the most water | Thick walls |
| Twist | - | condition: Walls take up a cell, so a pair i < j holds (j - i - 1) * min(h[i], h[j]). |
| Difficulty | medium | medium |
| Statement | h[i] is the height of a vertical wall at position i. Pick two walls i < j; together with the floor they
hold (j - i) * min(h[i], h[j]) units of water. Return the largest amount any pair can hold. | h[i] is the height of a one-cell-thick wall at position i. Water held between walls i < j fills only the
cells strictly between them, so the pair holds (j - i - 1) * min(h[i], h[j]) units (nothing else between
them counts, even taller walls). Return the most water any pair holds. |
| Example | - | h = [3, 1, 4, 2, 3] -> 9; h = [5, 5] -> 0 |
| Optimal | Two pointers from both ends, always moving the shorter wall inward, because the shorter wall limits every pair it is part of. | O(n), O(1) |

## Tank with a lid  (widest-container--level-cap)

| | Base problem | Variant |
|---|---|---|
| Title | Two walls holding the most water | Tank with a lid |
| Twist | - | constraint: The water level can never go above a fixed cap c. |
| Difficulty | medium | medium |
| Statement | h[i] is the height of a vertical wall at position i. Pick two walls i < j; together with the floor they
hold (j - i) * min(h[i], h[j]) units of water. Return the largest amount any pair can hold. | h[i] is the height of a wall at position i. A pair i < j would hold (j - i) * min(h[i], h[j]) units of water,
but the tank has a lid at height c, so the water level is at most c: the pair holds
(j - i) * min(h[i], h[j], c). Return the most water any pair holds. |
| Example | - | h = [2, 8, 7, 1, 8], c = 5 -> 15; h = [6, 1, 6], c = 10 -> 12 |
| Optimal | Two pointers from both ends, always moving the shorter wall inward, because the shorter wall limits every pair it is part of. | O(n), O(1) |

