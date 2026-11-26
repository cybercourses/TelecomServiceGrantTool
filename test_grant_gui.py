#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for grant-exe/grant_gui.py (headless under xvfb).

Covers: window title + Telecom Service branding, all six tabs,
token store round-trip (DPAPI on Windows, 0600 file elsewhere),
API client host pinning (only /internal/* paths), the Members-tab
title panel (click a row -> panel next to the ID with the current
title, 4 presets defaulting to "عضو مميز", custom title, grant /
remove through the /internal/member-title path, list refresh),
the Members-tab ban panel (ban / kick / unban through
/internal/member-ban with a duration picker; the owner and the bot
itself can never be banned), the Revenue tab (USDT totals, payer
rows with a paid/manual badge, payment history per subscriber),
and the BILINGUAL interface — every string exists in Arabic and
English, and the header toggle re-renders every screen in both
languages with no missing labels. No network calls are made.

Run:  xvfb-run -a python3 test_grant_gui.py   (from grant-exe/)
"""
import datetime
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grant_gui  # noqa: E402


class StringsTests(unittest.TestCase):
    def test_every_string_has_arabic_and_english(self):
        missing = []
        for key, entry in grant_gui.STRINGS.items():
            for lang in ("ar", "en"):
                text = entry.get(lang) if isinstance(entry, dict) else None
                if not text or not str(text).strip():
                    missing.append("%s[%s]" % (key, lang))
        self.assertEqual(missing, [])

    def test_every_error_string_has_arabic_and_english(self):
        for table in (grant_gui.ERR_STRINGS, grant_gui.HTTP_ERR_STRINGS):
            for key, entry in table.items():
                for lang in ("ar", "en"):
                    self.assertTrue(entry.get(lang), "%s[%s]" % (key, lang))

    def test_brand_and_title_stay_latin_in_both(self):
        for lang in ("ar", "en"):
            self.assertIn("Telecom Service",
                          grant_gui.STRINGS["app_title"][lang])
            self.assertIn("Telecom Service",
                          grant_gui.STRINGS["footer"][lang])
        self.assertEqual(grant_gui.TITLE_LABEL, "⭐ عضو مميز")


class TokenStoreTests(unittest.TestCase):
    def test_round_trip_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp
            try:
                store = grant_gui.TokenStore()
                self.assertIsNone(store.load())
                store.save("my-test-token-123")
                self.assertEqual(store.load(), "my-test-token-123")
                fp = grant_gui.TokenStore.fingerprint("my-test-token-123")
                self.assertEqual(len(fp), 8)
                self.assertNotIn("my-test-token-123", fp)
                store.clear()
                self.assertIsNone(store.load())
            finally:
                os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)


class ApiClientTests(unittest.TestCase):
    def test_rejects_non_internal_paths(self):
        client = grant_gui.ApiClient("token")
        for path in ("https://evil.example/x", "/lessons",
                     "/internal/../etc/passwd"):
            with self.assertRaises(grant_gui.ApiError):
                client.request("GET", path)

    def test_error_mapping_bilingual(self):
        client = grant_gui.ApiClient("token", lang="ar")
        self.assertIn("رقم", client._text(grant_gui.ERR_STRINGS,
                                          "bad_telegram_id", ""))
        client.lang = "en"
        self.assertIn("ID", client._text(grant_gui.ERR_STRINGS,
                                         "bad_telegram_id", ""))


class GuiTests(unittest.TestCase):
    def test_window_branding_and_tabs(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp
            try:
                app = grant_gui.GrantToolApp()
                try:
                    self.assertIn("Telecom Service", app.title())
                    tabs = [app.notebook.tab(i, "text") for i in
                            range(app.notebook.index("end"))]
                    self.assertEqual(tabs, ["فتح الدورة", "الأعضاء",
                                            "إحصائيات", "الإيرادات",
                                            "شرائح eSIM", "حالة البوت"])
                    # Header shows the brand; footer the copyright.
                    texts = []
                    for widget in app.winfo_children():
                        texts.extend(self._labels(widget))
                    joined = " ".join(texts)
                    self.assertIn("Telecom Service", joined)
                    self.assertIn("@Telecom_Service", joined)
                    self.assertIn("دورات الأمن السيبراني", joined)
                    self.assertIn("جميع الحقوق محفوظة", joined)
                    # Grant tab has its fields; eSIM tab warns.
                    self.assertTrue(app.grant_id.winfo_exists())
                    self.assertEqual(app.grant_days.get(), "30")
                    self.assertTrue(app.esim_code.winfo_exists())
                    self.assertEqual(app.esim_code.cget("show"), "•")
                finally:
                    app.destroy()
            finally:
                os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)

    def test_language_toggle_renders_all_screens_both_ways(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp
            try:
                app = grant_gui.GrantToolApp()
                try:
                    # Default is Arabic.
                    self.assertEqual(app.lang, "ar")
                    self.assertEqual(
                        app.notebook.tab(0, "text"), "فتح الدورة")
                    self.assertEqual(app.grant_btn_w.cget("text"),
                                     "✅ افتح الدورة")
                    # Switch to English: every screen re-renders.
                    app.set_lang("en")
                    self.assertEqual(app.lang, "en")
                    self.assertEqual(app.notebook.tab(0, "text"),
                                     "Grant course")
                    self.assertEqual(app.notebook.tab(1, "text"), "Members")
                    self.assertEqual(app.notebook.tab(2, "text"),
                                     "Statistics")
                    self.assertEqual(app.notebook.tab(3, "text"),
                                     "Revenue")
                    self.assertEqual(app.notebook.tab(4, "text"), "eSIM")
                    self.assertEqual(app.notebook.tab(5, "text"),
                                     "Bot status")
                    self.assertEqual(app.grant_btn_w.cget("text"),
                                     "✅ Grant course")
                    self.assertIn("secret",
                                  app.esim_warn_w.cget("text").lower())
                    self.assertIn("Telegram does not let a bot",
                                  app.members_note_w.cget("text"))
                    self.assertEqual(app.token_save_btn.cget("text"),
                                     "Save token")
                    self.assertIn("All rights reserved",
                                  app.footer_label.cget("text"))
                    # Brand stays Latin in English too.
                    self.assertIn("Telecom Service", app.title())
                    # Table headings follow the language too.
                    self.assertEqual(
                        app.members_tree.heading("name", "text"), "Name")
                    self.assertEqual(
                        app.esim_tree.heading("country", "text"), "Country")
                    # No empty key labels anywhere in English.
                    for text in self._labels(app):
                        self.assertTrue(text.strip(), "empty label")
                    # Back to Arabic: everything returns.
                    app.set_lang("ar")
                    self.assertEqual(
                        app.members_tree.heading("name", "text"), "الاسم")
                    self.assertEqual(
                        app.esim_tree.heading("country", "text"), "الدولة")
                    self.assertEqual(app.notebook.tab(0, "text"),
                                     "فتح الدورة")
                    self.assertEqual(app.grant_btn_w.cget("text"),
                                     "✅ افتح الدورة")
                    self.assertIn("سرية", app.esim_warn_w.cget("text"))
                    for text in self._labels(app):
                        self.assertTrue(text.strip(), "empty label")
                    # Cairo label on timestamps in both languages.
                    app.set_lang("en")
                    self.assertIn("(Cairo)", app._fmt_ts(1780000000))
                    app.set_lang("ar")
                    self.assertIn("(القاهرة)", app._fmt_ts(1780000000))
                finally:
                    app.destroy()
            finally:
                os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)

    @staticmethod
    def _labels(widget):
        out = []
        try:
            text = widget.cget("text")
            if text:
                out.append(str(text))
        except Exception:
            pass
        for child in widget.winfo_children():
            out.extend(GuiTests._labels(child))
        return out


class _FakeApiClient:
    """Records every request; answers /internal/members and
    /internal/revenue from .members / .revenue."""

    def __init__(self):
        self.calls = []
        self.members = {"ok": True, "members": [], "count": 0}
        self.revenue = {"ok": True, "total_usdt": "0.00",
                        "payments_count": 0, "paid_users": 0,
                        "active_paid": 0, "active_manual": 0,
                        "expired_paid": 0, "expired_manual": 0,
                        "subscribers": [], "payments": []}

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path == "/internal/members":
            return dict(self.members)
        if path == "/internal/revenue":
            return dict(self.revenue)
        return {"ok": True, "queue_id": "q-test"}


def _member_dict(tid, name="أحمد", has_title=False):
    return {"telegram_id": str(tid), "name": name, "username": "ahmed",
            "joined_at_cairo": "2026-11-26 05:00",
            "subscription": "none", "active": False, "expires_at": 0,
            "has_title": has_title}


class MembersTitlePanelTests(unittest.TestCase):
    """The Members-tab title panel: click a row -> the panel next to
    the ID shows the current title, the 4 presets (default "عضو
    مميز"), a custom-title field, and grant/remove buttons that call
    the /internal/member-title path and refresh the list. Network is
    faked; run_in_thread is made synchronous."""

    def _make_app(self):
        tmp = tempfile.TemporaryDirectory()
        os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp.name
        app = grant_gui.GrantToolApp()
        fake = _FakeApiClient()
        app.client = fake
        app.run_in_thread = lambda fn, on_done: on_done("ok", fn())
        return tmp, app, fake

    def _close(self, tmp, app):
        try:
            app.destroy()
        finally:
            os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)
            tmp.cleanup()

    def _add_row(self, app, name, tid, title_cell):
        return app.members_tree.insert("", "end", values=(
            name, "@" + name, str(tid),
            "2026-11-26 05:00 (القاهرة)", "غير مشترك", "—", title_cell))

    def _select(self, app, item):
        app.members_tree.selection_set(item)
        app._on_member_selected()
        app.update_idletasks()

    def test_selecting_member_shows_panel_next_to_id(self):
        tmp, app, _ = self._make_app()
        try:
            titled = self._add_row(app, "أحمد", 111,
                                   grant_gui.TITLE_LABEL)
            plain = self._add_row(app, "سارة", 222, "—")
            # The selection binding is registered.
            self.assertTrue(app.members_tree.bind("<<TreeviewSelect>>"))
            # Buttons start disabled until a member is picked.
            self.assertTrue(
                app.members_title_grant_btn.instate(["disabled"]))
            self.assertTrue(
                app.members_title_remove_btn.instate(["disabled"]))
            self.assertIn("دوس على صف",
                          app.title_selected_w.cget("text"))
            # Click the titled member: ID + current title, no star.
            self._select(app, titled)
            self.assertIn("111", app.title_selected_w.cget("text"))
            self.assertIn("أحمد", app.title_selected_w.cget("text"))
            self.assertEqual(app.title_current_w.cget("text"), "عضو مميز")
            self.assertFalse(
                app.members_title_grant_btn.instate(["disabled"]))
            self.assertFalse(
                app.members_title_remove_btn.instate(["disabled"]))
            # Click the plain member: "no title".
            self._select(app, plain)
            self.assertIn("222", app.title_selected_w.cget("text"))
            self.assertEqual(app.title_current_w.cget("text"), "بدون لقب")
        finally:
            self._close(tmp, app)

    def test_preset_titles_default_first(self):
        tmp, app, _ = self._make_app()
        try:
            values = list(app.title_preset.cget("values"))
            self.assertEqual(values, ["عضو مميز", "عضو نشط",
                                      "عضو ذهبي", "خبير"])
            self.assertEqual(values, list(grant_gui.PRESET_TITLES))
            self.assertEqual(app.title_preset.get(), "عضو مميز")
            self.assertNotIn("⭐", "".join(values))
        finally:
            self._close(tmp, app)

    def test_grant_title_sends_preset_and_refreshes_list(self):
        tmp, app, fake = self._make_app()
        orig_info = grant_gui.messagebox.showinfo
        grant_gui.messagebox.showinfo = lambda *a, **k: None
        try:
            fake.members = {"ok": True, "count": 1, "members": [
                _member_dict(111, "أحمد", has_title=True)]}
            item = self._add_row(app, "أحمد", 111, "—")
            self._select(app, item)
            app.title_preset.set("عضو ذهبي")
            app._members_title_grant()
            self.assertIn(
                ("POST", "/internal/member-title",
                 {"telegram_id": "111", "action": "grant",
                  "title": "عضو ذهبي"}),
                fake.calls)
            # The list refreshes right after: title shows by the ID.
            self.assertIn(("GET", "/internal/members", None), fake.calls)
            rows = app.members_tree.get_children()
            self.assertEqual(len(rows), 1)
            self.assertEqual(
                app.members_tree.item(rows[0])["values"][6],
                grant_gui.TITLE_LABEL)
        finally:
            grant_gui.messagebox.showinfo = orig_info
            self._close(tmp, app)

    def test_grant_title_custom_text_wins_over_preset(self):
        tmp, app, fake = self._make_app()
        orig_info = grant_gui.messagebox.showinfo
        grant_gui.messagebox.showinfo = lambda *a, **k: None
        try:
            item = self._add_row(app, "أحمد", 111, "—")
            self._select(app, item)
            app.title_preset.set("عضو نشط")
            app.title_custom.insert(0, "نجم المجموعة")
            app._members_title_grant()
            self.assertIn(
                ("POST", "/internal/member-title",
                 {"telegram_id": "111", "action": "grant",
                  "title": "نجم المجموعة"}),
                fake.calls)
        finally:
            grant_gui.messagebox.showinfo = orig_info
            self._close(tmp, app)

    def test_grant_title_too_long_warns_and_sends_nothing(self):
        tmp, app, fake = self._make_app()
        orig_warn = grant_gui.messagebox.showwarning
        warned = []
        grant_gui.messagebox.showwarning = lambda *a, **k: warned.append(a)
        try:
            item = self._add_row(app, "أحمد", 111, "—")
            self._select(app, item)
            app.title_custom.insert(0, "ا" * 17)
            app._members_title_grant()
            self.assertEqual(fake.calls, [])
            self.assertTrue(warned)
        finally:
            grant_gui.messagebox.showwarning = orig_warn
            self._close(tmp, app)

    def test_remove_title_calls_remove_and_refreshes_list(self):
        tmp, app, fake = self._make_app()
        orig_info = grant_gui.messagebox.showinfo
        orig_ask = grant_gui.messagebox.askyesno
        grant_gui.messagebox.showinfo = lambda *a, **k: None
        grant_gui.messagebox.askyesno = lambda *a, **k: True
        try:
            item = self._add_row(app, "أحمد", 111, grant_gui.TITLE_LABEL)
            self._select(app, item)
            app._members_title_remove()
            self.assertIn(
                ("POST", "/internal/member-title",
                 {"telegram_id": "111", "action": "remove"}),
                fake.calls)
            self.assertIn(("GET", "/internal/members", None), fake.calls)
        finally:
            grant_gui.messagebox.showinfo = orig_info
            grant_gui.messagebox.askyesno = orig_ask
            self._close(tmp, app)

    def test_title_panel_bilingual(self):
        tmp, app, _ = self._make_app()
        try:
            self.assertEqual(app.title_panel.cget("text"), "اللقب")
            self.assertEqual(app.title_current_label_w.cget("text"),
                             "اللقب الحالي:")
            item = self._add_row(app, "أحمد", 111, "—")
            self._select(app, item)
            self.assertEqual(app.title_current_w.cget("text"), "بدون لقب")
            app.set_lang("en")
            self.assertEqual(app.title_panel.cget("text"), "Title")
            self.assertEqual(app.title_current_label_w.cget("text"),
                             "Current title:")
            self.assertEqual(app.title_pick_label_w.cget("text"),
                             "Pick a title:")
            self.assertEqual(app.title_custom_label_w.cget("text"),
                             "Or type a custom title:")
            self.assertEqual(app.title_current_w.cget("text"), "No title")
            self.assertIn("Member:", app.title_selected_w.cget("text"))
            self.assertIn("ID: 111", app.title_selected_w.cget("text"))
            # Preset titles stay Arabic: they are the real titles.
            self.assertEqual(list(app.title_preset.cget("values")),
                             list(grant_gui.PRESET_TITLES))
            self.assertEqual(app.members_title_grant_btn.cget("text"),
                             "⭐ Grant title")
            app.set_lang("ar")
            self.assertEqual(app.title_current_label_w.cget("text"),
                             "اللقب الحالي:")
        finally:
            self._close(tmp, app)

    def test_members_list_shows_real_title_text(self):
        tmp, app, fake = self._make_app()
        try:
            fake.members = {"ok": True, "count": 2, "members": [
                dict(_member_dict(111, "أحمد", has_title=True),
                     title="عضو ذهبي"),
                _member_dict(222, "سارة", has_title=True),
            ]}
            app._load_members()
            rows = app.members_tree.get_children()
            self.assertEqual(len(rows), 2)
            # The real title text, not the star marker.
            self.assertEqual(
                app.members_tree.item(rows[0])["values"][6], "عضو ذهبي")
            # has_title but no title text -> the display label.
            self.assertEqual(
                app.members_tree.item(rows[1])["values"][6],
                grant_gui.TITLE_LABEL)
            # Clicking the real-title row shows that title in the panel.
            self._select(app, rows[0])
            self.assertEqual(app.title_current_w.cget("text"), "عضو ذهبي")
        finally:
            self._close(tmp, app)


def _revenue_payload():
    now = time.time()
    return {"ok": True, "currency": "USDT", "total_usdt": "20.00",
            "total_usdt_cents": 2000, "payments_count": 3,
            "paid_users": 2, "active_paid": 1, "active_manual": 1,
            "expired_paid": 1, "expired_manual": 0,
            "subscribers": [
                {"telegram_id": "777010", "source": "paid",
                 "expires_at": now + 20 * 86400, "name": "Amina",
                 "username": "amina", "amount_cents": 500,
                 "amount_usd": "5.00", "paid_at": now - 10 * 86400,
                 "days_left": 20, "active": True},
                {"telegram_id": "777011", "source": "manual_grant",
                 "expires_at": now + 5 * 86400, "name": "",
                 "username": None, "amount_cents": 0,
                 "amount_usd": "0.00", "paid_at": now - 2 * 86400,
                 "days_left": 5, "active": True},
            ],
            "payments": [
                {"telegram_id": "777010", "amount_cents": 500,
                 "amount_usd": "5.00", "paid_at": now - 10 * 86400,
                 "tx_hash": "txaaa", "network": "TRC20"},
                {"telegram_id": "777010", "amount_cents": 500,
                 "amount_usd": "5.00", "paid_at": now - 40 * 86400,
                 "tx_hash": "txccc", "network": "TRC20"},
            ]}


class RevenueTabTests(unittest.TestCase):
    """The Revenue tab: GET /internal/revenue -> totals header +
    subscribers table (name falls back to the ID, paid/manual
    badge) + payment history for the selected subscriber. A 401 /
    503 error shows as a message, never a crash. Network is faked;
    run_in_thread is made synchronous."""

    def _make_app(self):
        tmp = tempfile.TemporaryDirectory()
        os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp.name
        app = grant_gui.GrantToolApp()
        fake = _FakeApiClient()
        app.client = fake
        app.run_in_thread = lambda fn, on_done: on_done("ok", fn())
        return tmp, app, fake

    def _close(self, tmp, app):
        try:
            app.destroy()
        finally:
            os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)
            tmp.cleanup()

    def test_revenue_loads_totals_and_rows(self):
        tmp, app, fake = self._make_app()
        try:
            fake.revenue = _revenue_payload()
            app._load_revenue()
            text = app.revenue_text.get("1.0", "end")
            self.assertIn("20.00", text)
            self.assertIn("3", text)
            self.assertIn(("GET", "/internal/revenue", None), fake.calls)
            rows = app.revenue_tree.get_children()
            self.assertEqual(len(rows), 2)
            paid = app.revenue_tree.item(rows[0])["values"]
            self.assertEqual(paid[0], "Amina")
            self.assertEqual(paid[1], "@amina")
            # Treeview returns numeric-looking values as ints.
            self.assertEqual(str(paid[2]), "777010")
            self.assertEqual(paid[3], "مدفوع 💰")
            self.assertEqual(paid[4], "5.00")
            self.assertEqual(paid[8], "نشط ✓")
            # Name empty + username null -> the ID shows, no crash.
            manual = app.revenue_tree.item(rows[1])["values"]
            self.assertEqual(str(manual[0]), "777011")
            self.assertEqual(manual[1], "بدون يوزر")
            self.assertEqual(manual[3], "منحة يدوية")
            self.assertEqual(manual[4], "0.00")
        finally:
            self._close(tmp, app)

    def test_revenue_details_shows_payments_for_selected_subscriber(self):
        tmp, app, fake = self._make_app()
        try:
            fake.revenue = _revenue_payload()
            app._load_revenue()
            self.assertIn("دوس على صف",
                          app.revenue_details_label.cget("text"))
            rows = app.revenue_tree.get_children()
            app.revenue_tree.selection_set(rows[0])
            app._on_revenue_selected()
            app.update_idletasks()
            self.assertIn("Amina",
                          app.revenue_details_label.cget("text"))
            pays = app.payments_tree.get_children()
            self.assertEqual(len(pays), 2)
            self.assertEqual(
                app.payments_tree.item(pays[0])["values"][2], "txaaa")
            self.assertEqual(
                app.payments_tree.item(pays[1])["values"][2], "txccc")
            # The manual subscriber has no payments.
            app.revenue_tree.selection_set(rows[1])
            app._on_revenue_selected()
            app.update_idletasks()
            self.assertIn("لا توجد مدفوعات",
                          app.revenue_details_label.cget("text"))
            self.assertEqual(len(app.payments_tree.get_children()), 0)
        finally:
            self._close(tmp, app)

    def test_revenue_error_shows_message_not_crash(self):
        tmp, app, fake = self._make_app()
        try:
            def sync_thread(fn, on_done):
                try:
                    on_done("ok", fn())
                except grant_gui.ApiError as e:
                    on_done("error", str(e))

            app.run_in_thread = sync_thread

            class _FailingClient(_FakeApiClient):
                def request(self, method, path, payload=None):
                    raise grant_gui.ApiError("الرمز غير صحيح")

            app.client = _FailingClient()
            app._load_revenue()
            text = app.revenue_text.get("1.0", "end")
            self.assertIn("❌", text)
            self.assertIn("الرمز غير صحيح", text)
        finally:
            self._close(tmp, app)

    def test_revenue_tab_bilingual(self):
        tmp, app, fake = self._make_app()
        try:
            fake.revenue = _revenue_payload()
            app._load_revenue()
            self.assertEqual(app.notebook.tab(3, "text"), "الإيرادات")
            self.assertIn("إجمالي الإيرادات",
                          app.revenue_text.get("1.0", "end"))
            app.set_lang("en")
            self.assertEqual(app.notebook.tab(3, "text"), "Revenue")
            self.assertIn("Total revenue",
                          app.revenue_text.get("1.0", "end"))
            self.assertEqual(app.revenue_tree.heading("source", "text"),
                             "Source")
            self.assertEqual(app.revenue_tree.heading("amount", "text"),
                             "Amount (USDT)")
            self.assertEqual(app.payments_tree.heading("tx", "text"),
                             "Transaction")
            app.set_lang("ar")
            self.assertEqual(app.notebook.tab(3, "text"), "الإيرادات")
        finally:
            self._close(tmp, app)


class MembersBanTests(unittest.TestCase):
    """The Members-tab ban panel: Ban / Kick / Unban buttons on the
    selected member + a duration picker (permanent, 1 hour, 1 day,
    1 week, 1 month, custom date/time). The owner and the bot itself
    can never be banned — their rows disable the buttons with a
    message. Network is faked; run_in_thread is made synchronous."""

    def _make_app(self):
        tmp = tempfile.TemporaryDirectory()
        os.environ["GRANT_TOOL_TOKEN_DIR"] = tmp.name
        app = grant_gui.GrantToolApp()
        fake = _FakeApiClient()
        app.client = fake
        app.run_in_thread = lambda fn, on_done: on_done("ok", fn())
        return tmp, app, fake

    def _close(self, tmp, app):
        try:
            app.destroy()
        finally:
            os.environ.pop("GRANT_TOOL_TOKEN_DIR", None)
            tmp.cleanup()

    def _add_row(self, app, name, tid):
        return app.members_tree.insert("", "end", values=(
            name, "@" + name, str(tid),
            "2026-11-26 05:00 (القاهرة)", "غير مشترك", "—", "—"))

    def _select(self, app, item):
        app.members_tree.selection_set(item)
        app._on_member_selected()
        app.update_idletasks()

    def _confirm_yes(self):
        orig_info = grant_gui.messagebox.showinfo
        orig_ask = grant_gui.messagebox.askyesno
        grant_gui.messagebox.showinfo = lambda *a, **k: None
        grant_gui.messagebox.askyesno = lambda *a, **k: True
        return orig_info, orig_ask

    def _restore(self, orig_info, orig_ask):
        grant_gui.messagebox.showinfo = orig_info
        grant_gui.messagebox.askyesno = orig_ask

    def test_ban_buttons_disabled_until_member_selected(self):
        tmp, app, _ = self._make_app()
        try:
            self.assertTrue(app.members_ban_btn.instate(["disabled"]))
            self.assertTrue(app.members_kick_btn.instate(["disabled"]))
            self.assertTrue(app.members_unban_btn.instate(["disabled"]))
            self.assertEqual(list(app.ban_duration.cget("values")),
                             ["نهائي", "ساعة", "يوم", "أسبوع", "شهر",
                              "مخصص…"])
            self.assertEqual(app.ban_duration.get(), "نهائي")
        finally:
            self._close(tmp, app)

    def test_selecting_owner_or_bot_disables_ban_buttons(self):
        tmp, app, _ = self._make_app()
        try:
            owner = self._add_row(app, "المالك", 1817814526)
            bot = self._add_row(app, "البوت", 9299590115)
            plain = self._add_row(app, "أحمد", 111)
            self._select(app, owner)
            self.assertTrue(app.members_ban_btn.instate(["disabled"]))
            self.assertTrue(app.members_kick_btn.instate(["disabled"]))
            self.assertTrue(app.members_unban_btn.instate(["disabled"]))
            self.assertIn("لا يمكن حظر",
                          app.ban_protected_w.cget("text"))
            self._select(app, bot)
            self.assertTrue(app.members_ban_btn.instate(["disabled"]))
            self.assertIn("لا يمكن حظر",
                          app.ban_protected_w.cget("text"))
            # A normal member: buttons enabled, no message.
            self._select(app, plain)
            self.assertFalse(app.members_ban_btn.instate(["disabled"]))
            self.assertEqual(app.ban_protected_w.cget("text"), "")
        finally:
            self._close(tmp, app)

    def test_ban_permanent_sends_ban_with_no_until_date(self):
        tmp, app, fake = self._make_app()
        orig_info, orig_ask = self._confirm_yes()
        try:
            item = self._add_row(app, "أحمد", 111)
            self._select(app, item)
            app._members_ban()
            self.assertIn(
                ("POST", "/internal/member-ban",
                 {"telegram_id": "111", "action": "ban"}),
                fake.calls)
            self.assertIn(("GET", "/internal/members", None), fake.calls)
        finally:
            self._restore(orig_info, orig_ask)
            self._close(tmp, app)

    def test_ban_one_day_sends_until_date(self):
        tmp, app, fake = self._make_app()
        orig_info, orig_ask = self._confirm_yes()
        try:
            item = self._add_row(app, "أحمد", 111)
            self._select(app, item)
            app.ban_duration.current(2)  # "يوم"
            app._ban_duration_picked()
            before = int(time.time())
            app._members_ban()
            after = int(time.time())
            ban = [c for c in fake.calls
                   if c[0] == "POST" and c[1] == "/internal/member-ban"]
            self.assertEqual(len(ban), 1)
            until = ban[0][2]["until_date"]
            self.assertTrue(before + 86400 <= until <= after + 86400)
        finally:
            self._restore(orig_info, orig_ask)
            self._close(tmp, app)

    def test_kick_and_unban_send_right_actions(self):
        tmp, app, fake = self._make_app()
        orig_info, orig_ask = self._confirm_yes()
        try:
            item = self._add_row(app, "أحمد", 111)
            # The kick reloads the list from the fake, so the fake must
            # carry the member or the row (and the selection) vanish.
            fake.members = {"ok": True, "members": [_member_dict(111)],
                            "count": 1}
            self._select(app, item)
            app._members_kick()
            # Re-select the reloaded row, as a real user would.
            rows = app.members_tree.get_children()
            self.assertEqual(len(rows), 1)
            self._select(app, rows[0])
            app._members_unban()
            self.assertIn(
                ("POST", "/internal/member-ban",
                 {"telegram_id": "111", "action": "kick"}),
                fake.calls)
            self.assertIn(
                ("POST", "/internal/member-ban",
                 {"telegram_id": "111", "action": "unban"}),
                fake.calls)
        finally:
            self._restore(orig_info, orig_ask)
            self._close(tmp, app)

    def test_custom_date_parses_and_bad_custom_warns(self):
        tmp, app, fake = self._make_app()
        orig_info, orig_ask = self._confirm_yes()
        orig_warn = grant_gui.messagebox.showwarning
        warned = []
        grant_gui.messagebox.showwarning = lambda *a, **k: warned.append(a)
        try:
            item = self._add_row(app, "أحمد", 111)
            self._select(app, item)
            app.ban_duration.current(5)  # "مخصص…"
            app._ban_duration_picked()
            future = datetime.datetime.now() + datetime.timedelta(
                days=30)
            future = future.replace(second=0, microsecond=0)
            app.ban_custom_entry.insert(
                0, future.strftime("%Y-%m-%d %H:%M"))
            app._members_ban()
            ban = [c for c in fake.calls
                   if c[0] == "POST" and c[1] == "/internal/member-ban"]
            self.assertEqual(len(ban), 1)
            self.assertEqual(ban[0][2]["until_date"],
                             int(future.timestamp()))
            # Garbage, past, and over-366-days dates warn and send
            # nothing.
            for bad in ("not-a-date", "2020-01-01 10:00",
                        "2999-01-01 10:00"):
                app.ban_custom_entry.delete(0, "end")
                app.ban_custom_entry.insert(0, bad)
                calls_before = len(fake.calls)
                app._members_ban()
                self.assertEqual(len(fake.calls), calls_before, bad)
            self.assertEqual(len(warned), 3)
        finally:
            grant_gui.messagebox.showwarning = orig_warn
            self._restore(orig_info, orig_ask)
            self._close(tmp, app)

    def test_ban_panel_bilingual(self):
        tmp, app, _ = self._make_app()
        try:
            self.assertEqual(app.ban_panel.cget("text"), "حظر / طرد")
            self.assertEqual(app.members_ban_btn.cget("text"), "⛔ حظر")
            self.assertEqual(app.members_kick_btn.cget("text"), "👢 طرد")
            self.assertEqual(app.members_unban_btn.cget("text"),
                             "✅ فك الحظر")
            self.assertEqual(app.ban_duration_label_w.cget("text"),
                             "المدة:")
            app.set_lang("en")
            self.assertEqual(app.ban_panel.cget("text"), "Ban / Kick")
            self.assertEqual(app.members_ban_btn.cget("text"), "⛔ Ban")
            self.assertEqual(app.members_kick_btn.cget("text"), "👢 Kick")
            self.assertEqual(app.members_unban_btn.cget("text"),
                             "✅ Unban")
            self.assertEqual(list(app.ban_duration.cget("values")),
                             ["Permanent", "1 hour", "1 day", "1 week",
                              "1 month", "Custom…"])
            app.set_lang("ar")
            self.assertEqual(app.ban_panel.cget("text"), "حظر / طرد")
        finally:
            self._close(tmp, app)


if __name__ == "__main__":
    unittest.main(verbosity=2)
