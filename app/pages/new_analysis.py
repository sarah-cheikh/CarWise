"""Page 2 — New Vehicle Analysis."""

from __future__ import annotations

import logging
import re

import streamlit as st

from app.components.metric_cards import render_section_header
from app.utils.backend import mark_analysis_submission_failed, start_live_analysis_job
from app.utils.constants import FORM_OPTIONS
from app.utils.navigation import navigate_to
from app.utils.vehicle_catalog import (
    display_make,
    display_model,
    get_vehicle_catalog,
    model_families_for_make,
)

LOGGER = logging.getLogger(__name__)


def _reset_model_selection() -> None:
    """Clear the dependent model-family choice when the make changes."""
    st.session_state["form_model"] = None


def _optional_integer_text(key: str, prefill_value: object, minimum: int) -> str:
    """Seed editable text fields while clearing legacy zero sentinels."""
    value = st.session_state.get(key, prefill_value)
    legacy_numeric_zero = not isinstance(value, str) and value == 0
    if value is None or (minimum > 0 and legacy_numeric_zero):
        value = ""
    elif isinstance(value, float) and value.is_integer():
        value = str(int(value))
    elif not isinstance(value, str):
        value = str(value)
    if key not in st.session_state or not isinstance(st.session_state.get(key), str):
        st.session_state[key] = value
    return st.session_state[key]


def _parse_optional_integer(
    value: object,
    label: str,
    minimum: int,
    maximum: int,
    errors: list[str],
) -> int | None:
    """Validate optional integer inputs cleanly."""
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    if not re.fullmatch(r"[+-]?\d+", text):
        errors.append(f"{label} must be a whole number.")
        return None
    number = int(text)
    if not minimum <= number <= maximum:
        errors.append(f"{label} must be between {minimum} and {maximum}.")
        return None
    return number


