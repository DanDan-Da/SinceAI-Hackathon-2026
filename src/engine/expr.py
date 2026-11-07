"""Safe, deterministic expression evaluator for rule files.

Whitelisted `ast` nodes only (numbers, names, + - * / **, comparisons incl. chained, and/or/not,
min/max/abs). No eval/exec, no attribute access, no subscripts, no other calls. Arithmetic is exact
`Decimal` over closed intervals, so a point value is the degenerate interval [v, v] and an unknown with a
range is a real interval. Comparisons are three-valued: True (always), False (never), None (depends).
"""
import ast
from dataclasses import dataclass
from decimal import Decimal

Tri = bool | None
ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.BoolOp, ast.Constant, ast.Name,
           ast.Call, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd,
           ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq, ast.And, ast.Or, ast.Not)
FUNCTIONS = ('min', 'max', 'abs')


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True)
class Interval:
    lo: Decimal
    hi: Decimal

    def __post_init__(self):
        if self.lo > self.hi:
            raise ExpressionError(f'Empty interval [{self.lo}, {self.hi}]')

    @property
    def is_point(self) -> bool:
        return self.lo == self.hi

    def __add__(self, o):
        return Interval(self.lo + o.lo, self.hi + o.hi)

    def __sub__(self, o):
        return Interval(self.lo - o.hi, self.hi - o.lo)

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __mul__(self, o):
        p = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return Interval(min(p), max(p))

    def __truediv__(self, o):
        if o.lo <= 0 <= o.hi:
            raise ExpressionError('Division by an interval that contains zero')
        return self * Interval(1 / o.hi, 1 / o.lo)

    def power(self, n: int):
        lo, hi = self.lo ** n, self.hi ** n
        if n == 0:
            return Interval(Decimal(1), Decimal(1))
        if n % 2 == 1:
            return Interval(lo, hi)
        if self.lo >= 0:
            return Interval(lo, hi)
        if self.hi <= 0:
            return Interval(hi, lo)
        return Interval(Decimal(0), max(lo, hi))

    def __str__(self):
        return f'{self.lo.normalize():f}' if self.is_point else f'[{self.lo.normalize():f}, {self.hi.normalize():f}]'


def point(value) -> Interval:
    v = value if isinstance(value, Decimal) else Decimal(str(value))
    return Interval(v, v)


def parse(text: str) -> ast.Expression:
    try:
        tree = ast.parse(text.strip(), mode='eval')
    except SyntaxError as exc:
        raise ExpressionError(f'Invalid expression {text!r}: {exc.msg}') from exc
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED):
            raise ExpressionError(f'{type(node).__name__} is not allowed in rule expressions: {text!r}')
        if isinstance(node, ast.Constant) and (isinstance(node.value, bool) or not isinstance(node.value, (int, float))):
            raise ExpressionError(f'Only numeric constants are allowed: {text!r}')
        if isinstance(node, ast.Name) and node.id.startswith('_'):
            raise ExpressionError(f'Names may not start with an underscore: {node.id!r}')
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS or node.keywords:
                raise ExpressionError(f'Only {", ".join(FUNCTIONS)} may be called, positionally: {text!r}')
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            e = node.right
            if not (isinstance(e, ast.Constant) and isinstance(e.value, int) and e.value >= 0):
                raise ExpressionError('The exponent must be a non-negative integer constant')
    return tree


def names(tree: ast.Expression) -> set[str]:
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id not in FUNCTIONS}


def _and(values):
    if any(v is False for v in values):
        return False
    return True if all(v is True for v in values) else None


def _or(values):
    if any(v is True for v in values):
        return True
    return False if all(v is False for v in values) else None


def _not(v):
    return None if v is None else not v


def _compare(op, a: Interval, b: Interval) -> Tri:
    if isinstance(op, ast.LtE):
        return True if a.hi <= b.lo else False if a.lo > b.hi else None
    if isinstance(op, ast.Lt):
        return True if a.hi < b.lo else False if a.lo >= b.hi else None
    if isinstance(op, ast.GtE):
        return _compare(ast.LtE(), b, a)
    if isinstance(op, ast.Gt):
        return _compare(ast.Lt(), b, a)
    equal = True if (a.is_point and b.is_point and a.lo == b.lo) else False if (a.hi < b.lo or a.lo > b.hi) else None
    return equal if isinstance(op, ast.Eq) else _not(equal)


def evaluate(tree: ast.Expression, env: dict[str, Interval]):
    """Return an Interval for arithmetic expressions, or True/False/None for conditions."""
    def num(node) -> Interval:
        value = walk(node)
        if not isinstance(value, Interval):
            raise ExpressionError('Arithmetic on a condition result')
        return value

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant):
            return point(node.value)
        if isinstance(node, ast.Name):
            if node.id not in env:
                raise ExpressionError(f'Unknown name {node.id!r}')
            return env[node.id]
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return _not(walk(node.operand))
            v = num(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Pow):
                return num(node.left).power(node.right.value)
            a, b = num(node.left), num(node.right)
            return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) \
                else a * b if isinstance(node.op, ast.Mult) else a / b
        if isinstance(node, ast.Compare):
            operands = [num(node.left)] + [num(c) for c in node.comparators]
            return _and([_compare(op, operands[i], operands[i + 1]) for i, op in enumerate(node.ops)])
        if isinstance(node, ast.BoolOp):
            values = [walk(v) for v in node.values]
            return _and(values) if isinstance(node.op, ast.And) else _or(values)
        if isinstance(node, ast.Call):
            args = [num(a) for a in node.args]
            if not args:
                raise ExpressionError(f'{node.func.id}() needs arguments')
            if node.func.id == 'min':
                return Interval(min(a.lo for a in args), min(a.hi for a in args))
            if node.func.id == 'max':
                return Interval(max(a.lo for a in args), max(a.hi for a in args))
            a = args[0]
            if len(args) != 1:
                raise ExpressionError('abs() takes one argument')
            return a if a.lo >= 0 else -a if a.hi <= 0 else Interval(Decimal(0), max(-a.lo, a.hi))
        raise ExpressionError(f'Unsupported node {type(node).__name__}')

    return walk(tree)
