import json

import pytest

from src.services import market_patterns_service as market
from src.services.market_patterns_service import MarketPatternsService


@pytest.fixture
def service():
    return MarketPatternsService()


def _car(**overrides):
    car = {
        "make": "Volkswagen", "model": "Tiguan", "reg_year": 2025,
        "vehicle_age": 8, "mileage_km": 50_000, "power_hp": 90,
        "fuel": "Diesel", "transmission": "Automatic",
        "body_type": "SUV", "seller_country": "Germany",
    }
    car.update(overrides)
    return car


def test_numeric_bin_boundaries_match_module2(service):
    cases = [
        ("reg_year", 2025, "age_band=0-1"),
        ("reg_year", 2023, "age_band=2-3"),
        ("mileage_km", 100, "mileage_band=0-100"),
        ("mileage_km", 10_000, "mileage_band=101-10k"),
        ("mileage_km", 30_000, "mileage_band=10k-30k"),
        ("power_hp", 100, "power_band=<=100"),
        ("power_hp", 125, "power_band=101-125"),
        ("power_hp", 300, "power_band=201-300"),
        ("power_hp", 1001, "power_band=>300"),
    ]
    for field, value, item in cases:
        encoded, _, _ = service._encode_vehicle(_car(**{field: value}))
        assert item in encoded


def test_missing_and_invalid_attributes_are_omitted(service):
    encoded, _, omitted = service._encode_vehicle(_car(
        mileage_km=-1, power_hp=0, fuel=None, transmission="", body_type=None,
        seller_country="not a country", reg_year="invalid", vehicle_age=None,
    ))
    assert not any(item.startswith(("mileage_band=", "power_band=", "fuel_std=", "transmission_std=", "body_type_std=", "seller_country=", "age_band=")) for item in encoded)
    assert {"mileage_km", "power_hp", "fuel", "transmission", "body_type", "seller_country", "vehicle_age"}.issubset(omitted)


@pytest.mark.parametrize("country", ["Germany", "Deutschland", "DE", "de"])
def test_country_names_aliases_and_iso_codes(country, service):
    encoded, _, _ = service._encode_vehicle(_car(seller_country=country))
    assert "seller_country=DE" in encoded


def test_make_model_normalization_and_saved_buckets(service):
    encoded, brand, _ = service._encode_vehicle(_car(make="VW", model="  TIGUAN  "))
    assert brand == "volkswagen"
    assert "make_item=volkswagen" in encoded
    assert "model_clean=tiguan" in encoded
    other, other_brand, _ = service._encode_vehicle(_car(make="Volvo", model="V60"))
    assert other_brand == "volvo"
    assert "make_item=other_make" in other


def test_reg_year_takes_precedence_and_price_fields_are_excluded(service):
    encoded, _, _ = service._encode_vehicle(_car(
        reg_year=2016, vehicle_age=0, price_eur=1, asking_price_eur=2,
        seller_asking_price_eur=3, price_band="<10k", log_price=4,
    ))
    assert "age_band=8+" in encoded
    assert not any("price" in item for item in encoded)


def test_actual_saved_csv_rules_match_globally_and_within_brand(service):
    result = service.retrieve_patterns(_car())
    assert result["status"] == "matched"
    assert result["canonical_brand"] == "volkswagen"
    assert result["global_price_patterns"]
    assert result["within_brand_price_patterns"]
    assert all(rule["metric_scope"] == "global" for rule in result["global_price_patterns"])
    assert all(rule["metric_scope"] == "within_brand:volkswagen" for rule in result["within_brand_price_patterns"])
    assert all({"support", "confidence", "lift", "matched_attributes"} <= rule.keys() for group in (
        result["global_price_patterns"], result["global_non_price_patterns"],
        result["within_brand_price_patterns"], result["within_brand_non_price_patterns"],
    ) for rule in group)


def test_saved_global_rule_matches_real_vehicle_and_preserves_metrics(service):
    result = service.retrieve_patterns(
        _car(make="Volkswagen", model="Golf", reg_year=2016, power_hp=90, transmission="Manual"),
        max_per_group=10,
    )
    assert any(
        rule["antecedents"] == ["age_band=8+", "power_band=<=100"]
        and rule["consequent"] == "price_band=<10k"
        and rule["support"] == pytest.approx(0.026132205937078084)
        and rule["confidence"] == pytest.approx(0.7820284697508897)
        and rule["lift"] == pytest.approx(8.531643465587914)
        and rule["support_count"] == 25_491
        and rule["transactions_in_scope"] == 975_463
        for rule in result["global_price_patterns"]
    )


def test_missing_attribute_does_not_act_as_wildcard(service):
    result = service.retrieve_patterns(_car(reg_year=2016, power_hp=90, transmission=None))
    assert not any(
        rule["antecedents"] == ["age_band=8+", "power_band=<=100", "transmission_std=manual"]
        for rule in result["global_price_patterns"]
    )


def test_within_brand_and_model_specific_matching(service):
    matching = service.retrieve_patterns(_car(), max_per_group=10)
    assert any("model_clean=tiguan" in rule["antecedents"] for rule in matching["within_brand_price_patterns"])
    other_make = service.retrieve_patterns(_car(make="UnknownMake"))
    assert other_make["within_brand_price_patterns"] == []
    assert other_make["canonical_brand"] == "unknownmake"


def test_exact_duplicate_rules_are_removed(tmp_path):
    audit = {
        "numeric_validation": {"top_makes_global": ["volkswagen"], "retained_countries": ["DE"]}
    }
    (tmp_path / "audit.json").write_text(json.dumps(audit), encoding="utf-8")
    row = "global,age_band=8+ & power_band=<=100 & transmission_std=manual,price_band=<10k,3,0.1,0.2,0.03,0.3,2.0,0.01,1.2"
    columns = "scope,antecedents_str,consequent_str,antecedent_len,antecedent_support,consequent_support,support,confidence,lift,leverage,conviction\n"
    for (scope, _kind), filename in market.RULE_FILES.items():
        scoped_row = row if scope == "global" else row.replace("global,", "volkswagen,", 1)
        scoped_columns = columns if scope == "global" else columns.replace("scope,", "brand,", 1)
        (tmp_path / filename).write_text(scoped_columns + scoped_row + "\n" + scoped_row + "\n", encoding="utf-8")
    service = MarketPatternsService(tmp_path, tmp_path / "audit.json")
    assert len(service.rules[("global", "price")]) == 1


def test_service_loads_saved_rule_files_without_mining(service):
    assert set(service.rules) == set(market.RULE_FILES)
    assert all(len(table) > 0 for table in service.rules.values())


def test_country_parser_handles_accented_alias(service):
    encoded, _, _ = service._encode_vehicle(_car(seller_country="Österreich"))
    assert "seller_country=AT" in encoded

