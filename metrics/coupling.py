"""Coupling metrics (Ca, Ce, I, A, D) per module of a Python package.

Usage: python metrics/coupling.py <package_dir> <name>
Writes metrics/results/<name>.csv and metrics/results/<name>.png.

Ruler (challenge requirement 3):
- component: each .py module under <package_dir>, subfolders included, except __init__.py,
  identified by its dotted path relative to <package_dir> (e.g. adapters.gateway);
- dependency: a relative or absolute import that resolves to another component;
- Ca: components importing this one; Ce: components this one imports;
- I = Ce / (Ce + Ca), or 0 when both are zero;
- A = abstract classes (inheriting typing.Protocol or abc.ABC) / total classes, or 0 without classes;
- D = |A + I - 1|; values rounded half-up to 2 decimal places.
"""
import ast
import csv
import sys
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

ABSTRACT_BASES = {"Protocol", "ABC"}
RESULTS_DIR = Path(__file__).parent / "results"


@dataclass
class Component:
    name: str
    package: tuple[str, ...]
    tree: ast.Module
    efferent: set[str] = field(default_factory=set)
    afferent: set[str] = field(default_factory=set)


def discover(root: Path) -> dict[str, Component]:
    components = {}
    for path in sorted(root.rglob("*.py")):
        if path.name == "__init__.py":
            continue
        parts = path.relative_to(root).with_suffix("").parts
        components[".".join(parts)] = Component(
            name=".".join(parts),
            package=parts[:-1],
            tree=ast.parse(path.read_text(encoding="utf-8"), filename=str(path)),
        )
    return components


def imported_modules(component: Component, root_package: str) -> set[str]:
    """Dotted module paths, relative to the package root, that an import statement may refer to."""
    candidates = set()
    for node in ast.walk(component.tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                candidates.add(strip_root(alias.name, root_package))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = list(component.package[: len(component.package) - (node.level - 1)])
                if node.level - 1 > len(component.package):
                    continue
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = strip_root(node.module or "", root_package)
                if module is None:
                    continue
            candidates.add(module)
            for alias in node.names:
                candidates.add(f"{module}.{alias.name}" if module else alias.name)
    candidates.discard(None)
    return candidates


def strip_root(module: str, root_package: str) -> str | None:
    if module == root_package:
        return ""
    if module.startswith(root_package + "."):
        return module[len(root_package) + 1:]
    return None


def is_abstract(node: ast.ClassDef) -> bool:
    for base in node.bases:
        target = base.value if isinstance(base, ast.Subscript) else base
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", None)
        if name in ABSTRACT_BASES:
            return True
    return False


def abstractness(component: Component) -> Fraction:
    classes = [node for node in ast.walk(component.tree) if isinstance(node, ast.ClassDef)]
    if not classes:
        return Fraction(0)
    return Fraction(sum(is_abstract(c) for c in classes), len(classes))


def rounded(value: Fraction) -> Decimal:
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def measure(root: Path) -> list[dict]:
    components = discover(root)
    for component in components.values():
        for module in imported_modules(component, root.name):
            if module in components and module != component.name:
                component.efferent.add(module)
                components[module].afferent.add(component.name)

    rows = []
    for component in components.values():
        ca, ce = len(component.afferent), len(component.efferent)
        instability = Fraction(ce, ca + ce) if ca + ce else Fraction(0)
        abstract = abstractness(component)
        distance = abs(abstract + instability - 1)
        rows.append({"component": component.name, "ca": ca, "ce": ce, "i": rounded(instability),
                     "a": rounded(abstract), "d": rounded(distance)})
    return rows


def write_csv(rows: list[dict], target: Path) -> None:
    with target.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["component", "ca", "ce", "i", "a", "d"])
        writer.writeheader()
        writer.writerows(rows)


def plot(rows: list[dict], name: str, target: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.plot([0, 1], [1, 0], color="#555", linestyle="--", label="Main Sequence (A + I = 1)")
    ax.fill([0, 0.5, 0], [0, 0, 0.5], color="#e57373", alpha=0.25, label="Zona de dor")
    ax.fill([1, 0.5, 1], [1, 1, 0.5], color="#90a4ae", alpha=0.25, label="Zona de inutilidade")
    labels_by_point: dict[tuple[float, float], list[str]] = {}
    for row in rows:
        point = (float(row["i"]), float(row["a"]))
        labels_by_point.setdefault(point, []).append(f'{row["component"]} (D={row["d"]})')
    for index, ((x, y), labels) in enumerate(sorted(labels_by_point.items())):
        above = index % 2 == 0
        ax.scatter(x, y, color="#1e88e5", zorder=3)
        ax.annotate("\n".join(labels), (x, y), textcoords="offset points", xytext=(5, 6 if above else -8),
                    fontsize=8, va="bottom" if above else "top")
    ax.set(xlim=(-0.05, 1.05), ylim=(-0.05, 1.05), xlabel="Instabilidade (I)", ylabel="Abstração (A)",
           title=f"A × I — {name}")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", fontsize=8)
    fig.savefig(target, dpi=120, bbox_inches="tight")
    plt.close(fig)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 2
    root, name = Path(argv[1]).resolve(), argv[2]
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    rows = sorted(measure(root), key=lambda row: row["component"])
    write_csv(rows, RESULTS_DIR / f"{name}.csv")
    plot(rows, name, RESULTS_DIR / f"{name}.png")
    for row in rows:
        print(",".join(str(value) for value in row.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
