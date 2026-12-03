"""AST mutation engine for Python reference solutions (gate G3).

Each mutant changes exactly ONE thing in the reference solution. Good feature tests must fail on it.
Only lines changed by the solution are mutated (for files that already existed), so we test the new
behaviour rather than old code.
"""
from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass

CMP_SWAP: dict[type, type] = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
    ast.Is: ast.IsNot, ast.IsNot: ast.Is,
}
BIN_SWAP: dict[type, type] = {
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv,
}
CALL_SWAP = {"min": "max", "max": "min", "any": "all", "all": "any"}
SYMBOL = {
    ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
    ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not", ast.Add: "+", ast.Sub: "-",
    ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.And: "and", ast.Or: "or",
}


@dataclass
class Mutant:
    file: str
    mutant_id: str
    description: str
    lineno: int
    source: str


class _Mutator(ast.NodeTransformer):
    def __init__(self, target: int, allowed: set[int] | None):
        self.target = target
        self.allowed = allowed
        self.count = 0
        self.description = ""
        self.lineno = 0

    def _ok(self, node: ast.AST) -> bool:
        return self.allowed is None or getattr(node, "lineno", -1) in self.allowed

    def _hit(self, node: ast.AST, desc: str) -> bool:
        idx = self.count
        self.count += 1
        if idx == self.target:
            self.description, self.lineno = desc, getattr(node, "lineno", 0)
            return True
        return False

    def visit_Compare(self, node: ast.Compare):
        self.generic_visit(node)
        if self._ok(node):
            for i, op in enumerate(node.ops):
                new = CMP_SWAP.get(type(op))
                if new and self._hit(node, f"compare `{SYMBOL[type(op)]}` -> `{SYMBOL[new]}`"):
                    node.ops[i] = new()
        return node

    def visit_BinOp(self, node: ast.BinOp):
        self.generic_visit(node)
        new = BIN_SWAP.get(type(node.op))
        if new and self._ok(node) and self._hit(node, f"operator `{SYMBOL[type(node.op)]}` -> `{SYMBOL[new]}`"):
            node.op = new()
        return node

    def visit_BoolOp(self, node: ast.BoolOp):
        self.generic_visit(node)
        if self._ok(node):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            if self._hit(node, f"boolean `{SYMBOL[type(node.op)]}` -> `{SYMBOL[new]}`"):
                node.op = new()
        return node

    def visit_UnaryOp(self, node: ast.UnaryOp):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self._ok(node) and self._hit(node, "remove `not`"):
            return node.operand
        return node

    def visit_Constant(self, node: ast.Constant):
        if not self._ok(node):
            return node
        v = node.value
        if isinstance(v, bool):
            if self._hit(node, f"constant {v} -> {not v}"):
                return ast.copy_location(ast.Constant(not v), node)
        elif isinstance(v, (int, float)):
            if self._hit(node, f"constant {v} -> {v + 1}"):
                return ast.copy_location(ast.Constant(v + 1), node)
        return node

    def visit_Call(self, node: ast.Call):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in CALL_SWAP and self._ok(node):
            new = CALL_SWAP[node.func.id]
            if self._hit(node, f"call `{node.func.id}()` -> `{new}()`"):
                node.func = ast.copy_location(ast.Name(id=new, ctx=ast.Load()), node.func)
        return node

    def visit_Raise(self, node: ast.Raise):
        self.generic_visit(node)
        if self._ok(node) and self._hit(node, "remove `raise`"):
            return ast.copy_location(ast.Pass(), node)
        return node


def changed_lines(before: str | None, after: str) -> set[int] | None:
    """1-based line numbers in `after` that were added/changed. None means 'whole file is new'."""
    if before is None:
        return None
    sm = difflib.SequenceMatcher(a=before.splitlines(), b=after.splitlines(), autojunk=False)
    lines: set[int] = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            lines.update(range(j1 + 1, j2 + 1))
    return lines


def generate_mutants(rel: str, source: str, allowed: set[int] | None = None,
                     limit: int | None = None) -> list[Mutant]:
    tree = ast.parse(source)
    counter = _Mutator(target=-1, allowed=allowed)
    counter.visit(tree)
    total = counter.count
    indices = list(range(total))
    if limit and total > limit:  # deterministic, evenly spread sample
        step = total / limit
        indices = sorted({int(i * step) for i in range(limit)})
    baseline = ast.unparse(ast.parse(source))
    mutants: list[Mutant] = []
    for idx in indices:
        t = ast.parse(source)
        m = _Mutator(target=idx, allowed=allowed)
        t = m.visit(t)
        ast.fix_missing_locations(t)
        new_src = ast.unparse(t)
        if new_src == baseline:
            continue
        mutants.append(Mutant(rel, f"{rel}#{idx}", m.description, m.lineno, new_src + "\n"))
    return mutants
