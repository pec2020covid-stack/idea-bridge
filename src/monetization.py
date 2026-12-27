"""Idea Bridge Pro Pass & Pakistan-Ready Activation Licensing Engine.

Designed for immediate real-world monetization in Pakistan (JazzCash / EasyPaisa / SadaPay /
NayaPay / Bank Transfer -> instant single-use activation key `IBPRO-XXXX-XXXX`, plus optional
online checkout link for Safepay / PayFast / LemonSqueezy / Stripe).
Works identically on both SQLite (local) and PostgreSQL (cloud persistent via DATABASE_URL).
"""
import html
import os
import re
import secrets
from datetime import datetime, timedelta
from urllib.parse import quote

import pandas as pd

from src import database as db

PRO_GATING_ENV = "IDEA_BRIDGE_PRO_GATING"
PRO_PRICE_PKR_ENV = "IDEA_BRIDGE_PRO_PRICE_PKR"
PAYMENT_INFO_ENV = "IDEA_BRIDGE_PAYMENT_INFO"
WHATSAPP_ENV = "IDEA_BRIDGE_WHATSAPP"
CHECKOUT_URL_ENV = "IDEA_BRIDGE_CHECKOUT_URL"

DEFAULT_PRICE_PKR = 499
DEFAULT_VALID_DAYS = 180
_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # unambiguous (no 0/O/1/I)

PRO_LICENSES_SQL = """CREATE TABLE IF NOT EXISTS pro_licenses (
    code TEXT PRIMARY KEY,
    plan_name TEXT NOT NULL,
    price_pkr INTEGER NOT NULL DEFAULT 499,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    redeemed_by_user_id TEXT DEFAULT '',
    redeemed_by_username TEXT DEFAULT '',
    redeemed_at TEXT DEFAULT '',
    note TEXT DEFAULT ''
)"""

USER_SUBSCRIPTIONS_SQL = """CREATE TABLE IF NOT EXISTS user_subscriptions (
    user_id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'pro',
    license_code TEXT DEFAULT '',
    price_pkr INTEGER NOT NULL DEFAULT 499,
    activated_at TEXT NOT NULL,
    expires_at TEXT DEFAULT ''
)"""


def pro_gating_enabled(secret_override: str = "") -> bool:
    """Pro paywall is ON by default so monetization is live; set IDEA_BRIDGE_PRO_GATING=0 to unlock all."""
    val = (secret_override or os.environ.get(PRO_GATING_ENV, "1")).strip().lower()
    return val not in ("0", "false", "no", "off")


def configured_pro_price_pkr(secret_override: str = "") -> int:
    raw = (secret_override or os.environ.get(PRO_PRICE_PKR_ENV, "")).strip()
    try:
        p = int(raw)
        return max(50, min(p, 50000))
    except (TypeError, ValueError):
        return DEFAULT_PRICE_PKR


def configured_payment_info(secret_override: str = "") -> str:
    val = (secret_override or os.environ.get(PAYMENT_INFO_ENV, "")).strip()
    return val or "EasyPaisa / JazzCash / SadaPay / NayaPay — configure your number via IDEA_BRIDGE_PAYMENT_INFO in Secrets."


def configured_whatsapp_number(secret_override: str = "") -> str:
    raw = (secret_override or os.environ.get(WHATSAPP_ENV, "")).strip()
    return re.sub(r"[^0-9]", "", raw)


def configured_checkout_url(secret_override: str = "") -> str:
    val = (secret_override or os.environ.get(CHECKOUT_URL_ENV, "")).strip()
    return val if re.match(r"^https?://[^\s]+$", val, re.I) else ""


def ensure_monetization_tables(conn) -> None:
    conn.execute(PRO_LICENSES_SQL)
    conn.execute(USER_SUBSCRIPTIONS_SQL)


def normalize_license_code(raw: str) -> str:
    clean = re.sub(r"[^A-Z0-9]", "", str(raw or "").upper())
    if clean.startswith("IBPRO") and len(clean) == 13:
        return f"IBPRO-{clean[5:9]}-{clean[9:13]}"
    return str(raw or "").strip().upper()


