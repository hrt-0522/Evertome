"""掲載コードで使える書き方：データ構造の自然なコードを通し、環境の内側には届かせない。"""

import pytest

from evertome.generation.application.site.lab_policy import inspect_source

LINKED_LIST = """
class Node:
    def __init__(self, value, next=None):
        self.value = value
        self.next = next

class LinkedList:
    def __init__(self):
        self.head = None
        self._size = 0
    def push(self, value):
        self.head = Node(value, self.head)
        self._size += 1
    def __iter__(self):
        node = self.head
        while node:
            yield node.value
            node = node.next
    def __len__(self):
        return self._size

items = LinkedList()
for word in ["c", "b", "a"]:
    items.push(word)
print(list(items), len(items))
"""
STACK = """
stack = [1, 2]
stack.append(3)
try:
    while True:
        print(stack.pop())
except IndexError as error:
    print("空", isinstance(error, IndexError))
"""
QUEUE = """
from collections import deque, defaultdict, Counter
near = defaultdict(list)
for a, b in [("A", "B"), ("A", "C"), ("B", "D")]:
    near[a].append(b)
line, seen = deque(["A"]), {"A"}
while line:
    town = line.popleft()
    print(town, end=" ")
    for other in near[town]:
        if other not in seen:
            seen.add(other)
            line.append(other)
print(Counter("abca").most_common(1))
"""
HEAP = """
import heapq, bisect, random
heap = [5, 2, 8]
heapq.heapify(heap)
heapq.heappush(heap, 1)
print(heapq.heappop(heap), sorted({x * x for x in heap}), bisect.bisect_left([1, 3, 5], 3))
random.seed(1)
data = list(range(5))
random.shuffle(data)
print(sorted(data), sum(x for x in data))
"""
TREE = """
class Tree:
    def __init__(self, key: int) -> None:
        self.key, self.left, self.right = key, None, None
    def insert(self, key: int) -> None:
        if key < self.key:
            if self.left is None:
                self.left = Tree(key)
            else:
                self.left.insert(key)
        elif self.right is None:
            self.right = Tree(key)
        else:
            self.right.insert(key)
def walk(node):
    if node:
        yield from walk(node.left)
        yield node.key
        yield from walk(node.right)
root = Tree(5)
for key in [2, 8, 1]:
    root.insert(key)
print(list(walk(root)))
table = {"a": 1, "b": 2}
del table["a"]
for key, value in table.items():
    print(f"{key}={value:>3}")
"""
OUTPUTS = {
    LINKED_LIST: "['a', 'b', 'c'] 3",
    STACK: "3\n2\n1\n空 True",
    QUEUE: "A B C D [('a', 2)]",
    HEAP: "1 [4, 25, 64] 1\n[0, 1, 2, 3, 4] 10",
    TREE: "[1, 2, 5, 8]\nb=  2",
}


@pytest.mark.parametrize("source", OUTPUTS)
def test_natural_data_structure_code_is_accepted(source):
    inspect_source(source)


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "from collections import abc",
        "from os import system",
        "from math import *",
        "print((1).__class__)",
        "class A:\n    def __del__(self): pass",
        "class A:\n    def __getattribute__(self, name): pass",
        "class A(metaclass=type): pass",
        "def f(__builtins__): pass",
        "__builtins__ = 1",
        # 自分で名前を定義しても、モジュールと実行の枠の中には届かない
        "import numpy as np\nclass A:\n    def __init__(self): self.load = 1\nnp.load('x')",
        "import numpy as np\nclass A:\n    lib = 1\nother = np",
        "import sys\nclass A:\n    modules = 1\nsys.modules",
        "class A:\n    def __init__(self): self.gi_frame = 1",
        "class A:\n    f_globals = 1",
        "def tb_frame(): pass\nx = tb_frame\n(1).tb_frame",
        "import numpy as np\nnp.array = 1",
        "import matplotlib.pyplot as plt\nfig = plt.figure()\nfig.savefig = print",
        "'{0}'.format(1)",
        "global_name = globals()",
        "class A:\n    def eval(self): pass\nA().unknown",
        "nonlocal __x",
        "try:\n    1\nexcept Exception as __e:\n    pass",
    ],
)
def test_the_inside_stays_out_of_reach(source):
    with pytest.raises((ValueError, SyntaxError)):
        inspect_source(source)
