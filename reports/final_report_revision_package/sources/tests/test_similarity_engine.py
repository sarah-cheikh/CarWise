import numpy as np
import pandas as pd
import pytest

from src.similarity.finder import SimilarListingFinder


def _pool(specs, groups=None):
    rows = []
    groups = groups or [f"g{i}" for i in range(len(specs))]
    for i, (power, fuel, transmission, body, price) in enumerate(specs):
        rows.append({
            "id": f"id{i}", "normalized_listing_group_id": groups[i],
            "make_clean": "tesla" if body == "sedan" else "volkswagen",
            "model_clean": "model s" if body == "sedan" else "golf",
            "version": "", "reg_year": 2020, "vehicle_age": 6,
            "mileage_km": 30000 + i * 100, "power_hp": power,
            "fuel_std": fuel, "transmission_std": transmission,
            "body_type_std": body, "seller_country": "DE",
            "source_site": "test", "price_eur": price,
        })
    return pd.DataFrame(rows)


def _query(*, make="Volkswagen", model="Golf", body="Hatchback", **overrides):
    query = {
        "make": make, "model": model, "reg_year": 2020,
        "power_hp": 150, "fuel": "Petrol", "transmission": "Manual",
        "body_type": body, "mileage_km": 30000, "seller_country": "DE",
    }
    query.update(overrides)
    return query


def _verified_specs(prices):
    return [(150, "petrol", "manual", "small_hatchback", p) for p in prices]


def test_no_price_estimate_with_fewer_than_five_verified_neighbors():
    for n, expected in [(2, "insufficient evidence"), (3, "limited evidence"), (4, "limited evidence")]:
        finder = SimilarListingFinder(_pool(_verified_specs([20000 + i * 100 for i in range(n)])))
        result = finder.query(_query(), k=10)
        assert len(result.verified_neighbors) == n
        assert result.price_stats is None
        assert not result.price_estimate_eligible
        assert result.status == expected
        assert result.status_code == ("insufficient" if n < 3 else "limited")


def test_unknown_technical_fields_are_separate_and_excluded_from_price_estimate():
    specs = _verified_specs([20000, 20100, 20200, 20300, 20400])
    specs += [(150, "petrol", "manual", None, 900000),
              (np.nan, "petrol", "manual", "small_hatchback", 100)]
    finder = SimilarListingFinder(_pool(specs))
    result = finder.query(_query(), k=10)
    assert len(result.verified_neighbors) == 5
    assert len(result.exploratory_neighbors) == 2
    assert set(result.verified_neighbors.id).isdisjoint(result.exploratory_neighbors.id)
    assert result.price_stats["n"] == 5
    assert result.price_stats["median"] == 20200
    assert result.price_estimate_eligible
    assert result.status_code == "moderate"


def test_high_price_dispersion_reduces_evidence_status():
    prices = [10000, 10100, 10200, 10300, 40000, 41000]
    finder = SimilarListingFinder(_pool(_verified_specs(prices)), max_relative_price_iqr=0.1)
    result = finder.query(_query(), k=10)
    assert result.evidence["relative_price_iqr"] > 0.1
    assert result.status == "limited evidence: high price dispersion"
    assert result.price_stats is None
    assert not result.price_estimate_eligible
    assert result.status_code == "limited"
    assert "high_price_dispersion" in result.reasons


def test_known_mismatches_are_excluded_and_unknowns_are_exploratory():
    specs = _verified_specs([20000, 20100, 20200])
    specs += [(151, "petrol", "manual", "small_hatchback", 20400),
              (300, "petrol", "manual", "small_hatchback", 50000),
              (150, "diesel", "manual", "small_hatchback", 18000),
              (150, "petrol", None, "small_hatchback", 19000),
              (150, "petrol", "manual", None, 21000)]
    finder = SimilarListingFinder(_pool(specs))
    result = finder.query(_query(), k=10)
    assert set(result.verified_neighbors.id) == {"id0", "id1", "id2", "id3"}
    assert set(result.exploratory_neighbors.id) == {"id6", "id7"}
    assert result.evidence["known_compatible_candidates"] == 6


def test_own_group_is_excluded_from_both_result_sets():
    specs = _verified_specs([20000, 20100, 20200, 20300, 20400])
    specs += [(150, "petrol", "manual", None, 21000)]
    pool = _pool(specs, groups=["query", "a", "b", "c", "d", "query"])
    result = SimilarListingFinder(pool).query(_query(), exclude_group_id="query")
    assert "id0" not in set(result.verified_neighbors.id)
    assert "id0" not in set(result.exploratory_neighbors.id)
    assert "id5" not in set(result.verified_neighbors.id)
    assert "id5" not in set(result.exploratory_neighbors.id)


def test_missing_query_features_do_not_create_verified_matches():
    finder = SimilarListingFinder(_pool(_verified_specs([20000, 20100, 20200, 20300, 20400])))
    query = _query()
    query.pop("fuel")
    query.pop("body_type")
    result = finder.query(query)
    assert len(result.verified_neighbors) == 0
    assert len(result.exploratory_neighbors) == 5
    assert {"fuel_std", "body_type_std"}.issubset(result.evidence["query_missing_technical"])
    assert result.price_stats is None
    assert result.status_code != "moderate"
    assert "query_missing_technical" in result.reasons


