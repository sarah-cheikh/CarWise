"""Page 2 — New Vehicle Analysis."""

from __future__ import annotations

import streamlit as st

from app.components.metric_cards import render_section_header
from app.components.status_badges import render_live_banner
from app.data.mock_data import FORM_OPTIONS
from app.utils.backend import mark_analysis_submission_failed, submit_live_analysis
from app.utils.navigation import navigate_to


def render() -> None:
    """Render the New Vehicle Analysis input form."""
    render_live_banner(
        "This workflow calls the saved CarWise model and comparable-listing backend. "
        "The selected live result is shared across the workflow; unsupported evidence remains unavailable."
    )

    prefill = st.session_state.get("cw_form_prefill", {})

    top_l, top_r = st.columns([3.2, 1.2], vertical_alignment="center")
    with top_l:
        render_section_header(
            "Vehicle Specification & Listing Details",
            "Required fields are marked with *. Technical & history fields may be left blank if unknown.",
        )
    with top_r:
        if st.button("Load Sample Listing", key="load_sample_btn", type="secondary", use_container_width=True):
            st.session_state["cw_form_prefill"] = {
                "make": "BMW",
                "model": "320d Touring",
                "year": 2022,
                "mileage_km": 54200,
                "fuel": "Diesel",
                "transmission": "Automatic",
                "power_hp": 190,
                "displacement_cc": 1995,
                "body_type": "Estate / Wagon",
                "drivetrain": "RWD",
                "doors": 5,
                "seats": 5,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Full authorized service history",
                "country": "Germany",
                "asking_price": 27000,
                "currency": "EUR",
            }
            st.rerun()

    # Dynamic make selection outside form so model suggestions stay helpful, plus free-text override
    with st.container(border=True):
        st.markdown("#### 1. Vehicle Identity")
        c1, c2, c3 = st.columns([1.2, 1.4, 1.0])
        makes = FORM_OPTIONS["makes"]
        default_make = prefill.get("make", makes[0])
        make_idx = makes.index(default_make) if default_make in makes else 0
        with c1:
            make = st.selectbox("Make *", options=makes, index=make_idx, key="form_make")
        model_suggestions = FORM_OPTIONS["models_by_make"].get(make, [])
        default_model = prefill.get("model") or (model_suggestions[0] if model_suggestions else "")
        with c2:
            model = st.text_input(
                "Model *",
                value=default_model,
                placeholder="e.g., 320d Touring, Golf 1.5 eTSI",
                help="Enter the exact model or variant name.",
                key="form_model",
            )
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

        t4, t5, t6, t7 = st.columns(4)
        with t4:
            power_hp = st.number_input(
                "Power (hp)",
                min_value=30,
                max_value=1500,
                value=prefill.get("power_hp", None),
                step=5,
                placeholder="Optional",
                key="form_power",
            )
        with t5:
            displacement_cc = st.number_input(
                "Engine displacement (cc)",
                min_value=600,
                max_value=8000,
                value=prefill.get("displacement_cc", None),
                step=50,
                placeholder="Optional",
                key="form_disp",
            )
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
        st.markdown("#### 3. Additional Information")
        a1, a2, a3 = st.columns(3)
        with a1:
            doors = st.number_input(
                "Doors",
                min_value=2,
                max_value=6,
                value=prefill.get("doors", None),
                step=1,
                placeholder="Optional",
                key="form_doors",
            )
        with a2:
            seats = st.number_input(
                "Seats",
                min_value=2,
                max_value=9,
                value=prefill.get("seats", None),
                step=1,
                placeholder="Optional",
                key="form_seats",
            )
        with a3:
            previous_owners = st.number_input(
                "Previous owners",
                min_value=0,
                max_value=15,
                value=prefill.get("previous_owners", None),
                step=1,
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
                Asking price is evaluated against market evidence—never used as a vehicle specification input.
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
        submit_clicked = st.button("Analyze this vehicle", key="submit_vehicle_btn", type="primary", use_container_width=True)
    with btn_clear:
        if st.button("Cancel", key="cancel_form_btn", type="secondary", use_container_width=True):
            navigate_to("dashboard")

    if submit_clicked:
        # A new attempt invalidates the active live result immediately. Prior
        # analyses remain in the session history, but cannot appear as this result.
        mark_analysis_submission_failed(st.session_state, "A new analysis has not completed yet.")
        errors: list[str] = []
        if not make or not str(make).strip():
            errors.append("Please select a vehicle make.")
        if not model or not model.strip():
            errors.append("Please enter a vehicle model.")
        if mileage_km is None or mileage_km < 0:
            errors.append("Please provide a valid non-negative mileage.")
        if reg_year is None or int(reg_year) <= 0:
            errors.append("Please provide a valid registration year.")
        if asking_price is None or asking_price <= 0:
            errors.append("Please enter a seller asking price greater than 0.")
        if currency != "EUR":
            errors.append("The integrated analysis currently supports EUR only.")

        if errors:
            mark_analysis_submission_failed(st.session_state, " ".join(errors))
            for err in errors:
                st.error(err)
            return

        payload = {
            "make": make,
            "model": model.strip(),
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
            with st.spinner("Loading CarWise and analyzing this vehicle…"):
                submit_live_analysis(payload, state=st.session_state)
        except Exception as exc:
            st.error(f"Vehicle analysis failed. No new result was saved. {exc}")
            return

        st.session_state["cw_nav_origin"] = "workflow"
        st.session_state["cw_current_page"] = "analysis_overview"
        st.rerun()
