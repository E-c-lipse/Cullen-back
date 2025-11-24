from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List


class DisjointSet:
    """Union-Find (Disjoint Set Union) data structure."""

    def __init__(self) -> None:
        self.parent: Dict[int, int] = {}
        self.rank: Dict[int, int] = defaultdict(int)

    def __contains__(self, item: int) -> bool:  # pragma: no cover - convenience helper
        return item in self.parent

    def make_set(self, item: int) -> None:
        if item not in self.parent:
            self.parent[item] = item
            self.rank[item] = 0

    def find(self, item: int) -> int:
        if item not in self.parent:
            raise KeyError(f"Item {item} not found in disjoint set")
        if self.parent[item] != item:
            self.parent[item] = self.find(self.parent[item])
        return self.parent[item]

    def union(self, a: int, b: int) -> None:
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return
        rank_a = self.rank[root_a]
        rank_b = self.rank[root_b]
        if rank_a < rank_b:
            self.parent[root_a] = root_b
        elif rank_a > rank_b:
            self.parent[root_b] = root_a
        else:
            self.parent[root_b] = root_a
            self.rank[root_a] += 1

    def groups(self) -> Dict[int, List[int]]:
        result: Dict[int, List[int]] = defaultdict(list)
        for item in self.parent:
            root = self.find(item)
            result[root].append(item)
        return result

    def ensure_all(self, items: Iterable[int]) -> None:
        for item in items:
            self.make_set(item)