def _random_code() -> str:
    p1 = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))
    p2 = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))
    return f"IBPRO-{p1}-{p2}"


def generate_license_codes(
    conn,
    count: int = 1,
    price_pkr: int = DEFAULT_PRICE_PKR,
    plan_name: str = "Semester Pro Pass",
    note: str = "",
) -> list:
    """Create 1..100 single-use activation keys (`IBPRO-XXXX-XXXX`) stored in DB."""
    ensure_monetization_tables(conn)
    n = max(1, min(int(count), 100))
    price = max(0, int(price_pkr))
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    created = []
    for _ in range(n):
        code = _random_code()
        while conn.execute("SELECT 1 FROM pro_licenses WHERE code=?", (code,)).fetchone():
            code = _random_code()
        conn.execute(
            "INSERT INTO pro_licenses (code, plan_name, price_pkr, status, created_at, note) VALUES (?,?,?,?,?,?)",
            (code, plan_name.strip() or "Semester Pro Pass", price, "active", now, str(note or "").strip()[:120]),
        )
        created.append(code)
    conn.commit()
    return created


def get_user_subscription(conn, user_id: str):
    """Return active unexpired subscription dict for user_id, or None."""
    if not user_id:
        return None
    ensure_monetization_tables(conn)
    row = conn.execute("SELECT * FROM user_subscriptions WHERE user_id=?", (str(user_id),)).fetchone()
    if not row:
        return None
    sub = dict(row)
    exp = str(sub.get("expires_at") or "").strip()
    if exp:
        try:
            if datetime.strptime(exp[:10], "%Y-%m-%d") < datetime.now() - timedelta(days=1):
                return None
        except ValueError:
            pass
    return sub


def is_user_pro(conn, user: dict, gating_override: str = "") -> bool:
    """Return True if this user has Pro access (Admin, gating disabled, or active Pro subscription)."""
    if not pro_gating_enabled(gating_override):
        return True
    if not user:
        return False
    if user.get("role") == "admin":
        return True
    return get_user_subscription(conn, user.get("user_id", "")) is not None


def redeem_license_code(conn, user: dict, raw_code: str, valid_days: int = DEFAULT_VALID_DAYS) -> dict:
    """Redeem a single-use `IBPRO-XXXX-XXXX` key for the logged-in user."""
    if not user or not user.get("user_id"):
        raise ValueError("Please sign in first to activate a Pro key.")
    ensure_monetization_tables(conn)
    code = normalize_license_code(raw_code)
    if not code:
        raise ValueError("Enter your Pro activation key (format: IBPRO-XXXX-XXXX).")
    row = conn.execute("SELECT * FROM pro_licenses WHERE code=?", (code,)).fetchone()
    if not row:
        raise ValueError("Invalid activation key. Double-check the code or contact Idea Bridge support.")
    lic = dict(row)
    if lic["status"] != "active":
        raise ValueError("This activation key has already been redeemed or revoked.")

    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M")
    exp_s = (now_dt + timedelta(days=int(valid_days))).strftime("%Y-%m-%d")
    uid = str(user["user_id"])
    uname = str(user.get("username") or uid)

    conn.execute(
        "UPDATE pro_licenses SET status='redeemed', redeemed_by_user_id=?, redeemed_by_username=?, redeemed_at=? "
        "WHERE code=?",
        (uid, uname, now_s, code),
    )
    existing = conn.execute("SELECT 1 FROM user_subscriptions WHERE user_id=?", (uid,)).fetchone()
    if existing:
        conn.execute(
            "UPDATE user_subscriptions SET username=?, plan=?, license_code=?, price_pkr=?, activated_at=?, expires_at=? "
            "WHERE user_id=?",
            (uname, lic["plan_name"], code, int(lic["price_pkr"]), now_s, exp_s, uid),
        )
    else:
        conn.execute(
            "INSERT INTO user_subscriptions (user_id, username, plan, license_code, price_pkr, activated_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, uname, lic["plan_name"], code, int(lic["price_pkr"]), now_s, exp_s),
        )
    conn.commit()
    return dict(user_id=uid, username=uname, plan=lic["plan_name"], license_code=code,
                price_pkr=int(lic["price_pkr"]), activated_at=now_s, expires_at=exp_s)


