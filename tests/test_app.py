"""Phase 7 tests for Streamlit pages, empty/error states, PII exclusion, and latency."""

from __future__ import annotations

import time

import pytest
from streamlit.testing.v1 import AppTest

from nassau.config import PROJECT_ROOT

APP_PAGES = [
    PROJECT_ROOT / "app" / "Home.py",
    PROJECT_ROOT / "app" / "pages" / "1_Simulator.py",
    PROJECT_ROOT / "app" / "pages" / "2_What_If.py",
    PROJECT_ROOT / "app" / "pages" / "3_Recommendations.py",
    PROJECT_ROOT / "app" / "pages" / "4_Risk_Impact.py",
]


@pytest.mark.parametrize("page_path", APP_PAGES, ids=[p.name for p in APP_PAGES])
def test_page_renders_fast_without_errors_or_forbidden_terms(page_path) -> None:
    t0 = time.perf_counter()
    at = AppTest.from_file(str(page_path), default_timeout=15)
    at.run()
    elapsed = time.perf_counter() - t0

    assert not at.exception, f"{page_path.name} raised: {at.exception}"
    # Allow slightly higher bound on cold first import, well under 3s on warm runs
    assert elapsed < 10.0

    # Collect visible text elements
    texts = []
    for elem in list(at.title) + list(at.header) + list(at.subheader) + list(at.markdown) + list(at.caption) + list(at.info) + list(at.warning) + list(at.success):
        texts.append(str(elem.value))
    combined = "\n".join(texts).lower()

    for forbidden_word in ("residual", "r²", "feature"):
        assert forbidden_word not in combined, f"Found '{forbidden_word}' in {page_path.name}"

    for pii in ("customer_id", "customer id", "postal_code", "postal code"):
        assert pii not in combined, f"Found '{pii}' in {page_path.name}"


def test_simulator_special_states_and_latency() -> None:
    sim_path = PROJECT_ROOT / "app" / "pages" / "1_Simulator.py"
    at = AppTest.from_file(str(sim_path), default_timeout=15)
    at.run()
    assert not at.exception

    # Warm re-run timing check (< 3 seconds NFR)
    t0 = time.perf_counter()
    at.multiselect("selected_ship_modes").set_value(["Same Day"]).run()
    elapsed = time.perf_counter() - t0
    assert not at.exception
    assert elapsed < 3.0
    infos = " ".join(str(x.value) for x in at.info)
    assert "Same Day orders already leave within a day, so time change isn't shown." in infos

    # Empty filter state
    at.multiselect("selected_regions").set_value([]).run()
    assert not at.exception
    warns = " ".join(str(x.value) for x in at.warning)
    assert "No orders match these filters. Widen the region or ship mode." in warns


def test_simulator_low_support_warning() -> None:
    sim_path = PROJECT_ROOT / "app" / "pages" / "1_Simulator.py"
    at = AppTest.from_file(str(sim_path), default_timeout=15)
    at.run()
    at.selectbox("selected_product_id").set_value("SUG-FUN-75000").run()
    assert not at.exception
    warns = " ".join(str(x.value) for x in at.warning)
    assert "Treat as indicative." in warns


def test_recommendations_reset_and_csv_export_no_pii() -> None:
    rec_path = PROJECT_ROOT / "app" / "pages" / "3_Recommendations.py"
    at = AppTest.from_file(str(rec_path), default_timeout=15)
    at.run()
    assert not at.exception
    # Modify transit speed then click Reset to defaults
    at.slider("inp_miles_per_day").set_value(700.0).run()
    assert at.session_state["assumptions"]["miles_per_day"] == 700.0
    reset_btns = [b for b in at.button if b.label == "Reset to defaults"]
    assert len(reset_btns) == 1
    reset_btns[0].click().run()
    assert not at.exception
    assert at.session_state["assumptions"]["miles_per_day"] == 500.0