def test_tesla_like_incomplete_configuration_is_limited_without_special_case():
    specs = [(772, "electric", "automatic", None, 25000),
             (772, "electric", None, "sedan", 42000),
             (np.nan, "electric", "automatic", "sedan", 33000)]
    pool = _pool(specs)
    pool["make_clean"] = "tesla"
    pool["model_clean"] = "model s"
    finder = SimilarListingFinder(pool)
    result = finder.query(_query(make="Tesla", model="Model S", body=None,
                                 power_hp=772, fuel="Electric", transmission="Automatic"))
    assert result.status == "insufficient evidence"
    assert result.price_stats is None
    assert len(result.verified_neighbors) == 0
    assert len(result.exploratory_neighbors) == 3


def test_deterministic_verified_and_exploratory_order():
    specs = _verified_specs([20000, 20100, 20200, 20300, 20400])
    specs += [(150, "petrol", None, "small_hatchback", 21000)]
    finder = SimilarListingFinder(_pool(specs))
    first = finder.query(_query(), k=10)
    second = finder.query(_query(), k=10)
    shuffled = SimilarListingFinder(_pool(specs).sample(frac=1, random_state=7)).query(_query(), k=10)
    assert first.verified_neighbors.id.tolist() == second.verified_neighbors.id.tolist()
    assert first.exploratory_neighbors.id.tolist() == second.exploratory_neighbors.id.tolist()
    assert first.verified_neighbors.id.tolist() == shuffled.verified_neighbors.id.tolist()
    assert first.exploratory_neighbors.id.tolist() == shuffled.exploratory_neighbors.id.tolist()
    np.testing.assert_allclose(first.verified_neighbors.distance, second.verified_neighbors.distance)


def test_small_k_is_rejected_and_no_family_result_has_structured_status():
    finder = SimilarListingFinder(_pool(_verified_specs([20000, 20100, 20200, 20300, 20400])))
    with pytest.raises(ValueError, match="at least 5"):
        finder.query(_query(), k=4)
    no_family = finder.query(_query(make="Unknown", model="Model"))
    assert no_family.status_code == "insufficient"
    assert no_family.reasons == ("no_family_candidates",)
    assert no_family.evidence["status_code"] == no_family.status_code


def test_status_string_and_code_contract_for_moderate_evidence():
    result = SimilarListingFinder(_pool(_verified_specs([20000, 20100, 20200, 20300, 20400]))).query(_query())
    assert result.status == "moderate evidence"
    assert result.status_code == "moderate"
    assert result.evidence["status_code"] == result.status_code
    assert tuple(result.evidence["reasons"]) == result.reasons


def test_generic_make_model_family_cannot_produce_comparable_estimate():
    pool = _pool(_verified_specs([20000, 20100, 20200, 20300, 20400]))
    pool["make_clean"] = "andere"
    pool["model_clean"] = "andere"
    finder = SimilarListingFinder(pool)

    result = finder.query(_query(make="andere", model="andere"))

    assert result.n_candidates == 0
    assert result.verified_neighbors.empty
    assert result.exploratory_neighbors.empty
    assert result.price_stats is None
    assert result.status_code == "insufficient"
    assert result.tier == "generic make+model unavailable"


def test_target_asking_price_does_not_change_retrieval_or_price_stats():
    finder = SimilarListingFinder(_pool(_verified_specs([20000, 20100, 20200, 20300, 20400])))
    without_price = _query()
    low_ask = {**without_price, "price_eur": 1}
    high_ask = {**without_price, "price_eur": 10_000_000}

    result_without_price = finder.query(without_price)
    result_low_ask = finder.query(low_ask)
    result_high_ask = finder.query(high_ask)

    for result in (result_low_ask, result_high_ask):
        assert result.verified_neighbors.id.tolist() == result_without_price.verified_neighbors.id.tolist()
        np.testing.assert_allclose(result.verified_neighbors.distance, result_without_price.verified_neighbors.distance)
        assert result.price_stats == result_without_price.price_stats
        assert result.status_code == result_without_price.status_code


def test_numeric_mixed_feature_distance_is_range_normalized_and_bounded():
    pool = _pool(_verified_specs([20000, 20100, 20200, 20300, 20400]))
    finder = SimilarListingFinder(pool)
    query = finder.standardize_query(_query())
    distances, observed = finder._distance(
        np.arange(len(pool), dtype=np.int32), query,
        {"vehicle_age": 3.0, "mileage_km": 2.0, "power_hp": 1.5,
         "fuel_std": 1.5, "transmission_std": 1.0, "body_type_std": 0.5,
         "seller_country": 0.5},
    )
    assert np.isfinite(distances).all()
    assert ((distances >= 0.0) & (distances <= 1.0)).all()
    assert (observed == 7).all()
    assert distances[0] <= distances[-1]


def test_minimum_feature_coverage_can_exclude_incomplete_numeric_candidates():
    pool = _pool(_verified_specs([20000, 20100, 20200, 20300, 20400, 20500]))
    pool.loc[0, ["vehicle_age", "mileage_km"]] = np.nan
    finder = SimilarListingFinder(pool)

    unfiltered = finder.query(_query(), k=20)
    covered = finder.query(_query(), k=20, min_feature_coverage=7)

    assert "id0" in set(unfiltered.verified_neighbors.id)
    assert "id0" not in set(covered.verified_neighbors.id)
    assert covered.n_candidates < unfiltered.n_candidates
    assert covered.verified_neighbors.feature_coverage.min() == 1.0