def grant_pro_manually(conn, user_id: str, username: str, days: int = DEFAULT_VALID_DAYS,
                       price_pkr: int = 0, note: str = "Admin grant") -> dict:
    """Admin shortcut: directly activate Pro for any user without generating a key."""
    ensure_monetization_tables(conn)
    now_dt = datetime.now()
    now_s = now_dt.strftime("%Y-%m-%d %H:%M")
    exp_s = (now_dt + timedelta(days=max(1, int(days)))).strftime("%Y-%m-%d")
    uid = str(user_id)
    uname = str(username)
    plan_txt = f"Pro ({note})" if note else "Semester Pro Pass"
    existing = conn.execute("SELECT 1 FROM user_subscriptions WHERE user_id=?", (uid,)).fetchone()
    if existing:
        conn.execute(
            "UPDATE user_subscriptions SET username=?, plan=?, license_code=?, price_pkr=?, activated_at=?, expires_at=? "
            "WHERE user_id=?",
            (uname, plan_txt, "ADMIN-GRANT", int(price_pkr), now_s, exp_s, uid),
        )
    else:
        conn.execute(
            "INSERT INTO user_subscriptions (user_id, username, plan, license_code, price_pkr, activated_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, uname, plan_txt, "ADMIN-GRANT", int(price_pkr), now_s, exp_s),
        )
    conn.commit()
    return dict(user_id=uid, username=uname, plan=plan_txt, expires_at=exp_s)


def revoke_pro(conn, user_id: str) -> None:
    ensure_monetization_tables(conn)
    conn.execute("DELETE FROM user_subscriptions WHERE user_id=?", (str(user_id),))
    conn.commit()


def revenue_summary(conn) -> dict:
    """Return Admin revenue KPIs + full licenses & active subscribers tables."""
    ensure_monetization_tables(conn)
    lic_df = db._read_df(
        conn,
        "SELECT code, plan_name, price_pkr, status, created_at, redeemed_by_username, redeemed_at, note "
        "FROM pro_licenses ORDER BY created_at DESC, code DESC",
    )
    sub_df = db._read_df(
        conn,
        "SELECT user_id, username, plan, license_code, price_pkr, activated_at, expires_at "
        "FROM user_subscriptions ORDER BY activated_at DESC",
    )
    redeemed_df = lic_df[lic_df["status"] == "redeemed"] if not lic_df.empty else lic_df
    unused_n = int((lic_df["status"] == "active").sum()) if not lic_df.empty else 0
    rev_from_keys = int(pd.to_numeric(redeemed_df["price_pkr"], errors="coerce").sum()) if not redeemed_df.empty else 0
    manual_subs = sub_df[sub_df["license_code"] == "ADMIN-GRANT"] if not sub_df.empty else sub_df
    rev_manual = int(pd.to_numeric(manual_subs["price_pkr"], errors="coerce").sum()) if not manual_subs.empty else 0
    return dict(
        total_revenue_pkr=rev_from_keys + rev_manual,
        active_pro_users=len(sub_df),
        redeemed_keys=len(redeemed_df),
        unused_keys=unused_n,
        licenses=lic_df,
        subscribers=sub_df,
    )


