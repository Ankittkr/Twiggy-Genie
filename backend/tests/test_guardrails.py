from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select

from backend.app.models.entities import Dish, Restaurant, UserProfile
from backend.app.services.guardrails import (
    compute_totals,
    validate_allergens,
    validate_diet,
    validate_dish_for_profile,
)


def _find_dish(db_session, *, veg_type=None, jain_friendly=None, allergen=None, is_open=None):
    stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if veg_type is not None:
        stmt = stmt.where(Dish.veg_type == veg_type)
    if jain_friendly is not None:
        stmt = stmt.where(Dish.jain_friendly.is_(jain_friendly))
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open.is_(is_open))
    for d in db_session.execute(stmt.limit(500)).scalars().all():
        if allergen is None or allergen in (d.allergens or []):
            return d
    raise AssertionError("No matching dish found in real dataset")


def test_dietary_rules(db_session):
    veg_dish = _find_dish(db_session, veg_type="veg", jain_friendly=True)
    non_jain_veg = _find_dish(db_session, veg_type="veg", jain_friendly=False)
    egg_dish = _find_dish(db_session, veg_type="egg")
    nonveg_dish = _find_dish(db_session, veg_type="nonveg")

    assert validate_diet(veg_dish, "veg") == []
    assert validate_diet(egg_dish, "veg") != []
    assert validate_diet(nonveg_dish, "veg") != []

    assert validate_diet(veg_dish, "eggetarian") == []
    assert validate_diet(egg_dish, "eggetarian") == []
    assert validate_diet(nonveg_dish, "eggetarian") != []

    assert validate_diet(veg_dish, "jain") == []
    assert validate_diet(non_jain_veg, "jain") != []
    assert validate_diet(egg_dish, "jain") != []
    assert validate_diet(nonveg_dish, "jain") != []

    assert validate_diet(nonveg_dish, "nonveg") == []


def test_allergen_conflict_and_missing_metadata(db_session):
    peanut_dish = _find_dish(db_session, allergen="peanut")
    reasons, _warnings = validate_allergens(peanut_dish, ["peanut"])
    assert len(reasons) == 1
    assert "peanut" in reasons[0].lower()

    # Conservative policy when allergen info is missing (None)
    missing_dish = Dish(
        id="D_UNK",
        restaurant_id="R001",
        name="Mystery Dish",
        veg_type="veg",
        jain_friendly=False,
        spice_level=1,
        allergens=None,
        price=Decimal("100.00"),
        prep_minutes=10,
        rating=4.0,
    )
    reasons_missing, _ = validate_allergens(missing_dish, ["peanut"], unknown_policy="reject")
    assert len(reasons_missing) == 1
    reasons_warn, warnings_warn = validate_allergens(missing_dish, ["peanut"], unknown_policy="warn")
    assert reasons_warn == []
    assert len(warnings_warn) == 1


def test_closed_restaurant_rejected(db_session):
    closed_dish = _find_dish(db_session, veg_type="veg", is_open=False)
    profile = UserProfile(user_id="u1", diet="nonveg", allergens=[], city="Bengaluru")
    vr = validate_dish_for_profile(closed_dish, profile, check_restaurant_open=True)
    assert not vr.ok
    assert any("closed" in r.lower() for r in vr.reasons)


def test_budget_and_high_value_totals():
    sub, fee, total, within, high_val, warns = compute_totals(
        [(Decimal("200.00"), 2)], delivery_fee_base=30.0, budget=Decimal("500.00")
    )
    assert sub == Decimal("400.00")
    assert fee == Decimal("30.00")
    assert total == Decimal("430.00")
    assert within is True
    assert high_val is False
    assert warns == []

    sub2, fee2, total2, within2, high_val2, warns2 = compute_totals(
        [(Decimal("500.00"), 5)], delivery_fee_base=30.0, budget=Decimal("1000.00")
    )
    assert sub2 == Decimal("2500.00")
    assert total2 == Decimal("2530.00")
    assert within2 is False
    assert high_val2 is True
    assert len(warns2) == 2
