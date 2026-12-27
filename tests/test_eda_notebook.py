"""Phase 2 verification: ensure notebooks/eda.ipynb executes top-to-bottom."""

from __future__ import annotations

import contextlib
import io
import json

from nassau.config import PROJECT_ROOT, REPORTS_DIR


def test_eda_notebook_executes_top_to_bottom() -> None:
    nb_path = PROJECT_ROOT / "notebooks" / "eda.ipynb"
    assert nb_path.exists()
    nb = json.loads(nb_path.read_text(encoding="utf-8"))

    ns: dict = {}
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            code = "".join(cell["source"])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(compile(code, "<test-eda>", "exec"), ns)

    expected_figs = [
        "eda_volume_margin_by_product.png",
        "eda_delay_raw_vs_corrected.png",
        "eda_distance_by_factory_region.png",
        "eda_distance_vs_delay_scatter.png",
    ]
    for name in expected_figs:
        assert (REPORTS_DIR / "figures" / name).exists()