def render_pro_upgrade_panel(
    conn,
    user: dict,
    feature_name: str,
    secret_getter,
    icon_3d_fn,
    key_prefix: str = "pro_gate",
) -> None:
    """Render a luxury Burgundy & Champagne-Gold Pro Pass upgrade & instant activation panel."""
    import streamlit as st

    price = configured_pro_price_pkr(secret_getter(PRO_PRICE_PKR_ENV))
    pay_info = configured_payment_info(secret_getter(PAYMENT_INFO_ENV))
    wa_num = configured_whatsapp_number(secret_getter(WHATSAPP_ENV))
    checkout = configured_checkout_url(secret_getter(CHECKOUT_URL_ENV))
    uname = (user or {}).get("username", "student")

    st.markdown(
        f"<div style='background:linear-gradient(135deg,#3C0A17 0%,#6E162A 58%,#2A0710 100%);"
        f"border:1.5px solid rgba(226,191,126,0.72);border-radius:18px;padding:1.35rem 1.5rem;"
        f"color:#FFFBF8;box-shadow:0 16px 36px rgba(15,4,8,0.28);margin:0.6rem 0 0.85rem 0;'>"
        f"<div style='display:flex;align-items:center;gap:0.85rem;flex-wrap:wrap;'>"
        f"{icon_3d_fn('crown', 48)}"
        f"<div style='flex:1;min-width:220px;'>"
        f"<div style='font-size:0.72rem;letter-spacing:0.14em;text-transform:uppercase;color:#F3DFB8;font-weight:700;'>"
        f"IDEA BRIDGE PRO PASS · PKR {price:,} / SEMESTER</div>"
        f"<div style='font-family:Playfair Display,Georgia,serif;font-size:1.35rem;font-weight:800;color:#FFFFFF;margin:0.15rem 0;'>"
        f"Unlock {html.escape(feature_name)}</div>"
        f"<div style='font-size:0.86rem;color:rgba(255,246,240,0.88);line-height:1.5;'>"
        f"Includes full Hardware/Software Build &amp; Coding Manuals (.md), 1-click Submission-Ready FYP Proposal &amp; "
        f"Viva Defense Packs, and ATS CV Downloads for 6 months.</div>"
        f"</div></div></div>",
        unsafe_allow_html=True,
    )

    p1, p2 = st.columns([1.25, 1.0])
    with p1:
        st.markdown("**Step 1 · Pay via EasyPaisa / JazzCash / SadaPay / Bank**")
        st.info(pay_info, icon=":material/payments:")
        btn_cols = st.columns(2 if (wa_num and checkout) else 1)
        idx_c = 0
        if wa_num:
            wa_msg = quote(f"Assalam-o-Alaikum! I want Idea Bridge Pro Pass (PKR {price}). My username is: {uname}")
            btn_cols[idx_c].link_button(
                "Send Screenshot on WhatsApp →",
                f"https://wa.me/{wa_num}?text={wa_msg}",
                type="primary",
                width="stretch",
            )
            idx_c += 1
        if checkout:
            btn_cols[idx_c].link_button(
                f"Pay Online (PKR {price:,}) →",
                checkout,
                type="primary" if not wa_num else "secondary",
                width="stretch",
            )
        if not wa_num and not checkout:
            st.caption("Send your payment receipt to the Idea Bridge team to receive your instant 1-time activation key.")

    with p2:
        st.markdown("**Step 2 · Paste Your Activation Key**")
        with st.form(f"{key_prefix}_redeem_form", clear_on_submit=True):
            code_in = st.text_input(
                "Activation Key",
                placeholder="e.g. IBPRO-7K4M-9X2P",
                label_visibility="collapsed",
            )
            if st.form_submit_button("Activate Pro Pass →", type="primary", width="stretch"):
                try:
                    sub = redeem_license_code(conn, user, code_in)
                    st.success(f"Idea Bridge Pro activated until {sub['expires_at']}! Reloading your unlocked features...")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))