def render() -> None:
    """Render the New Vehicle Analysis input form."""
    prefill = st.session_state.get("cw_form_prefill", {})

    try:
        catalog = get_vehicle_catalog()
    except Exception:
        LOGGER.exception("Could not load make/model choices from the similarity pool")
        st.error("Vehicle choices are temporarily unavailable. Please try again later.")
        return

    makes = list(catalog)
    if not makes:
        st.info("No vehicle families are currently available in the listing data.")
        return

    # Core listing fields stay visible, with matching refinements clearly optional.
    with st.container(border=True):
        render_section_header(
            "Vehicle specifications",
            "Enter the details shown in the listing. Add any known details to improve comparable-vehicle matching.",
        )

        identity = st.columns(2)
        requested_make = str(st.session_state.get("form_make", prefill.get("make", ""))).strip().casefold()
        default_make = next((value for value in makes if value.casefold() == requested_make), None)
        make_options = [None, *makes]
        if st.session_state.get("form_make") not in make_options:
            st.session_state["form_make"] = default_make
        with identity[0]:
            make = st.selectbox(
                "Make *",
                options=make_options,
                index=make_options.index(default_make),
                format_func=lambda value: "Choose a make" if value is None else display_make(value),
                key="form_make",
                on_change=_reset_model_selection,
            )

        model_families = list(model_families_for_make(catalog, make)) if make else []
        model_options = [None, *model_families]
        requested_model = str(prefill.get("model", "")).strip().casefold()
        default_model = next((value for value in model_families if value.casefold() == requested_model), None)
        current_model = st.session_state.get("form_model")
        if current_model not in model_options:
            st.session_state["form_model"] = default_model
        model_idx = model_options.index(default_model) if default_model in model_options else 0
        with identity[1]:
            model = st.selectbox(
                "Model family *",
                options=model_options,
                index=model_idx,
                format_func=lambda value: "Choose a model family" if value is None else display_model(value),
                disabled=not model_families,
                help="Choose the model family shown in the listing.",
                key="form_model",
            )
            if not model_families:
                if make:
                    st.info("No model families are available for this make in the listing data.")
                else:
                    st.caption("Select a make first.")

        usage = st.columns(2)
        with usage[0]:
            reg_year = st.number_input(
                "Registration year *",
                min_value=1990,
                max_value=2026,
                value=int(prefill["year"]) if prefill.get("year") is not None else None,
                step=1,
                help="Year of first registration (used to compute vehicle age).",
                key="form_year",
            )
        with usage[1]:
            mileage_km = st.number_input(
                "Mileage (km) *",
                min_value=0,
                max_value=950000,
                value=prefill.get("mileage_km"),
                step=1000,
                help="Current odometer reading in kilometres.",
                key="form_mileage",
            )

        attributes = st.columns(3)
        with attributes[0]:
            fuels = [None, *[item for item in FORM_OPTIONS["fuel_types"] if item != "Not specified"]]
            fuel_default = prefill.get("fuel")
            if fuel_default not in fuels:
                fuel_default = None
            fuel = st.selectbox(
                "Fuel type (optional)",
                options=fuels,
                index=fuels.index(fuel_default),
                format_func=lambda value: "Select if known" if value is None else value,
                help="Helps confirm similar vehicles.",
                key="form_fuel",
            )
        with attributes[1]:
            trans = [None, *[item for item in FORM_OPTIONS["transmissions"] if item != "Not specified"]]
            trans_default = prefill.get("transmission")
            if trans_default not in trans:
                trans_default = None
            transmission = st.selectbox(
                "Transmission (optional)",
                options=trans,
                index=trans.index(trans_default),
                format_func=lambda value: "Select if known" if value is None else value,
                help="Helps confirm similar vehicles.",
                key="form_transmission",
            )
        with attributes[2]:
            _optional_integer_text("form_power", prefill.get("power_hp"), 30)
            power_hp_text = st.text_input(
                "Power (hp, optional)",
                placeholder="e.g., 150",
                help="Used to confirm similar vehicles. Enter 30–1,500 hp.",
                key="form_power",
            )

        match_details = st.columns(2)
        with match_details[0]:
            bodies = FORM_OPTIONS["body_types"]
            body_default = prefill.get("body_type", "Not specified")
            body_type = st.selectbox(
                "Body type (optional)",
                options=bodies,
                index=bodies.index(body_default) if body_default in bodies else 0,
                help="Helps confirm similar vehicles.",
                key="form_body",
            )
        with match_details[1]:
            countries = FORM_OPTIONS["countries"]
            c_default = prefill.get("country", "Not specified")
            country = st.selectbox(
                "Seller country (optional)",
                options=countries,
                index=countries.index(c_default) if c_default in countries else 0,
                help="Choose the country where the car is advertised.",
                key="form_country",
            )

    # Asking price is separate from the vehicle estimate and always visible.
    with st.container(border=True):
        render_section_header(
            "Seller asking price",
            "Optional. It adds context to Deal Assessment and Negotiation Assistant.",
        )
        l1, l2 = st.columns([2.2, 1.0])
        with l1:
            asking_price_text = st.text_input(
                "Asking price (optional)",
                value="" if prefill.get("asking_price") is None else str(prefill.get("asking_price")),
                placeholder="Enter the price shown in the listing",
                help="This price is not used by Price Estimation or Price Scenarios.",
                key="form_asking_price",
            )
        with l2:
            currency_choice = st.selectbox(
                "Currency",
                options=["EUR"],
                index=0,
                disabled=not str(asking_price_text or "").strip(),
                help="CareWise currently supports EUR asking prices.",
                key="form_currency",
            )
        currency = currency_choice if str(asking_price_text or "").strip() else None

    # Optional record-only information is grouped after the matching inputs.
    with st.container(border=True):
        render_section_header(
            "Additional details (optional)",
            "These details are saved with the session analysis; they do not change the price estimate.",
        )
        t_left, t_right = st.columns(2)
        with t_left:
            _optional_integer_text("form_disp", prefill.get("displacement_cc"), 600)
            displacement_cc_text = st.text_input(
                "Engine capacity (cc)",
                placeholder="e.g., 1995 (optional)",
                help="Engine displacement in cubic centimetres (600–8,000 cc).",
                key="form_disp",
            )
        with t_right:
            drives = FORM_OPTIONS["drivetrains"]
            drive_default = prefill.get("drivetrain", drives[0])
            drivetrain = st.selectbox(
                "Drivetrain",
                options=drives,
                index=drives.index(drive_default) if drive_default in drives else 0,
                key="form_drive",
            )

        a1, a2, a3 = st.columns(3)
        with a1:
            _optional_integer_text("form_doors", prefill.get("doors"), 2)
            doors_text = st.text_input("Doors", placeholder="e.g., 5", key="form_doors")
        with a2:
            _optional_integer_text("form_seats", prefill.get("seats"), 2)
            seats_text = st.text_input("Seats", placeholder="e.g., 5", key="form_seats")
        with a3:
            _optional_integer_text("form_owners", prefill.get("previous_owners"), 0)
            previous_owners_text = st.text_input("Previous owners", placeholder="e.g., 1", key="form_owners")

        a4, a5 = st.columns(2)
        with a4:
            acc_opts = FORM_OPTIONS["accident_history"]
            acc_default = prefill.get("accident_history", acc_opts[0])
            accident_history = st.selectbox(
                "Accident history",
                options=acc_opts,
                index=acc_opts.index(acc_default) if acc_default in acc_opts else 0,
                key="form_accident",
            )
        with a5:
            srv_opts = FORM_OPTIONS["service_history"]
            srv_default = prefill.get("service_history", srv_opts[0])
            service_history = st.selectbox(
                "Service history",
                options=srv_opts,
                index=srv_opts.index(srv_default) if srv_default in srv_opts else 0,
                key="form_service",
            )

    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    btn_submit, btn_clear, _ = st.columns([1.6, 1.0, 2.4])
    with btn_submit:
        analyzing = st.session_state.get("cw_live_submission_status") == "running"
        submit_clicked = st.button(
            "Analyzing…" if analyzing else "Analyze this vehicle",
            key="submit_vehicle_btn",
            type="primary",
            use_container_width=True,
            disabled=analyzing,
        )
    with btn_clear:
        if st.button("Cancel", key="cancel_form_btn", type="secondary", use_container_width=True):
            navigate_to("dashboard")

    if submit_clicked:
        st.session_state["cw_active_live_analysis_id"] = None
        st.session_state["cw_live_submission_error"] = None
        errors: list[str] = []
        asking_price = None
        asking_price_value = str(asking_price_text or "").strip()
        if asking_price_value:
            try:
                asking_price = float(asking_price_value)
            except (TypeError, ValueError, OverflowError):
                errors.append("Seller asking price must be a valid EUR amount.")
            else:
                if not 0 < asking_price <= 2_000_000:
                    errors.append("Seller asking price must be greater than 0 and no more than 2,000,000 EUR.")
        power_hp = _parse_optional_integer(power_hp_text, "Power", 30, 1500, errors)
        displacement_cc = _parse_optional_integer(displacement_cc_text, "Engine capacity", 600, 8000, errors)
        doors = _parse_optional_integer(doors_text, "Doors", 2, 6, errors)
        seats = _parse_optional_integer(seats_text, "Seats", 2, 9, errors)
        previous_owners = _parse_optional_integer(previous_owners_text, "Previous owners", 0, 15, errors)
        if not make or not str(make).strip():
            errors.append("Please select a vehicle make.")
        if not model:
            errors.append("Please select a model family for this make.")
        if mileage_km is None or mileage_km < 0:
            errors.append("Please provide a valid non-negative mileage.")
        if reg_year is None or int(reg_year) <= 0:
            errors.append("Please provide a valid registration year.")
        if asking_price is not None and currency != "EUR":
            errors.append("This analysis currently accepts EUR only.")

        if errors:
            mark_analysis_submission_failed(st.session_state, " ".join(errors))
            for err in errors:
                st.error(err)
            return

        payload = {
            "make": make,
            "model": model,
            "model_display": display_model(model),
            "year": int(reg_year),
            "mileage_km": int(mileage_km),
            "fuel": None if fuel == "Not specified" else fuel,
            "transmission": None if transmission == "Not specified" else transmission,
            "power_hp": int(power_hp) if power_hp is not None else None,
            "displacement_cc": int(displacement_cc) if displacement_cc is not None else None,
            "body_type": None if body_type == "Not specified" else body_type,
            "drivetrain": None if drivetrain == "Not specified" else drivetrain,
            "doors": int(doors) if doors is not None else None,
            "seats": int(seats) if seats is not None else None,
            "previous_owners": int(previous_owners) if previous_owners is not None else None,
            "accident_history": None if accident_history == "Not specified" else accident_history,
            "service_history": None if service_history == "Not specified" else service_history,
            "country": None if country == "Not specified" else country,
            "asking_price": asking_price,
            "currency": currency,
        }
        try:
            start_live_analysis_job(payload, state=st.session_state)
        except Exception as exc:
            mark_analysis_submission_failed(st.session_state, str(exc))
            st.error(f"This vehicle could not be analyzed. {exc}")
            return
        st.session_state["cw_current_page"] = "analysis_overview"
        st.session_state["cw_active_area"] = "vehicle_evaluation"
        st.rerun()
