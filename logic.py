"""Calculator maths: no screen code in here, so it is easy to test.

The expression is a string such as "2×(3+4)" or "sin(30)+√(16)".
It is never passed to eval(); it is parsed with ast and only a short list
of safe operations is allowed.
"""

import ast
import math
import operator
import re

BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

MAX_EXPONENT = 1000  # stops things like 9^9^9 from freezing the phone


def _trig(function):
    """Wrap sin/cos/tan so they respect the DEG/RAD setting."""

    def run(x, degrees):
        if degrees:
            if function is math.tan and x % 180 == 90:
                raise ValueError("tan is undefined here")
            x = math.radians(x)
        return round(function(x), 12) + 0.0  # + 0.0 turns -0.0 into 0.0

    return run


FUNCTIONS = {
    "sin": _trig(math.sin),
    "cos": _trig(math.cos),
    "tan": _trig(math.tan),
    "sqrt": lambda x, degrees: math.sqrt(x),
    "ln": lambda x, degrees: math.log(x),
    "log": lambda x, degrees: math.log10(x),
}
CONSTANTS = {"pi": math.pi}

FUNCTION_NAMES = "|".join(FUNCTIONS)


def apply_percent(expression):
    """Rewrite '50%' as '(50/100)' and '(2+3)%' as '((2+3)/100)'."""
    while "%" in expression:
        end = expression.index("%")
        before = expression[:end]
        if before.endswith(")"):
            depth = 0
            for start in range(end - 1, -1, -1):
                depth += {")": 1, "(": -1}.get(before[start], 0)
                if depth == 0:
                    break
            else:
                raise ValueError("Unmatched bracket")
        else:
            number = re.search(r"(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$", before)
            if not number:
                raise ValueError("Nothing to take a percent of")
            start = number.start()
        expression = f"{before[:start]}({before[start:]}/100){expression[end + 1:]}"
    return expression


def add_implicit_multiplication(expression):
    """Turn '2π', '3(4)' and '(1+2)(3)' into '2*π', '3*(4)' and '(1+2)*(3)'."""
    before_value = r"(?<=[\d.)])(?=pi|" + FUNCTION_NAMES + r"|\()"
    after_value = r"(?:(?<=\))|(?<=pi))(?=[\d.])"
    return re.sub(before_value + "|" + after_value, "*", expression)


def close_brackets(expression):
    """Add any missing ')' so '2×(3+4' still works."""
    missing = expression.count("(") - expression.count(")")
    return expression + ")" * max(missing, 0)


def evaluate(expression, degrees=True):
    """Safely calculate a math expression."""

    def solve(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in CONSTANTS:
            return CONSTANTS[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            left, right = solve(node.left), solve(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
                raise OverflowError("Exponent too large")
            return BINARY[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -solve(node.operand)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
            return solve(node.operand)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in FUNCTIONS
            and len(node.args) == 1
            and not node.keywords
        ):
            return FUNCTIONS[node.func.id](solve(node.args[0]), degrees)
        raise ValueError("Invalid expression")

    expression = (
        expression.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("^", "**")
        .replace("√", "sqrt")
        .replace("π", "pi")
    )
    expression = re.sub(r"(?<![\d.])0+(?=\d)", "", expression)  # 007 -> 7
    expression = apply_percent(expression)
    expression = add_implicit_multiplication(expression)
    return solve(ast.parse(expression, mode="eval").body)


def format_result(value):
    """Turn 8.0 into '8' and 0.1 + 0.2 into '0.3'."""
    if value == 0:
        return "0"
    return format(value, ".12g")


def calculate(expression, degrees=True):
    """Evaluate and format in one go. Raises on bad input."""
    return format_result(evaluate(close_brackets(expression), degrees))
