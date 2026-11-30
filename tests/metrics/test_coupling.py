import csv
import importlib.util
from decimal import Decimal
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "metrics" / "coupling.py"
spec = importlib.util.spec_from_file_location("coupling", SCRIPT)
coupling = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coupling)


@pytest.fixture
def package(tmp_path: Path) -> Path:
    root = tmp_path / "helpdesk"
    files = {
        "__init__.py": "",
        "schemas.py": "from pydantic import BaseModel\nclass A(BaseModel): ...\n",
        "ports.py": "import abc\nfrom typing import Protocol\n"
                    "class Gateway(Protocol): ...\nclass Store(abc.ABC): ...\nclass Plain: ...\n",
        "feature.py": "from .ports import Gateway\nfrom . import schemas\nimport json\n",
        "adapters/__init__.py": "",
        "adapters/gateway.py": "from ..ports import Gateway\nfrom helpdesk.schemas import A\nimport httpx\n",
        "main.py": "from helpdesk import feature\nfrom helpdesk.adapters import gateway\nimport helpdesk.ports\n",
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def by_component(rows):
    return {row["component"]: row for row in rows}


def test_components_exclude_init_and_use_dotted_paths(package):
    assert sorted(by_component(coupling.measure(package))) == [
        "adapters.gateway", "feature", "main", "ports", "schemas"]


def test_counts_relative_and_absolute_imports_ignoring_external(package):
    rows = by_component(coupling.measure(package))

    assert (rows["ports"]["ca"], rows["ports"]["ce"]) == (3, 0)
    assert (rows["schemas"]["ca"], rows["schemas"]["ce"]) == (2, 0)
    assert (rows["feature"]["ca"], rows["feature"]["ce"]) == (1, 2)
    assert (rows["adapters.gateway"]["ca"], rows["adapters.gateway"]["ce"]) == (1, 2)
    assert (rows["main"]["ca"], rows["main"]["ce"]) == (0, 3)


def test_abstractness_counts_protocol_and_abc(package):
    ports = by_component(coupling.measure(package))["ports"]

    assert ports["a"] == Decimal("0.67")
    assert ports["i"] == Decimal("0.00")
    assert ports["d"] == Decimal("0.33")


def test_isolated_module_has_zero_instability(tmp_path):
    root = tmp_path / "pkg"
    root.mkdir()
    (root / "alone.py").write_text("x = 1\n", encoding="utf-8")

    assert coupling.measure(root) == [
        {"component": "alone", "ca": 0, "ce": 0, "i": Decimal("0.00"), "a": Decimal("0.00"), "d": Decimal("1.00")}]


def test_rounds_half_up(tmp_path):
    root = tmp_path / "pkg"
    root.mkdir()
    (root / "hub.py").write_text("from . import a, b, c, d, e, f, g\n", encoding="utf-8")
    (root / "user.py").write_text("from . import hub\n", encoding="utf-8")
    for name in "abcdefg":
        (root / f"{name}.py").write_text("", encoding="utf-8")

    hub = by_component(coupling.measure(root))["hub"]

    assert (hub["ca"], hub["ce"], hub["i"], hub["d"]) == (1, 7, Decimal("0.88"), Decimal("0.13"))


def test_main_writes_csv_with_exact_header(package, tmp_path, monkeypatch):
    monkeypatch.setattr(coupling, "RESULTS_DIR", tmp_path / "results")

    assert coupling.main(["coupling.py", str(package), "sample"]) == 0

    with (tmp_path / "results" / "sample.csv").open(encoding="utf-8") as file:
        assert next(csv.reader(file)) == ["component", "ca", "ce", "i", "a", "d"]
    assert (tmp_path / "results" / "sample.png").exists()
