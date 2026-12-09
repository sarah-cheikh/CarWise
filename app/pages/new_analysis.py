"""Page 2 — New Vehicle Analysis."""

from __future__ import annotations

import logging
import re

import streamlit as st

from app.components.metric_cards import render_section_header
from app.components.status_badges import render_live_banner
from app.data.mock_data import FORM_OPTIONS
from app.utils.backend import mark_analysis_submission_failed, start_live_analysis_job
from app.utils.navigation import navigate_to
from app.utils.vehicle_catalog import display_make, display_model, get_vehicle_catalog, model_families_for_make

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
    """Validate optional integer fields that are deliberately kept editable."""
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
    render_live_banner(
        "Enter the listing details to review its estimated advertised price and available market evidence. "
        "The seller's asking price is assessed separately from vehicle specifications."
    )

    prefill = st.session_state.get("cw_form_prefill", {})

    render_section_header(
        "Vehicle details and listing price",
        "Required fields are marked with *. Leave optional details blank when they are not known.",
    )

    try:
        catalog = get_vehicle_catalog()
    except Exception:
        LOGGER.exception("Could not load make/model choices from the similarity pool")
        st.error("Vehicle choices are temporarily unavailable. Please try again later.")
        return

    # The catalog contains only canonical make/model families observed in the pool.
    with st.container(border=True):
        st.markdown("#### 1. Vehicle Identity")
        c1, c2, c3 = st.columns([1.2, 1.4, 1.0])
        makes = list(catalog)
        if not makes:
            st.info("No vehicle families are currently available in the listing data.")
            return
        requested_make = str(st.session_state.get("form_make", prefill.get("make", ""))).strip().casefold()
        default_make = next((value for value in makes if value.casefold() == requested_make), makes[0])
        make_idx = makes.index(default_make)
        if st.session_state.get("form_make") not in makes:
            st.session_state["form_make"] = default_make
        with c1:
            make = st.selectbox("Make *", options=makes, index=make_idx, format_func=display_make, key="form_make", on_change=_reset_model_selection)
        model_families = list(model_families_for_make(catalog, make))
        model_options = [None, *model_families]
        requested_model = str(prefill.get("model", "")).strip().casefold()
        default_model = next((value for value in model_families if value.casefold() == requested_model), None)
        current_model = st.session_state.get("form_model")
        if current_model not in model_options:
            st.session_state["form_model"] = default_model
        model_idx = model_options.index(default_model) if default_model in model_options else 0
        with c2:
            model = st.selectbox(
                "Model family *",
                options=model_options,
                index=model_idx,
                format_func=lambda value: "Choose a model family" if value is None else display_model(value),
                disabled=not model_families,
                help="Choose a family from the listing data. Trim names are not used as model families.",
                key="form_model",
            )
            if not model_families:
                st.info("No model families are available for this make in the listing data.")
        with c3:
            reg_year = st.number_input(
                "Registration year *",
                min_value=1990,
                max_value=2026,
                value=int(prefill.get("year", 2022)),
                step=1,
                key="form_year",
            )

    with st.container(border=True):
        st.markdown("#### 2. Technical Specifications")
        t1, t2, t3 = st.columns(3)
        with t1:
            mileage_km = st.number_input(
                "Mileage (km) *",
                min_value=0,
                max_value=950000,
                value=prefill.get("mileage_km", 54200),
                step=1000,
                key="form_mileage",
            )
        with t2:
            fuels = FORM_OPTIONS["fuel_types"]
            fuel_default = prefill.get("fuel", fuels[0])
            fuel = st.selectbox(
                "Fuel type *",
                options=fuels,
                index=fuels.index(fuel_default) if fuel_default in fuels else 0,
                key="form_fuel",
            )
        with t3:
            trans = FORM_OPTIONS["transmissions"]
            trans_default = prefill.get("transmission", trans[0])
            transmission = st.selectbox(
                "Transmission *",
                options=trans,
                index=trans.index(trans_default) if trans_default in trans else 0,
                key="form_transmission",
            )

        t4, t5 = st.columns(2)
        with t4:
            _optional_integer_text("form_power", prefill.get("power_hp"), 30)
            power_hp_text = st.text_input(
                "Power (hp)",
                placeholder="Optional",
                key="form_power",
            )
        with t5:
            _optional_integer_text("form_disp", prefill.get("displacement_cc"), 600)
            displacement_cc_text = st.text_input(
                "Engine capacity (cc)",
                placeholder="Optional",
                key="form_disp",
            )
        t6, t7 = st.columns(2)
        with t6:
            bodies = FORM_OPTIONS["body_types"]
            body_default = prefill.get("body_type", bodies[0])
            body_type = st.selectbox(
                "Body type",
                options=bodies,
                index=bodies.index(body_default) if body_default in bodies else 0,
                key="form_body",
            )
        with t7:
            drives = FORM_OPTIONS["drivetrains"]
            drive_default = prefill.get("drivetrain", drives[0])
            drivetrain = st.selectbox(
                "Drivetrain",
                options=drives,
                index=drives.index(drive_default) if drive_default in drives else 0,
                key="form_drive",
            )

    with st.container(border=True):
        render_section_header("3. Listing and ownership details", "History details are saved for this analysis but do not change the estimated price.")
        a1, a2, a3 = st.columns(3)
        with a1:
            _optional_integer_text("form_doors", prefill.get("doors"), 2)
            doors_text = st.text_input(
                "Doors",
                placeholder="Optional",
                key="form_doors",
            )
        with a2:
            _optional_integer_text("form_seats", prefill.get("seats"), 2)
            seats_text = st.text_input(
                "Seats",
                placeholder="Optional",
                key="form_seats",
            )
        with a3:
            _optional_integer_text("form_owners", prefill.get("previous_owners"), 0)
            previous_owners_text = st.text_input(
                "Previous owners",
                placeholder="Optional",
                key="form_owners",
            )

        a4, a5, a6 = st.columns(3)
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
        with a6:
            countries = FORM_OPTIONS["countries"]
            c_default = prefill.get("country", countries[0])
            country = st.selectbox(
                "Seller country",
                options=countries,
                index=countries.index(c_default) if c_default in countries else 0,
                key="form_country",
            )

    # Visually separated Listing Details section (distinct accent styling)
    st.markdown(
        """
        <div class="cw-card-accent" style="margin-top:0.4rem;margin-bottom:0.4rem;">
            <div style="font-size:1.05rem;font-weight:700;color:#14263D;margin-bottom:0.15rem;">
                4. Listing Details (Separated from Vehicle Features)
            </div>
            <div style="font-size:0.84rem;color:#718096;">
                The asking price is compared with available price evidence.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        l1, l2 = st.columns([2.2, 1.0])
        with l1:
            asking_price = st.number_input(
                "Seller asking price *",
                min_value=0,
                max_value=2000000,
                value=prefill.get("asking_price", 27000),
                step=250,
                key="form_asking_price",
            )
        with l2:
            currencies = ["EUR"]
            currency = st.selectbox(
                "Currency * (currently supported)",
                options=currencies,
                index=0,
                key="form_currency",
            )

    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    btn_submit, btn_clear, _ = st.columns([1.6, 1.1, 2.3])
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
        # A new attempt invalidates the active live result immediately. Prior
        # analyses remain in the session history, but cannot appear as this result.
        st.session_state["cw_active_live_analysis_id"] = None
        st.session_state["cw_live_submission_error"] = None
        errors: list[str] = []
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
        if asking_price is None or asking_price <= 0:
            errors.append("Please enter a seller asking price greater than 0.")
        if currency != "EUR":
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
            "fuel": fuel,
            "transmission": transmission,
            "power_hp": int(power_hp) if power_hp is not None else None,
            "displacement_cc": int(displacement_cc) if displacement_cc is not None else None,
            "body_type": body_type,
            "drivetrain": None if drivetrain == "Not specified" else drivetrain,
            "doors": int(doors) if doors is not None else None,
            "seats": int(seats) if seats is not None else None,
            "previous_owners": int(previous_owners) if previous_owners is not None else None,
            "accident_history": None if accident_history == "Not specified" else accident_history,
            "service_history": None if service_history == "Not specified" else service_history,
            "country": country,
            "asking_price": int(asking_price),
            "currency": currency,
        }
        try:
            start_live_analysis_job(payload, state=st.session_state)
        except Exception as exc:
            mark_analysis_submission_failed(st.session_state, str(exc))
            st.error(f"This vehicle could not be analyzed. {exc}")
            return
        st.rerun()