def render_admin_revenue_dashboard(conn, secret_getter) -> None:
    """Admin Console Pro & Revenue tab: live earnings, 1-click key generator, manual grant/revoke."""
    import streamlit as st

    rev = revenue_summary(conn)
    default_price = configured_pro_price_pkr(secret_getter(PRO_PRICE_PKR_ENV))
    gating_on = pro_gating_enabled(secret_getter(PRO_GATING_ENV))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Revenue", f"PKR {rev['total_revenue_pkr']:,}")
    k2.metric("Active Pro Students", rev["active_pro_users"])
    k3.metric("Keys Redeemed", rev["redeemed_keys"])
    k4.metric("Unused Keys Ready", rev["unused_keys"])
    st.caption(
        f"Pro Paywall status: **{'ACTIVE (Earning Mode)' if gating_on else 'OFF (All Features Free)'}** · "
        f"Default price: **PKR {default_price:,}** (change via `IDEA_BRIDGE_PRO_PRICE_PKR` in Secrets)."
    )

    st.subheader("Generate Pro Activation Keys (`IBPRO-XXXX-XXXX`)")
    with st.form("adm_gen_keys_form"):
        g1, g2, g3, g4 = st.columns([0.9, 1.1, 1.5, 1.6])
        n_keys = g1.number_input("Count", min_value=1, max_value=50, value=1, step=1)
        p_pkr = g2.number_input("Price (PKR)", min_value=0, max_value=50000, value=default_price, step=50)
        plan_lbl = g3.text_input("Plan Name", value="Semester Pro Pass")
        note_txt = g4.text_input("Buyer / Note (optional)", placeholder="e.g. EasyPaisa Ali EE")
        if st.form_submit_button(":material/key: Generate Activation Key(s)", type="primary"):
            new_codes = generate_license_codes(conn, count=int(n_keys), price_pkr=int(p_pkr),
                                               plan_name=plan_lbl, note=note_txt)
            st.session_state["adm_last_generated_keys"] = new_codes
            st.success(f"Generated {len(new_codes)} key(s) — copy below and send to your student!")

    if st.session_state.get("adm_last_generated_keys"):
        st.code("\n".join(st.session_state["adm_last_generated_keys"]), language="text")

    with st.expander(":material/person_add: Manually Grant or Revoke Pro for a Student"):
        users_df = db.list_users(conn)
        stu_df = users_df[users_df["role"] == "student"]
        if stu_df.empty:
            st.info("No student accounts found.")
        else:
            u_map = {r.user_id: f"{r.username} ({r.anon_student_id})" for r in stu_df.itertuples()}
            mc1, mc2, mc3 = st.columns([2.2, 1.0, 1.2])
            pick_uid = mc1.selectbox("Student account", list(u_map), format_func=u_map.get, key="adm_pro_pick_u")
            grant_days = mc2.number_input("Valid days", min_value=7, max_value=730, value=180, step=30, key="adm_pro_days")
            grant_pkr = mc3.number_input("Recorded PKR", min_value=0, max_value=50000, value=default_price, step=50, key="adm_pro_pkr")
            gb1, gb2, _ = st.columns([1.4, 1.2, 2.4])
            if gb1.button(":material/verified: Grant Pro Now", type="primary", key="adm_do_grant"):
                uname_sel = stu_df[stu_df["user_id"] == pick_uid].iloc[0]["username"]
                grant_pro_manually(conn, pick_uid, uname_sel, days=int(grant_days), price_pkr=int(grant_pkr))
                st.success(f"Granted Pro Pass to {uname_sel} for {int(grant_days)} days.")
                st.rerun()
            if gb2.button(":material/delete: Revoke Pro", key="adm_do_revoke"):
                revoke_pro(conn, pick_uid)
                st.warning("Pro access revoked for selected account.")
                st.rerun()

    st.subheader("Activation Keys Ledger")
    if rev["licenses"].empty:
        st.caption("No activation keys generated yet.")
    else:
        st.dataframe(rev["licenses"], hide_index=True, width="stretch")
        st.download_button(
            ":material/download: Download Keys & Revenue Ledger (.csv)",
            data=rev["licenses"].to_csv(index=False).encode("utf-8-sig"),
            file_name="idea_bridge_revenue_keys.csv",
            mime="text/csv",
            key="adm_dl_keys_csv",
        )

    st.subheader("Active Pro Subscribers")
    if rev["subscribers"].empty:
        st.caption("No active Pro subscribers yet.")
    else:
        st.dataframe(rev["subscribers"], hide_index=True, width="stretch")
