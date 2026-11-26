#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Telecom Service — grant tool for the courses special course.

A small Windows program (TelecomServiceGrantTool.exe) for Khaled, the
owner of "دورات الأمن السيبراني 🛡️". From it he can, without touching
any server files:
  * open the special course for any Telegram user (30 days, no
    payment, no admin) — tab "فتح الدورة / Grant"
  * see EVERY known member in one screen (join date, subscription,
    title); click a row and the title panel next to the ID lets him
    pick a preset title ("عضو مميز" / "عضو نشط" / "عضو ذهبي" /
    "خبير") or type a custom one, then grant or remove it — tab
    "الأعضاء / Members"
  * see subscriber statistics — tab "إحصائيات / Stats"
  * see revenue (USDT totals + every payer + payment history) —
    tab "الإيرادات / Revenue"
  * ban / kick / unban a member from the group, with a duration
    picker (permanent, 1 hour, 1 day, 1 week, 1 month, custom) —
    in the "الأعضاء / Members" tab; the owner and the bot itself
    can never be banned
  * see eSIM stock and add new codes — tab "شرائح eSIM / eSIM"
  * see whether the bot, the API, the payment watcher and the vault
    bot are up — tab "حالة البوت / Status"

BILINGUAL (Arabic + English): every user-facing string lives in the
STRINGS table below (ar/en). The toggle in the header switches the
whole interface; Arabic is the default. The brand "Telecom Service"
and "@Telecom_Service" stay in Latin script in both languages, and
the "⭐ عضو مميز" title stays exactly as is in both languages.
Dates/times are shown with a Cairo label in both languages.

Security (highest level requested by Khaled):
  * The tool token is NEVER baked into the program. On first run
    Khaled pastes it once; it is stored encrypted with Windows DPAPI
    (CryptProtectData, current-user scope — only his Windows account
    can decrypt it) in %APPDATA%\\TelecomService\\GrantTool\\token.dat.
    The token value never appears in the binary, never in a log, and
    the program only ever shows its fingerprint (first 8 hex chars
    of its SHA-256).
  * All traffic is HTTPS to one pinned host only
    (https://cybercourses.pythonanywhere.com), with certificate
    validation and a 10-second timeout. No HTTP fallback.
  * The server stores only the token's SHA-256 hash and checks it
    with hmac.compare_digest; every call is rate-limited and written
    to the server audit log with the token fingerprint.
  * eSIM codes are secret: the code field masks input, codes are
    never shown back, and the screen warns never to share it.

Build (Windows): PyInstaller onefile, see build.bat and
.github/workflows/build-grant-exe.yml. The binary is NOT code-signed
(signing needs a paid certificate) — Windows SmartScreen may warn on
first run; that is expected.

Stdlib only: tkinter + urllib + ctypes (DPAPI). No network call is
made until Khaled clicks a button.
"""

import hashlib
import json
import os
import queue as queue_mod
import ssl
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from tkinter import messagebox, ttk

# ------------------------------------------------------- strings (ar/en)
# Every user-facing string, both languages. No hardcoded UI text
# anywhere else in this file — render with t(key).
STRINGS = {
    "app_title": {
        "ar": "Telecom Service — أداة فتح الدورة الخاصة",
        "en": "Telecom Service — Special Course Grant Tool"},
    "project": {
        "ar": "دورات الأمن السيبراني 🛡️",
        "en": "Cybersecurity Courses 🛡️"},
    "footer": {
        "ar": "© 2026 Telecom Service — جميع الحقوق محفوظة",
        "en": "© 2026 Telecom Service — All rights reserved"},
    "token_frame": {"ar": "رمز الأداة", "en": "Tool token"},
    "token_label": {"ar": "الرمز:", "en": "Token:"},
    "token_saved": {
        "ar": "✓ الرمز محفوظ (البصمة: {fp})",
        "en": "✓ Token saved (fingerprint: {fp})"},
    "token_missing": {
        "ar": "⚠ أدخل رمز الأداة أول مرة — يُحفظ مشفرًا على جهازك",
        "en": "⚠ Enter the tool token first — it is stored encrypted on your PC"},
    "save_token": {"ar": "حفظ الرمز", "en": "Save token"},
    "clear_token": {"ar": "مسح الرمز", "en": "Clear token"},
    "token_empty": {"ar": "اكتب الرمز أولاً", "en": "Enter the token first"},
    "token_save_ok": {"ar": "تم حفظ الرمز مشفرًا على جهازك ✓",
                      "en": "Token saved encrypted on your PC ✓"},
    "token_save_fail": {"ar": "تعذر حفظ الرمز: {e}",
                        "en": "Could not save the token: {e}"},
    "token_clear_confirm": {
        "ar": "مسح الرمز المحفوظ من الجهاز؟",
        "en": "Clear the saved token from this PC?"},
    "warn_title": {"ar": "تنبيه", "en": "Warning"},
    "error_title": {"ar": "خطأ", "en": "Error"},
    "done_title": {"ar": "تم", "en": "Done"},
    "confirm_title": {"ar": "تأكيد", "en": "Confirm"},
    "tab_grant": {"ar": "فتح الدورة", "en": "Grant course"},
    "tab_members": {"ar": "الأعضاء", "en": "Members"},
    "tab_stats": {"ar": "إحصائيات", "en": "Statistics"},
    "tab_revenue": {"ar": "الإيرادات", "en": "Revenue"},
    "tab_esim": {"ar": "شرائح eSIM", "en": "eSIM"},
    "tab_status": {"ar": "حالة البوت", "en": "Bot status"},
    "grant_id_label": {"ar": "رقم الآيدي (Telegram ID):",
                       "en": "Telegram user ID:"},
    "grant_days_label": {"ar": "عدد الأيام:", "en": "Days:"},
    "grant_reason_label": {"ar": "سبب (اختياري):", "en": "Reason (optional):"},
    "grant_btn": {"ar": "✅ افتح الدورة", "en": "✅ Grant course"},
    "revoke_btn": {"ar": "⛔ إلغاء الفتح", "en": "⛔ Revoke course"},
    "status_btn": {"ar": "🔍 الحالة", "en": "🔍 Check status"},
    "grant_hint": {
        "ar": "كيف تجيب رقم الآيدي؟ الشخص يبعت /start للبوت مرة واحدة، "
              "أو فوروارد أي رسالة منه، أو من @userinfobot. اليوزر "
              "(@...) لوحده لا يكفي.",
        "en": "How to get the numeric ID? The person sends /start to "
              "the bot once, or forward any message from them, or use "
              "@userinfobot. A @username alone is not enough."},
    "days_not_number": {"ar": "عدد الأيام لازم يكون رقم.",
                        "en": "Days must be a number."},
    "working_grant": {"ar": "جارٍ فتح الدورة…",
                      "en": "Granting the course…"},
    "granted_app": {
        "ar": "✅ تم فتح الدورة في التطبيق للمستخدم {uid} لمدة {days} "
              "يوم (حتى {until}).\nالبوت: جارٍ المزامنة (حوالي دقيقة)…",
        "en": "✅ Course opened in the app for user {uid} for {days} "
              "days (until {until}).\nBot: syncing (about a minute)…"},
    "sync_ok": {"ar": "\n✅ البوت: تم الفتح ✓",
                "en": "\n✅ Bot: granted ✓"},
    "sync_failed": {"ar": "\n❌ البوت: فشل — {e}",
                    "en": "\n❌ Bot: failed — {e}"},
    "sync_timeout": {
        "ar": "\n⏳ البوت: لسه بيتزامن — تحقق من تبويب «الأعضاء» بعد دقيقة.",
        "en": "\n⏳ Bot: still syncing — check the Members tab in a minute."},
    "revoke_confirm": {
        "ar": "إلغاء الدورة الخاصة للمستخدم {uid}؟\n(لو كان اشتراكًا "
              "مدفوعًا سيُلغى أيضًا وسيُسجَّل ذلك في سجل التدقيق)",
        "en": "Revoke the special course for user {uid}?\n(If it was a "
              "paid subscription it will be revoked too, and recorded "
              "in the audit log)"},
    "working_revoke": {"ar": "جارٍ إلغاء الدورة…",
                       "en": "Revoking the course…"},
    "revoked_app": {
        "ar": "✅ تم الإلغاء في التطبيق{paid}.\nالبوت: جارٍ المزامنة "
              "(حوالي دقيقة)…",
        "en": "✅ Revoked in the app{paid}.\nBot: syncing (about a "
              "minute)…"},
    "revoked_paid_suffix": {"ar": " (كان اشتراكًا مدفوعًا)",
                            "en": " (it was a paid subscription)"},
    "status_line": {
        "ar": "المستخدم {uid}\nالتطبيق: {app} (حتى {until})\nالبوت: {bot}",
        "en": "User {uid}\nApp: {app} (until {until})\nBot: {bot}"},
    "sub_yes": {"ar": "مشترك ✓", "en": "Subscribed ✓"},
    "sub_no": {"ar": "غير مشترك", "en": "Not subscribed"},
    "bot_synced": {"ar": "متزامن ✓", "en": "Synced ✓"},
    "bot_syncing": {"ar": "جارٍ المزامنة…", "en": "Syncing…"},
    "bot_unknown": {"ar": "غير معروف", "en": "Unknown"},
    "members_refresh": {"ar": "🔄 تحديث القائمة", "en": "🔄 Refresh list"},
    "members_count": {"ar": "عدد الأعضاء المعروفين: {n}",
                      "en": "Known members: {n}"},
    "col_name": {"ar": "الاسم", "en": "Name"},
    "col_username": {"ar": "اليوزر", "en": "Username"},
    "col_id": {"ar": "رقم الآيدي", "en": "Telegram ID"},
    "col_joined": {"ar": "تاريخ الدخول", "en": "Joined"},
    "col_sub": {"ar": "الاشتراك", "en": "Subscription"},
    "col_expires": {"ar": "ينتهي", "en": "Expires"},
    "col_title": {"ar": "اللقب", "en": "Title"},
    "no_username": {"ar": "بدون يوزر", "en": "No username"},
    "dash": {"ar": "—", "en": "—"},
    "members_grant_btn": {"ar": "✅ افتح له الدورة",
                          "en": "✅ Grant course"},
    "members_revoke_btn": {"ar": "⛔ إلغاء الدورة",
                           "en": "⛔ Revoke course"},
    "members_title_grant_btn": {"ar": "⭐ امنح اللقب",
                                "en": "⭐ Grant title"},
    "members_title_remove_btn": {"ar": "🚫 اسحب اللقب",
                                 "en": "🚫 Remove title"},
    "ban_panel": {"ar": "حظر / طرد", "en": "Ban / Kick"},
    "members_ban_btn": {"ar": "⛔ حظر", "en": "⛔ Ban"},
    "members_kick_btn": {"ar": "👢 طرد", "en": "👢 Kick"},
    "members_unban_btn": {"ar": "✅ فك الحظر", "en": "✅ Unban"},
    "ban_duration_label": {"ar": "المدة:", "en": "Duration:"},
    "ban_perm": {"ar": "نهائي", "en": "Permanent"},
    "ban_1h": {"ar": "ساعة", "en": "1 hour"},
    "ban_1d": {"ar": "يوم", "en": "1 day"},
    "ban_1w": {"ar": "أسبوع", "en": "1 week"},
    "ban_1m": {"ar": "شهر", "en": "1 month"},
    "ban_custom": {"ar": "مخصص…", "en": "Custom…"},
    "ban_custom_label": {"ar": "التاريخ والوقت (YYYY-MM-DD HH:MM):",
                         "en": "Date and time (YYYY-MM-DD HH:MM):"},
    "ban_custom_bad": {
        "ar": "التاريخ غير صحيح — الصيغة YYYY-MM-DD HH:MM ولازم يكون "
              "في المستقبل وبحد أقصى 366 يومًا",
        "en": "Bad date — use YYYY-MM-DD HH:MM, in the future and at "
              "most 366 days away"},
    "ban_confirm": {
        "ar": "حظر المستخدم {uid} ({name}) {duration}؟",
        "en": "Ban user {uid} ({name}) {duration}?"},
    "kick_confirm": {
        "ar": "طرد المستخدم {uid} ({name}) من الجروب؟ (يقدر يرجع تاني)",
        "en": "Kick user {uid} ({name}) from the group? (They can rejoin)"},
    "unban_confirm": {
        "ar": "فك الحظر عن المستخدم {uid} ({name})؟",
        "en": "Unban user {uid} ({name})?"},
    "ban_duration_perm": {"ar": "نهائي", "en": "permanently"},
    "ban_duration_until": {"ar": "حتى {until}", "en": "until {until}"},
    "ban_protected": {
        "ar": "لا يمكن حظر المالك أو البوت نفسه — الأزرار معطلة",
        "en": "The owner and the bot itself cannot be banned — "
              "buttons disabled"},
    "title_panel": {"ar": "اللقب", "en": "Title"},
    "title_selected_none": {
        "ar": "دوس على صف عضو في القائمة عشان تختاره",
        "en": "Click a member row in the list to select them"},
    "title_selected_member": {"ar": "العضو: {name} — الآيدي: {uid}",
                              "en": "Member: {name} — ID: {uid}"},
    "title_current_label": {"ar": "اللقب الحالي:",
                            "en": "Current title:"},
    "title_no_title": {"ar": "بدون لقب", "en": "No title"},
    "title_pick_label": {"ar": "اختر لقبًا:", "en": "Pick a title:"},
    "title_custom_label": {"ar": "أو اكتب لقبًا:",
                           "en": "Or type a custom title:"},
    "title_hint": {
        "ar": "اللقب بحد أقصى 16 حرفًا وبدون إيموجي — تليجرام يرفض "
              "الإيموجي في الألقاب.",
        "en": "Titles are at most 16 characters and cannot contain "
              "emoji — Telegram rejects emoji in titles."},
    "title_empty": {"ar": "اختر لقبًا من القائمة أو اكتبه أولاً",
                    "en": "Pick a title from the list or type one first"},
    "title_too_long": {"ar": "اللقب طويل — الحد الأقصى 16 حرفًا",
                       "en": "Title too long — maximum 16 characters"},
    "members_note": {
        "ar": "ملاحظة: تليجرام لا يسمح للبوت بسرد كل أعضاء الجروب، "
              "فالقائمة تعرض الأعضاء الذين سجّل البوت دخولهم (من الآن "
              "فصاعدًا) بالإضافة للمشتركين. من دخل قبل بدء السجل يظهر "
              "عندما يتفاعل مع البوت أو عندما تمنحه شيئًا من هنا.",
        "en": "Note: Telegram does not let a bot list all group "
              "members, so this shows members whose joins the bot "
              "recorded (from now on) plus subscribers. People who "
              "joined before the log existed appear once the bot sees "
              "them interact, or once you grant them something here."},
    "select_first": {"ar": "اختر عضوًا من القائمة أولاً",
                     "en": "Select a member from the list first"},
    "action_done": {
        "ar": "تم تنفيذ الطلب — المزامنة مع البوت تأخذ حوالي دقيقة.",
        "en": "Request done — bot sync takes about a minute."},
    "members_revoke_confirm": {
        "ar": "إلغاء الدورة الخاصة للمستخدم {uid}؟",
        "en": "Revoke the special course for user {uid}?"},
    "members_title_remove_confirm": {
        "ar": "سحب لقب «{title}» من المستخدم {uid}؟",
        "en": "Remove the «{title}» title from user {uid}?"},
    "stats_refresh": {"ar": "🔄 تحديث", "en": "🔄 Refresh"},
    "stats_active": {"ar": "المشتركون النشطون: {n}",
                     "en": "Active subscribers: {n}"},
    "stats_paid": {"ar": "منهم مدفوع: {n}", "en": "Paid: {n}"},
    "stats_manual": {"ar": "منهم منح يدوية: {n}",
                     "en": "Manual grants: {n}"},
    "stats_unknown": {"ar": "مصدر غير معروف: {n}",
                      "en": "Unknown source: {n}"},
    "stats_expired": {"ar": "منتهي: {n}", "en": "Expired: {n}"},
    "stats_total": {"ar": "إجمالي المعروفين: {n}",
                    "en": "Total known: {n}"},
    "revenue_refresh": {"ar": "🔄 تحديث الإيرادات",
                        "en": "🔄 Refresh revenue"},
    "revenue_total": {"ar": "إجمالي الإيرادات: {n} USDT",
                      "en": "Total revenue: {n} USDT"},
    "revenue_payments_count": {"ar": "عدد المدفوعات: {n}",
                               "en": "Payments: {n}"},
    "revenue_paid_users": {"ar": "عدد الدافعين: {n}",
                           "en": "Payers: {n}"},
    "revenue_active_paid": {"ar": "مدفوع نشط: {n}",
                            "en": "Active paid: {n}"},
    "revenue_active_manual": {"ar": "يدوي نشط: {n}",
                              "en": "Active manual: {n}"},
    "revenue_expired_paid": {"ar": "مدفوع منتهي: {n}",
                             "en": "Expired paid: {n}"},
    "revenue_expired_manual": {"ar": "يدوي منتهي: {n}",
                               "en": "Expired manual: {n}"},
    "revenue_subscribers_header": {"ar": "المشتركون:",
                                   "en": "Subscribers:"},
    "revenue_details_header": {"ar": "مدفوعات المشترك:",
                               "en": "Subscriber payments:"},
    "revenue_details_for": {"ar": "مدفوعات: {name} ({uid})",
                            "en": "Payments: {name} ({uid})"},
    "revenue_no_payments": {"ar": "لا توجد مدفوعات مسجلة لهذا المشترك",
                            "en": "No payments recorded for this subscriber"},
    "revenue_select_subscriber": {
        "ar": "دوس على صف مشترك في القائمة عشان تشوف مدفوعاته",
        "en": "Click a subscriber row in the list to see their payments"},
    "col_rev_name": {"ar": "الاسم", "en": "Name"},
    "col_rev_username": {"ar": "اليوزر", "en": "Username"},
    "col_rev_id": {"ar": "رقم الآيدي", "en": "Telegram ID"},
    "col_rev_source": {"ar": "المصدر", "en": "Source"},
    "col_rev_amount": {"ar": "المبلغ (USDT)", "en": "Amount (USDT)"},
    "col_rev_paid_at": {"ar": "تاريخ الدفع", "en": "Paid at"},
    "col_rev_expires": {"ar": "ينتهي", "en": "Expires"},
    "col_rev_days": {"ar": "أيام متبقية", "en": "Days left"},
    "col_rev_active": {"ar": "الحالة", "en": "Status"},
    "col_pay_date": {"ar": "التاريخ", "en": "Date"},
    "col_pay_amount": {"ar": "المبلغ (USDT)", "en": "Amount (USDT)"},
    "col_pay_tx": {"ar": "رقم المعاملة", "en": "Transaction"},
    "col_pay_network": {"ar": "الشبكة", "en": "Network"},
    "src_paid": {"ar": "مدفوع 💰", "en": "Paid 💰"},
    "src_manual": {"ar": "منحة يدوية", "en": "Manual grant"},
    "src_unknown": {"ar": "غير معروف", "en": "Unknown"},
    "rev_active_yes": {"ar": "نشط ✓", "en": "Active ✓"},
    "rev_active_no": {"ar": "منتهي", "en": "Expired"},
    "stats_esim_header": {"ar": "شرائح eSIM:", "en": "eSIM stock:"},
    "stats_esim_line": {
        "ar": "  {country}: متاح {avail} من {total} — {price} {data}",
        "en": "  {country}: {avail} of {total} available — {price} {data}"},
    "price_none": {"ar": "بدون سعر", "en": "No price"},
    "price_dollars": {"ar": "${n}", "en": "${n}"},
    "data_gb": {"ar": "{n} جيجا", "en": "{n} GB"},
    "esim_warn": {
        "ar": "⚠️ الأكواد سرية — لا تشارك الشاشة ولا ترسل الكود لأحد أبدًا.",
        "en": "⚠️ Codes are secret — never share your screen or send a code to anyone."},
    "esim_refresh": {"ar": "🔄 تحديث المخزون", "en": "🔄 Refresh stock"},
    "col_country": {"ar": "الدولة", "en": "Country"},
    "col_available": {"ar": "متاح", "en": "Available"},
    "col_total": {"ar": "الإجمالي", "en": "Total"},
    "col_price": {"ar": "السعر", "en": "Price"},
    "col_data": {"ar": "البيانات", "en": "Data"},
    "esim_add_frame": {"ar": "إضافة كود جديد", "en": "Add a new code"},
    "esim_country_label": {"ar": "الدولة:", "en": "Country:"},
    "esim_code_label": {"ar": "الكود:", "en": "Code:"},
    "esim_price_label": {"ar": "السعر بالدولار (10–99):",
                         "en": "Price in dollars (10–99):"},
    "esim_data_label": {"ar": "البيانات (جيجا):", "en": "Data (GB):"},
    "esim_add_btn": {"ar": "➕ إضافة الكود", "en": "➕ Add code"},
    "esim_code_empty": {"ar": "اكتب الكود أولاً",
                        "en": "Enter the code first"},
    "esim_price_nan": {"ar": "السعر لازم يكون رقمًا",
                       "en": "Price must be a number"},
    "esim_data_nan": {"ar": "البيانات لازم تكون رقمًا",
                      "en": "Data must be a number"},
    "esim_adding": {"ar": "جارٍ إضافة الكود…", "en": "Adding the code…"},
    "esim_added_queued": {
        "ar": "✅ تم إرسال الكود ({masked}) — جارٍ إضافته للمخزون "
              "(حوالي دقيقة)…",
        "en": "✅ Code sent ({masked}) — adding to stock (about a "
              "minute)…"},
    "esim_added_ok": {"ar": "✅ تمت إضافة الكود للمخزون ✓",
                      "en": "✅ Code added to stock ✓"},
    "esim_added_fail": {"ar": "❌ فشلت الإضافة — {e}",
                        "en": "❌ Add failed — {e}"},
    "esim_added_timeout": {
        "ar": "⏳ لسه بيتضاف — حدّث المخزون بعد دقيقة.",
        "en": "⏳ Still adding — refresh the stock in a minute."},
    "status_refresh": {"ar": "🔄 تحديث", "en": "🔄 Refresh"},
    "status_hosted_up": {"ar": "السيرفر المستضاف (الموقع): يعمل ✓",
                         "en": "Hosted server (website): up ✓"},
    "service_bot": {"ar": "بوت الدورات", "en": "Courses bot"},
    "service_api": {"ar": "سيرفر التطبيق", "en": "App server"},
    "service_watcher": {"ar": "مراقب الدفع", "en": "Payment watcher"},
    "service_vault": {"ar": "بوت خدماتي", "en": "Khadamati bot"},
    "state_up": {"ar": "يعمل ✓", "en": "Up ✓"},
    "state_down": {"ar": "متوقف ✗", "en": "Down ✗"},
    "state_error": {"ar": "خطأ ✗", "en": "Error ✗"},
    "state_unknown": {"ar": "غير معروف ؟", "en": "Unknown ?"},
    "last_check": {"ar": "آخر فحص: {t}", "en": "Last check: {t}"},
    "need_token": {"ar": "أدخل رمز الأداة أولاً (من الأعلى)",
                   "en": "Enter the tool token first (at the top)"},
    "no_network": {"ar": "تعذر الوصول للسيرفر — تحقق من النت ({e})",
                   "en": "Could not reach the server — check your internet ({e})"},
    "unexpected_error": {"ar": "خطأ غير متوقع: {e}",
                         "en": "Unexpected error: {e}"},
    "sub_paid": {"ar": "مشترك", "en": "Subscribed"},
    "sub_manual": {"ar": "منحة يدوية", "en": "Manual grant"},
    "sub_none": {"ar": "غير مشترك", "en": "Not subscribed"},
    "cairo_suffix": {"ar": " (القاهرة)", "en": " (Cairo)"},
}

ERR_STRINGS = {
    "bad_telegram_id": {
        "ar": "رقم الآيدي غير صحيح — لازم رقم فقط",
        "en": "Invalid Telegram ID — digits only"},
    "bad_days": {"ar": "عدد الأيام لازم يكون من 1 إلى 365",
                 "en": "Days must be 1–365"},
    "bad_action": {"ar": "إجراء غير معروف", "en": "Unknown action"},
    "bad_country": {
        "ar": "الدولة لازم تكون مصر أو عمان أو السعودية",
        "en": "Country must be Egypt, Oman or Saudi Arabia"},
    "bad_code": {"ar": "الكود غير صحيح", "en": "Invalid code"},
    "bad_price": {
        "ar": "السعر لازم يكون مبلغ صحيح بالدولار من 10 إلى 99",
        "en": "Price must be a whole-dollar amount from $10 to $99"},
    "bad_data_gb": {"ar": "حجم البيانات غير صحيح",
                    "en": "Invalid data amount"},
    "bad_until_date": {
        "ar": "تاريخ انتهاء الحظر غير صحيح — لازم يكون في المستقبل "
              "وبحد أقصى 366 يومًا",
        "en": "Bad ban end date — must be in the future and at most "
              "366 days away"},
    "forbidden": {"ar": "ممنوع — المالك والبوت لا يمكن حظرهما",
                  "en": "Forbidden — the owner and the bot cannot be banned"},
    "rate_limited": {"ar": "طلبات كثيرة — انتظر دقيقة وحاول مجددًا",
                     "en": "Too many requests — wait a minute and retry"},
    "not_found": {"ar": "غير موجود", "en": "Not found"},
}

HTTP_ERR_STRINGS = {
    401: {"ar": "الرمز غير صحيح — أعد إدخال رمز الأداة",
          "en": "Wrong token — re-enter the tool token"},
    429: {"ar": "طلبات كثيرة — انتظر دقيقة وحاول مجددًا",
          "en": "Too many requests — wait a minute and retry"},
    503: {"ar": "السيرفر لم يجهز الرمز بعد — أخبر ميوز",
          "en": "Server token not set up yet — tell Muse"},
}

APP_TITLE = "Telecom Service — أداة فتح الدورة الخاصة"
BRAND_NAME = "Telecom Service"
BRAND_HANDLE = "@Telecom_Service"
FOOTER_KEY = "footer"
HOST = "https://cybercourses.pythonanywhere.com"
TIMEOUT = 10  # seconds, every request
TITLE_TEXT = "عضو مميز"          # the title actually set on Telegram
TITLE_LABEL = "⭐ عضو مميز"       # feature label (star is display-only:
                                 # Telegram rejects emoji in titles)
# Preset titles Khaled can grant from the Members tab (NO emoji —
# Telegram rejects emoji in custom titles). The dropdown defaults
# to the first one; a custom title typed in the panel wins over
# the preset. Telegram caps custom titles at 16 characters.
PRESET_TITLES = ["عضو مميز", "عضو نشط", "عضو ذهبي", "خبير"]
TITLE_MAX_LEN = 16
# The owner and the bot itself can never be banned/kicked/unbanned
# (the server refuses them with 403; the GUI disables the buttons).
OWNER_TELEGRAM_ID = "1817814526"
BOT_TELEGRAM_ID = "9299590115"
# Ban durations for the Members-tab picker: (string key, seconds).
# None = permanent; "custom" = the date/time field next to it.
BAN_DURATIONS = [("ban_perm", None), ("ban_1h", 3600), ("ban_1d", 86400),
                 ("ban_1w", 604800), ("ban_1m", 2592000),
                 ("ban_custom", "custom")]
BAN_MAX_SECONDS = 366 * 86400  # Telegram timed bans: at most 366 days
COUNTRIES = [("مصر", "Egypt"), ("عمان", "Oman"),
             ("السعودية", "Saudi Arabia")]
COUNTRIES_EN = {"Egypt": "Egypt", "Oman": "Oman",
                "Saudi Arabia": "Saudi Arabia"}
COUNTRIES_AR = {"Egypt": "مصر", "Oman": "عمان",
                "Saudi Arabia": "السعودية"}


class ApiError(Exception):
    """A failed API call, with a message safe to show."""


# ------------------------------------------------------------ token store
def _token_dir():
    """Where the encrypted token lives. Overridable for tests via
    GRANT_TOOL_TOKEN_DIR."""
    override = os.environ.get("GRANT_TOOL_TOKEN_DIR")
    if override:
        return override
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "TelecomService", "GrantTool")
    return os.path.join(os.path.expanduser("~"), ".config",
                        "telecom-service-grant-tool")


def _dpapi_protect(data: bytes) -> bytes:
    """Encrypt with Windows DPAPI (current user). Raises on non-Windows."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    blob_in = DATA_BLOB(len(data), ctypes.cast(
        ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, 0x01,
            ctypes.byref(blob_out)):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    """Decrypt with Windows DPAPI (current user). Raises on non-Windows."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.windll.crypt32
    blob_in = DATA_BLOB(len(data), ctypes.cast(
        ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0x01,
            ctypes.byref(blob_out)):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


class TokenStore:
    """The tool token, encrypted at rest (DPAPI on Windows)."""

    def __init__(self):
        self.dir = _token_dir()
        self.path = os.path.join(self.dir, "token.dat")

    @staticmethod
    def fingerprint(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()[:8]

    def load(self):
        """The stored token, or None. Never raises."""
        try:
            with open(self.path, "rb") as f:
                blob = f.read()
            if sys.platform == "win32":
                return _dpapi_unprotect(blob).decode("utf-8")
            return blob.decode("utf-8")
        except Exception:
            return None

    def save(self, token):
        os.makedirs(self.dir, exist_ok=True)
        if sys.platform == "win32":
            blob = _dpapi_protect(token.encode("utf-8"))
        else:
            # Dev fallback only (Linux/macOS have no DPAPI): the file
            # is still only readable by the user (0600). On Windows
            # the token is always DPAPI-encrypted.
            blob = token.encode("utf-8")
        with open(self.path, "wb") as f:
            f.write(blob)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def clear(self):
        try:
            os.remove(self.path)
        except OSError:
            pass


# -------------------------------------------------------------- API client
class ApiClient:
    """HTTPS-only client for the hosted grant API (one pinned host)."""

    def __init__(self, token, lang="ar"):
        self.token = token
        self.lang = lang
        self.ctx = ssl.create_default_context()

    def _text(self, table, key, default):
        entry = table.get(key)
        if isinstance(entry, dict):
            return entry.get(self.lang) or entry.get("ar") or default
        return default

    def request(self, method, path, payload=None):
        if not path.startswith("/internal/") or ".." in path:
            raise ApiError(self._text(ERR_STRINGS, "bad_action",
                                     "Bad request"))
        url = HOST + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"X-Grant-Token": self.token}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT,
                                        context=self.ctx) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode("utf-8"))
                err = body.get("error") or "error"
            except Exception:
                err = "error"
            entry = HTTP_ERR_STRINGS.get(e.code)
            if entry:
                raise ApiError(entry.get(self.lang) or entry["ar"])
            raise ApiError(self._text(ERR_STRINGS, err,
                                     "Server error (%s)" % err))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ApiError(STRINGS["no_network"][self.lang].format(
                e=type(e).__name__))
        if isinstance(body, dict) and body.get("ok") is False:
            raise ApiError(self._text(ERR_STRINGS,
                                     body.get("error") or "error",
                                     "Error: %s" % body.get("error")))
        return body

# ------------------------------------------------------------------- GUI
class GrantToolApp(tk.Tk):
    def __init__(self, lang="ar"):
        super().__init__()
        self.lang = lang if lang in ("ar", "en") else "ar"
        self.store = TokenStore()
        self.token = self.store.load()
        self.client = ApiClient(self.token, self.lang) if self.token else None
        self.jobs = queue_mod.Queue()
        self._loaded = {"members": False, "stats": False, "revenue": False,
                        "esim": False, "status": False}
        self.title(self.t("app_title"))
        self.geometry("900x640")
        self._build_header()
        self._build_token_frame()
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=6)
        self._build_grant_tab()
        self._build_members_tab()
        self._build_stats_tab()
        self._build_revenue_tab()
        self._build_esim_tab()
        self._build_status_tab()
        self._build_footer()
        self._apply_language()
        self.after(100, self._drain_jobs)

    # ------------------------------------------------------------ i18n
    def t(self, key, **kw):
        entry = STRINGS.get(key)
        if isinstance(entry, dict):
            text = entry.get(self.lang) or entry.get("ar") or key
        else:
            text = key
        try:
            return text.format(**kw) if kw else text
        except (KeyError, IndexError):
            return text

    def set_lang(self, lang):
        if lang not in ("ar", "en") or lang == self.lang:
            return
        self.lang = lang
        if self.client:
            self.client.lang = lang
        self._apply_language()

    # ------------------------------------------------------------ layout
    def _build_header(self):
        head = ttk.Frame(self)
        head.pack(fill="x", padx=10, pady=(10, 0))
        self.brand_label = ttk.Label(head, text=BRAND_NAME,
                                     font=("Segoe UI", 16, "bold"))
        self.brand_label.pack(side="left")
        self.handle_label = ttk.Label(head, text="  " + BRAND_HANDLE,
                                      font=("Segoe UI", 11))
        self.handle_label.pack(side="left")
        # Language toggle — clearly visible, top right.
        lang_frame = ttk.Frame(head)
        lang_frame.pack(side="right")
        self.lang_ar_btn = ttk.Button(lang_frame, text="عربي",
                                      command=lambda: self.set_lang("ar"))
        self.lang_ar_btn.pack(side="left", padx=2)
        self.lang_en_btn = ttk.Button(lang_frame, text="English",
                                      command=lambda: self.set_lang("en"))
        self.lang_en_btn.pack(side="left", padx=2)
        self.project_label = ttk.Label(head, text="",
                                       font=("Segoe UI", 12))
        self.project_label.pack(side="right", padx=10)

    def _build_footer(self):
        self.footer_label = ttk.Label(self, text="", font=("Segoe UI", 9),
                                      foreground="gray")
        self.footer_label.pack(side="bottom", pady=(0, 8))

    def _build_token_frame(self):
        self.token_frame = ttk.LabelFrame(self, text="")
        self.token_frame.pack(fill="x", padx=10, pady=6)
        self.token_state = ttk.Label(self.token_frame, text="")
        self.token_state.pack(side="left", padx=6)
        self.token_label_w = ttk.Label(self.token_frame, text="")
        self.token_label_w.pack(side="left")
        self.token_entry = ttk.Entry(self.token_frame, width=32, show="•")
        self.token_entry.pack(side="left", padx=4)
        self.token_save_btn = ttk.Button(self.token_frame, text="",
                                         command=self._save_token)
        self.token_save_btn.pack(side="left", padx=4)
        self.token_clear_btn = ttk.Button(self.token_frame, text="",
                                          command=self._clear_token)
        self.token_clear_btn.pack(side="left")

    def _refresh_token_state(self):
        if self.token:
            self.token_state.config(
                text=self.t("token_saved",
                            fp=TokenStore.fingerprint(self.token)))
        else:
            self.token_state.config(text=self.t("token_missing"))

    def _save_token(self):
        token = self.token_entry.get().strip()
        if not token:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("token_empty"))
            return
        try:
            self.store.save(token)
        except Exception as e:
            messagebox.showerror(self.t("error_title"),
                                 self.t("token_save_fail", e=e))
            return
        self.token = token
        self.client = ApiClient(token, self.lang)
        self.token_entry.delete(0, "end")
        self._refresh_token_state()
        messagebox.showinfo(self.t("done_title"), self.t("token_save_ok"))

    def _clear_token(self):
        if messagebox.askyesno(self.t("confirm_title"),
                               self.t("token_clear_confirm")):
            self.store.clear()
            self.token = None
            self.client = None
            self._refresh_token_state()

    def _apply_language(self):
        """Re-render every label/button/tab in the new language.
        Entry contents and loaded tables are kept; loaded screens are
        re-fetched so their content is in the new language too."""
        self.title(self.t("app_title"))
        self.project_label.config(text=self.t("project"))
        self.footer_label.config(text=self.t("footer"))
        self.lang_ar_btn.config(state="disabled" if self.lang == "ar"
                                else "normal")
        self.lang_en_btn.config(state="disabled" if self.lang == "en"
                                else "normal")
        self.token_frame.config(text=self.t("token_frame"))
        self.token_label_w.config(text=self.t("token_label"))
        self.token_save_btn.config(text=self.t("save_token"))
        self.token_clear_btn.config(text=self.t("clear_token"))
        self._refresh_token_state()
        for i, key in enumerate(("tab_grant", "tab_members", "tab_stats",
                                 "tab_revenue", "tab_esim", "tab_status")):
            self.notebook.tab(i, text=self.t(key))
        # Grant tab
        self.grant_id_label.config(text=self.t("grant_id_label"))
        self.grant_days_label.config(text=self.t("grant_days_label"))
        self.grant_reason_label.config(text=self.t("grant_reason_label"))
        self.grant_btn_w.config(text=self.t("grant_btn"))
        self.revoke_btn_w.config(text=self.t("revoke_btn"))
        self.status_btn_w.config(text=self.t("status_btn"))
        self.grant_hint_w.config(text=self.t("grant_hint"))
        # Members tab
        self.members_refresh_btn.config(text=self.t("members_refresh"))
        for key, label in (("name", "col_name"), ("username", "col_username"),
                           ("id", "col_id"), ("joined", "col_joined"),
                           ("sub", "col_sub"), ("expires", "col_expires"),
                           ("title", "col_title")):
            self.members_tree.heading(key, text=self.t(label))
        self.members_grant_btn.config(text=self.t("members_grant_btn"))
        self.members_revoke_btn.config(text=self.t("members_revoke_btn"))
        self.members_title_grant_btn.config(
            text=self.t("members_title_grant_btn"))
        self.members_title_remove_btn.config(
            text=self.t("members_title_remove_btn"))
        self.members_note_w.config(text=self.t("members_note"))
        self._refresh_title_panel_texts()
        self._refresh_ban_panel_texts()
        # Stats / revenue / eSIM / status tabs
        self.stats_refresh_btn.config(text=self.t("stats_refresh"))
        self.revenue_refresh_btn.config(text=self.t("revenue_refresh"))
        for key, label in (("name", "col_rev_name"),
                           ("username", "col_rev_username"),
                           ("id", "col_rev_id"),
                           ("source", "col_rev_source"),
                           ("amount", "col_rev_amount"),
                           ("paid_at", "col_rev_paid_at"),
                           ("expires", "col_rev_expires"),
                           ("days", "col_rev_days"),
                           ("active", "col_rev_active")):
            self.revenue_tree.heading(key, text=self.t(label))
        self.revenue_subs_label.config(
            text=self.t("revenue_subscribers_header"))
        for key, label in (("date", "col_pay_date"),
                           ("amount", "col_pay_amount"),
                           ("tx", "col_pay_tx"),
                           ("network", "col_pay_network")):
            self.payments_tree.heading(key, text=self.t(label))
        self._refresh_revenue_details_label()
        self.esim_warn_w.config(text=self.t("esim_warn"))
        self.esim_refresh_btn.config(text=self.t("esim_refresh"))
        for key, label in (("country", "col_country"),
                           ("available", "col_available"),
                           ("total", "col_total"),
                           ("price", "col_price"),
                           ("data", "col_data")):
            self.esim_tree.heading(key, text=self.t(label))
        self.esim_add_frame.config(text=self.t("esim_add_frame"))
        self.esim_country_label.config(text=self.t("esim_country_label"))
        self.esim_code_label.config(text=self.t("esim_code_label"))
        self.esim_price_label.config(text=self.t("esim_price_label"))
        self.esim_data_label.config(text=self.t("esim_data_label"))
        self.esim_add_btn.config(text=self.t("esim_add_btn"))
        self.status_refresh_btn.config(text=self.t("status_refresh"))
        self._refresh_esim_countries()
        # Re-fetch loaded screens so their content follows the language.
        if self._loaded["members"]:
            self._load_members()
        if self._loaded["stats"]:
            self._load_stats()
        if self._loaded["revenue"]:
            self._load_revenue()
        if self._loaded["esim"]:
            self._load_esim()
        if self._loaded["status"]:
            self._load_status()

    # ------------------------------------------------------- worker jobs
    def _require_client(self):
        if not self.client:
            raise ApiError(self.t("need_token"))
        return self.client

    def run_in_thread(self, fn, on_done):
        """Run fn() in a thread; on_done(kind, value) runs on the GUI
        thread with kind "ok" or "error"."""
        def work():
            try:
                self.jobs.put((on_done, ("ok", fn())))
            except ApiError as e:
                self.jobs.put((on_done, ("error", str(e))))
            except Exception as e:
                self.jobs.put((on_done, ("error",
                                         self.t("unexpected_error", e=e))))

        threading.Thread(target=work, daemon=True).start()

    def _drain_jobs(self):
        try:
            while True:
                on_done, (kind, value) = self.jobs.get_nowait()
                on_done(kind, value)
        except queue_mod.Empty:
            pass
        self.after(100, self._drain_jobs)

    def poll_queue(self, queue_id, on_done, tries=18):
        """Poll /internal/queue-status until the VM puller applies the
        change (about once a minute), then call on_done."""
        def check():
            if tries <= 0:
                on_done("timeout", None)
                return
            try:
                item = self._require_client().request(
                    "GET", "/internal/queue-status?queue_id=" + queue_id)
                data = item.get("item") or {}
                if data.get("applied_at"):
                    on_done("ok" if data.get("applied") else "failed",
                            data)
                    return
            except ApiError:
                pass
            self.after(5000, lambda: self.poll_queue(queue_id, on_done,
                                                     tries - 1))

        check()

    # ------------------------------------------------------------ helpers
    def _fmt_ts(self, epoch):
        """Epoch -> 'YYYY-MM-DD HH:MM (Cairo)' in the active language.
        The PC's local time is Cairo time on Khaled's computer."""
        if not epoch:
            return self.t("dash")
        import datetime
        try:
            return datetime.datetime.fromtimestamp(
                float(epoch)).strftime("%Y-%m-%d %H:%M") + self.t("cairo_suffix")
        except (TypeError, ValueError):
            return self.t("dash")

    def _sub_label(self, source, active):
        if not active:
            return self.t("sub_none")
        return {"paid": self.t("sub_paid"),
                "manual_grant": self.t("sub_manual"),
                "unknown": self.t("sub_paid")}.get(source,
                                                   self.t("sub_paid"))

    def _country_name(self, key):
        if self.lang == "ar":
            return COUNTRIES_AR.get(key, key)
        return COUNTRIES_EN.get(key, key)

    # ------------------------------------------------------ grant tab
    def _build_grant_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_grant"))
        form = ttk.Frame(tab)
        form.pack(fill="x", padx=12, pady=12)
        self.grant_id_label = ttk.Label(form, text="")
        self.grant_id_label.grid(row=0, column=0, sticky="e", pady=4)
        self.grant_id = ttk.Entry(form, width=30)
        self.grant_id.grid(row=0, column=1, sticky="w", pady=4)
        self.grant_days_label = ttk.Label(form, text="")
        self.grant_days_label.grid(row=1, column=0, sticky="e", pady=4)
        self.grant_days = ttk.Entry(form, width=10)
        self.grant_days.insert(0, "30")
        self.grant_days.grid(row=1, column=1, sticky="w", pady=4)
        self.grant_reason_label = ttk.Label(form, text="")
        self.grant_reason_label.grid(row=2, column=0, sticky="e", pady=4)
        self.grant_reason = ttk.Entry(form, width=30)
        self.grant_reason.grid(row=2, column=1, sticky="w", pady=4)
        btns = ttk.Frame(tab)
        btns.pack(fill="x", padx=12, pady=4)
        self.grant_btn_w = ttk.Button(btns, text="",
                                      command=self._do_grant)
        self.grant_btn_w.pack(side="left", padx=4)
        self.revoke_btn_w = ttk.Button(btns, text="",
                                       command=self._do_revoke)
        self.revoke_btn_w.pack(side="left", padx=4)
        self.status_btn_w = ttk.Button(btns, text="",
                                       command=self._do_grant_status)
        self.status_btn_w.pack(side="left", padx=4)
        self.grant_hint_w = ttk.Label(tab, text="", wraplength=780,
                                      foreground="gray")
        self.grant_hint_w.pack(fill="x", padx=12, pady=6)
        self.grant_result = tk.Text(tab, height=12, wrap="word",
                                    font=("Segoe UI", 10))
        self.grant_result.pack(fill="both", expand=True, padx=12, pady=6)

    def _grant_show(self, text):
        self.grant_result.delete("1.0", "end")
        self.grant_result.insert("end", text)

    def _do_grant(self):
        uid = self.grant_id.get().strip()
        try:
            days = int(self.grant_days.get().strip() or "30")
        except ValueError:
            self._grant_show(self.t("days_not_number"))
            return
        reason = self.grant_reason.get().strip()
        self._grant_show(self.t("working_grant"))
        client = self._require_client()

        def work():
            return client.request("POST", "/internal/grant",
                                  {"telegram_id": uid, "days": days,
                                   "reason": reason})

        def done(kind, value):
            if kind != "ok":
                self._grant_show("❌ " + value)
                return
            until = self._fmt_ts(value.get("subscribed_until"))
            self._grant_show(self.t("granted_app", uid=uid, days=days,
                                   until=until))
            self.poll_queue(value["queue_id"], self._grant_sync_done)

        self.run_in_thread(work, done)

    def _grant_sync_done(self, kind, data):
        base = self.grant_result.get("1.0", "end")
        if kind == "ok":
            self._grant_show(base + self.t("sync_ok"))
        elif kind == "failed":
            self._grant_show(base + self.t(
                "sync_failed", e=(data or {}).get("error", "")))
        else:
            self._grant_show(base + self.t("sync_timeout"))

    def _do_revoke(self):
        uid = self.grant_id.get().strip()
        if not messagebox.askyesno(self.t("confirm_title"),
                                   self.t("revoke_confirm", uid=uid)):
            return
        self._grant_show(self.t("working_revoke"))
        client = self._require_client()

        def work():
            return client.request("POST", "/internal/grant-revoke",
                                  {"telegram_id": uid})

        def done(kind, value):
            if kind != "ok":
                self._grant_show("❌ " + value)
                return
            paid = self.t("revoked_paid_suffix") \
                if value.get("was_paid") else ""
            self._grant_show(self.t("revoked_app", paid=paid))
            self.poll_queue(value["queue_id"], self._grant_sync_done)

        self.run_in_thread(work, done)

    def _do_grant_status(self):
        uid = self.grant_id.get().strip()
        client = self._require_client()

        def work():
            return client.request(
                "GET", "/internal/grant-status?telegram_id=" + uid)

        def done(kind, value):
            if kind != "ok":
                self._grant_show("❌ " + value)
                return
            app = self.t("sub_yes") if value.get("app_subscribed") \
                else self.t("sub_no")
            bot = {True: self.t("bot_synced"),
                   False: self.t("bot_syncing"),
                   None: self.t("bot_unknown")}.get(value.get("bot_synced"))
            self._grant_show(self.t(
                "status_line", uid=uid, app=app,
                until=self._fmt_ts(value.get("app_expires_at")), bot=bot))

        self.run_in_thread(work, done)

    # ---------------------------------------------------- members tab
    def _build_members_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_members"))
        top = ttk.Frame(tab)
        top.pack(fill="x", padx=12, pady=8)
        self.members_refresh_btn = ttk.Button(
            top, text="", command=self._load_members)
        self.members_refresh_btn.pack(side="left")
        self.members_count = ttk.Label(top, text="")
        self.members_count.pack(side="left", padx=10)
        cols = ("name", "username", "id", "joined", "sub", "expires",
                "title")
        self.members_tree = ttk.Treeview(tab, columns=cols,
                                         show="headings", height=14)
        for key, width in (("name", 150), ("username", 130), ("id", 130),
                           ("joined", 130), ("sub", 100), ("expires", 120),
                           ("title", 110)):
            self.members_tree.heading(key, text="")
            self.members_tree.column(key, width=width)
        self.members_tree.pack(fill="both", expand=True, padx=12)
        self.members_tree.bind("<<TreeviewSelect>>",
                               self._on_member_selected)
        # Title panel: shown next to the selected member's ID. Click
        # a row and it fills in with that member's current title,
        # a preset dropdown, a custom-title field and the two
        # grant/remove buttons — one step, no hunting for the ID.
        self.title_panel = ttk.LabelFrame(tab, text="")
        self.title_panel.pack(fill="x", padx=12, pady=(6, 0))
        self.title_selected_w = ttk.Label(self.title_panel, text="",
                                          font=("Segoe UI", 10, "bold"))
        self.title_selected_w.grid(row=0, column=0, columnspan=4,
                                   sticky="w", padx=6, pady=4)
        self.title_current_label_w = ttk.Label(self.title_panel, text="")
        self.title_current_label_w.grid(row=1, column=0, sticky="e",
                                        padx=6, pady=2)
        self.title_current_w = ttk.Label(self.title_panel, text="",
                                         font=("Segoe UI", 10, "bold"))
        self.title_current_w.grid(row=1, column=1, sticky="w", pady=2)
        self.title_pick_label_w = ttk.Label(self.title_panel, text="")
        self.title_pick_label_w.grid(row=2, column=0, sticky="e",
                                     padx=6, pady=4)
        self.title_preset = ttk.Combobox(
            self.title_panel, values=PRESET_TITLES, state="readonly",
            width=14)
        self.title_preset.grid(row=2, column=1, sticky="w", pady=4)
        self.title_preset.current(0)
        self.title_custom_label_w = ttk.Label(self.title_panel, text="")
        self.title_custom_label_w.grid(row=2, column=2, sticky="e",
                                       padx=(12, 6), pady=4)
        self.title_custom = ttk.Entry(self.title_panel, width=22)
        self.title_custom.grid(row=2, column=3, sticky="w", pady=4)
        self.members_title_grant_btn = ttk.Button(
            self.title_panel, text="", command=self._members_title_grant)
        self.members_title_grant_btn.grid(row=3, column=0, columnspan=2,
                                          sticky="w", padx=6, pady=6)
        self.members_title_remove_btn = ttk.Button(
            self.title_panel, text="", command=self._members_title_remove)
        self.members_title_remove_btn.grid(row=3, column=2, columnspan=2,
                                           sticky="w", padx=6, pady=6)
        self.title_hint_w = ttk.Label(self.title_panel, text="",
                                      foreground="gray", wraplength=780)
        self.title_hint_w.grid(row=4, column=0, columnspan=4, sticky="w",
                               padx=6, pady=(0, 6))
        # Ban / kick / unban panel: same selected member as the title
        # panel. A duration picker for bans (permanent, 1 hour, 1 day,
        # 1 week, 1 month, custom date/time); kick/unban ignore it.
        # The owner and the bot itself can never be banned — when one
        # of them is selected the buttons stay disabled and a message
        # says so.
        self.ban_panel = ttk.LabelFrame(tab, text="")
        self.ban_panel.pack(fill="x", padx=12, pady=(6, 0))
        self.ban_duration_label_w = ttk.Label(self.ban_panel, text="")
        self.ban_duration_label_w.grid(row=0, column=0, sticky="e",
                                       padx=6, pady=6)
        self.ban_duration_key = "ban_perm"
        self.ban_duration = ttk.Combobox(
            self.ban_panel, values=[], state="readonly", width=12)
        self.ban_duration.grid(row=0, column=1, sticky="w", pady=6)
        self.ban_duration.bind("<<ComboboxSelected>>",
                               self._ban_duration_picked)
        self.ban_custom_label_w = ttk.Label(self.ban_panel, text="")
        self.ban_custom_label_w.grid(row=0, column=2, sticky="e",
                                     padx=(12, 6), pady=6)
        self.ban_custom_entry = ttk.Entry(self.ban_panel, width=20)
        self.ban_custom_entry.grid(row=0, column=3, sticky="w", pady=6)
        self.ban_custom_entry.config(state="disabled")
        self.members_ban_btn = ttk.Button(
            self.ban_panel, text="", command=self._members_ban)
        self.members_ban_btn.grid(row=1, column=0, sticky="w",
                                  padx=6, pady=6)
        self.members_kick_btn = ttk.Button(
            self.ban_panel, text="", command=self._members_kick)
        self.members_kick_btn.grid(row=1, column=1, sticky="w",
                                   padx=6, pady=6)
        self.members_unban_btn = ttk.Button(
            self.ban_panel, text="", command=self._members_unban)
        self.members_unban_btn.grid(row=1, column=2, sticky="w",
                                    padx=6, pady=6)
        self.ban_protected_w = ttk.Label(self.ban_panel, text="",
                                         foreground="red")
        self.ban_protected_w.grid(row=1, column=3, sticky="w",
                                  padx=6, pady=6)
        self._refresh_ban_panel_texts()
        self._selected_member = None
        self._reset_title_panel()
        btns = ttk.Frame(tab)
        btns.pack(fill="x", padx=12, pady=6)
        self.members_grant_btn = ttk.Button(btns, text="",
                                            command=self._members_grant)
        self.members_grant_btn.pack(side="left", padx=4)
        self.members_revoke_btn = ttk.Button(btns, text="",
                                             command=self._members_revoke)
        self.members_revoke_btn.pack(side="left", padx=4)
        self.members_note_w = ttk.Label(tab, text="", wraplength=780,
                                        foreground="gray")
        self.members_note_w.pack(fill="x", padx=12, pady=4)

    def _selected_member_id(self):
        sel = self.members_tree.selection()
        if not sel:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("select_first"))
            return None
        return self.members_tree.item(sel[0])["values"][2]

    def _load_members(self):
        client = self._require_client()
        self._loaded["members"] = True

        def work():
            return client.request("GET", "/internal/members")

        def done(kind, value):
            if kind != "ok":
                messagebox.showerror(self.t("error_title"), value)
                return
            for row in self.members_tree.get_children():
                self.members_tree.delete(row)
            for m in value.get("members") or []:
                name = m.get("name") or self.t("dash")
                username = ("@" + m["username"]) if m.get("username") \
                    else self.t("no_username")
                # The title column shows the REAL title text from
                # /internal/members; only when the snapshot knows a
                # member has a title but not its text do we fall back
                # to the "⭐ عضو مميز" display label.
                title = (m.get("title") or "").strip()
                if not title and m.get("has_title"):
                    title = TITLE_LABEL
                if not title:
                    title = self.t("dash")
                self.members_tree.insert("", "end", values=(
                    name, username, m["telegram_id"],
                    m.get("joined_at_cairo") or self.t("dash"),
                    self._sub_label(m.get("subscription"), m.get("active")),
                    self._fmt_ts(m.get("expires_at")),
                    title))
            self.members_count.config(
                text=self.t("members_count", n=value.get("count", 0)))
            # The list was rebuilt, so the old row selection is gone.
            self._reset_title_panel()

        self.run_in_thread(work, done)

    def _members_action(self, fn, confirm=None):
        uid = self._selected_member_id()
        if uid is None:
            return
        if confirm and not messagebox.askyesno(self.t("confirm_title"),
                                               confirm):
            return
        self.run_in_thread(lambda: fn(str(uid)), self._members_done)

    def _members_done(self, kind, value):
        if kind != "ok":
            messagebox.showerror(self.t("error_title"), value)
            return
        messagebox.showinfo(self.t("done_title"), self.t("action_done"))
        self._load_members()

    def _members_grant(self):
        self._members_action(
            lambda uid: self._require_client().request(
                "POST", "/internal/grant",
                {"telegram_id": uid, "days": 30,
                 "reason": "from members screen"}))

    def _members_revoke(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/grant-revoke", {"telegram_id": u}),
            confirm=self.t("members_revoke_confirm", uid=uid))

    def _refresh_title_panel_texts(self):
        """(Re-)render the title panel in the active language."""
        self.title_panel.config(text=self.t("title_panel"))
        self.title_current_label_w.config(
            text=self.t("title_current_label"))
        self.title_pick_label_w.config(text=self.t("title_pick_label"))
        self.title_custom_label_w.config(
            text=self.t("title_custom_label"))
        self.title_hint_w.config(text=self.t("title_hint"))
        if self._selected_member is None:
            self.title_selected_w.config(
                text=self.t("title_selected_none"))
            self.title_current_w.config(text=self.t("title_no_title"))
        else:
            m = self._selected_member
            self.title_selected_w.config(text=self.t(
                "title_selected_member", name=m["name"],
                uid=m["telegram_id"]))
            self.title_current_w.config(
                text=m["title"] or self.t("title_no_title"))

    def _reset_title_panel(self):
        """No member selected: placeholder texts, buttons off."""
        self._selected_member = None
        self.members_title_grant_btn.config(state="disabled")
        self.members_title_remove_btn.config(state="disabled")
        self.members_ban_btn.config(state="disabled")
        self.members_kick_btn.config(state="disabled")
        self.members_unban_btn.config(state="disabled")
        self._refresh_title_panel_texts()
        self._refresh_ban_protected_label()

    def _on_member_selected(self, event=None):
        """A row click selects the member and shows the title panel
        next to their ID, with their current title."""
        sel = self.members_tree.selection()
        if not sel:
            self._reset_title_panel()
            return
        values = self.members_tree.item(sel[0])["values"]
        raw_title = str(values[6]) if len(values) > 6 else ""
        if not raw_title or raw_title == self.t("dash"):
            title = ""
        elif raw_title.startswith("⭐ "):
            title = raw_title[2:]  # display star is not the real title
        else:
            title = raw_title
        self._selected_member = {
            "telegram_id": str(values[2]),
            "name": str(values[0]),
            "title": title,
        }
        self.members_title_grant_btn.config(state="normal")
        self.members_title_remove_btn.config(state="normal")
        if self._selected_member["telegram_id"] in (OWNER_TELEGRAM_ID,
                                                    BOT_TELEGRAM_ID):
            # The owner and the bot itself can never be banned.
            self.members_ban_btn.config(state="disabled")
            self.members_kick_btn.config(state="disabled")
            self.members_unban_btn.config(state="disabled")
        else:
            self.members_ban_btn.config(state="normal")
            self.members_kick_btn.config(state="normal")
            self.members_unban_btn.config(state="normal")
        self._refresh_title_panel_texts()
        self._refresh_ban_protected_label()

    def _refresh_ban_panel_texts(self):
        """(Re-)render the ban panel in the active language."""
        self.ban_panel.config(text=self.t("ban_panel"))
        self.ban_duration_label_w.config(
            text=self.t("ban_duration_label"))
        self.ban_custom_label_w.config(text=self.t("ban_custom_label"))
        self.members_ban_btn.config(text=self.t("members_ban_btn"))
        self.members_kick_btn.config(text=self.t("members_kick_btn"))
        self.members_unban_btn.config(text=self.t("members_unban_btn"))
        values = [self.t(key) for key, _ in BAN_DURATIONS]
        self.ban_duration.config(values=values)
        try:
            idx = [key for key, _ in BAN_DURATIONS].index(
                self.ban_duration_key)
        except ValueError:
            idx = 0
            self.ban_duration_key = BAN_DURATIONS[0][0]
        self.ban_duration.current(idx)
        self.ban_custom_entry.config(
            state="normal" if self.ban_duration_key == "ban_custom"
            else "disabled")
        self._refresh_ban_protected_label()

    def _refresh_ban_protected_label(self):
        """The protected-member message: shown only when the owner or
        the bot itself is selected."""
        member = getattr(self, "_selected_member", None)
        uid = (member or {}).get("telegram_id")
        if uid in (OWNER_TELEGRAM_ID, BOT_TELEGRAM_ID):
            self.ban_protected_w.config(text=self.t("ban_protected"))
        else:
            self.ban_protected_w.config(text="")

    def _ban_duration_picked(self, event=None):
        idx = self.ban_duration.current()
        if 0 <= idx < len(BAN_DURATIONS):
            self.ban_duration_key = BAN_DURATIONS[idx][0]
        self.ban_custom_entry.config(
            state="normal" if self.ban_duration_key == "ban_custom"
            else "disabled")

    def _ban_until_date(self):
        """Epoch for the chosen ban duration, or None for permanent.
        Raises ValueError on a bad custom date (wrong format, in the
        past, or more than 366 days away)."""
        key = self.ban_duration_key
        if key == "ban_perm":
            return None
        if key == "ban_custom":
            import datetime
            text = self.ban_custom_entry.get().strip()
            try:
                dt = datetime.datetime.strptime(text, "%Y-%m-%d %H:%M")
            except ValueError:
                raise ValueError("bad custom date")
            until = int(dt.timestamp())
            now = int(time.time())
            if until <= now + 30 or until - now > BAN_MAX_SECONDS:
                raise ValueError("custom date out of range")
            return until
        seconds = dict(BAN_DURATIONS).get(key)
        return int(time.time()) + int(seconds)

    def _members_ban(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        try:
            until = self._ban_until_date()
        except ValueError:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("ban_custom_bad"))
            return
        name = (self._selected_member or {}).get("name") or ""
        if until is None:
            duration = self.t("ban_duration_perm")
        else:
            duration = self.t("ban_duration_until",
                             until=self._fmt_ts(until))
        payload = {"telegram_id": str(uid), "action": "ban"}
        if until is not None:
            payload["until_date"] = until
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/member-ban",
                dict(payload, telegram_id=u)),
            confirm=self.t("ban_confirm", uid=uid, name=name,
                           duration=duration))

    def _members_kick(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        name = (self._selected_member or {}).get("name") or ""
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/member-ban",
                {"telegram_id": u, "action": "kick"}),
            confirm=self.t("kick_confirm", uid=uid, name=name))

    def _members_unban(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        name = (self._selected_member or {}).get("name") or ""
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/member-ban",
                {"telegram_id": u, "action": "unban"}),
            confirm=self.t("unban_confirm", uid=uid, name=name))

    def _chosen_title(self):
        """Title to grant: the custom text wins, else the preset.
        Empty when neither is set (the preset always has a value)."""
        custom = self.title_custom.get().strip()
        if custom:
            return custom
        return self.title_preset.get().strip()

    def _members_title_grant(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        title = self._chosen_title()
        if not title:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("title_empty"))
            return
        if len(title) > TITLE_MAX_LEN:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("title_too_long"))
            return
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/member-title",
                {"telegram_id": u, "action": "grant", "title": title}))

    def _members_title_remove(self):
        uid = self._selected_member_id()
        if uid is None:
            return
        title = ((self._selected_member or {}).get("title")
                 or TITLE_TEXT)
        self._members_action(
            lambda u: self._require_client().request(
                "POST", "/internal/member-title",
                {"telegram_id": u, "action": "remove"}),
            confirm=self.t("members_title_remove_confirm", uid=uid,
                           title=title))

    # ------------------------------------------------------ stats tab
    def _build_stats_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_stats"))
        self.stats_refresh_btn = ttk.Button(tab, text="",
                                            command=self._load_stats)
        self.stats_refresh_btn.pack(anchor="w", padx=12, pady=8)
        self.stats_text = tk.Text(tab, height=16, wrap="word",
                                  font=("Segoe UI", 11))
        self.stats_text.pack(fill="both", expand=True, padx=12, pady=6)

    def _load_stats(self):
        client = self._require_client()
        self._loaded["stats"] = True

        def work():
            return client.request("GET", "/internal/stats")

        def done(kind, value):
            if kind != "ok":
                self.stats_text.delete("1.0", "end")
                self.stats_text.insert("end", "❌ " + value)
                return
            lines = [
                self.t("stats_active", n=value.get("total_active", 0)),
                self.t("stats_paid", n=value.get("paid", 0)),
                self.t("stats_manual", n=value.get("manual_grant", 0)),
                self.t("stats_unknown", n=value.get("unknown_source", 0)),
                self.t("stats_expired", n=value.get("expired", 0)),
                self.t("stats_total", n=value.get("total_known", 0)),
                "",
                self.t("stats_esim_header"),
            ]
            for c in (value.get("esim") or {}).get("countries") or []:
                price = c.get("price_cents")
                price_s = self.t("price_dollars", n=price // 100) if price \
                    else self.t("price_none")
                data = self.t("data_gb", n=c["data_gb"]) \
                    if c.get("data_gb") else ""
                lines.append(self.t(
                    "stats_esim_line", country=self._country_name(
                        c.get("country")), avail=c.get("available", 0),
                    total=c.get("total", 0), price=price_s, data=data))
            self.stats_text.delete("1.0", "end")
            self.stats_text.insert("end", "\n".join(lines))

        self.run_in_thread(work, done)

    # ---------------------------------------------------- revenue tab
    def _build_revenue_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_revenue"))
        self.revenue_refresh_btn = ttk.Button(
            tab, text="", command=self._load_revenue)
        self.revenue_refresh_btn.pack(anchor="w", padx=12, pady=8)
        self.revenue_text = tk.Text(tab, height=8, wrap="word",
                                    font=("Segoe UI", 11))
        self.revenue_text.pack(fill="x", padx=12, pady=6)
        self.revenue_subs_label = ttk.Label(tab, text="",
                                            font=("Segoe UI", 10, "bold"))
        self.revenue_subs_label.pack(anchor="w", padx=12, pady=(4, 0))
        cols = ("name", "username", "id", "source", "amount", "paid_at",
                "expires", "days", "active")
        self.revenue_tree = ttk.Treeview(tab, columns=cols,
                                         show="headings", height=8)
        for key, width in (("name", 120), ("username", 110), ("id", 110),
                           ("source", 110), ("amount", 90),
                           ("paid_at", 130), ("expires", 130),
                           ("days", 80), ("active", 80)):
            self.revenue_tree.heading(key, text="")
            self.revenue_tree.column(key, width=width)
        self.revenue_tree.pack(fill="both", expand=True, padx=12, pady=4)
        self.revenue_tree.bind("<<TreeviewSelect>>",
                               self._on_revenue_selected)
        # Details: the selected subscriber's payment history.
        self.revenue_details_label = ttk.Label(
            tab, text="", font=("Segoe UI", 10, "bold"))
        self.revenue_details_label.pack(anchor="w", padx=12, pady=(4, 0))
        pay_cols = ("date", "amount", "tx", "network")
        self.payments_tree = ttk.Treeview(tab, columns=pay_cols,
                                          show="headings", height=4)
        for key, width in (("date", 150), ("amount", 100),
                           ("tx", 220), ("network", 100)):
            self.payments_tree.heading(key, text="")
            self.payments_tree.column(key, width=width)
        self.payments_tree.pack(fill="both", expand=True, padx=12,
                                pady=(0, 6))
        self._revenue_subscribers = []
        self._revenue_payments = []
        self._selected_revenue_id = None
        self._refresh_revenue_details_label()

    def _revenue_source_label(self, source):
        return {"paid": self.t("src_paid"),
                "manual_grant": self.t("src_manual"),
                "unknown": self.t("src_unknown")}.get(
                    source, self.t("src_unknown"))

    def _load_revenue(self):
        client = self._require_client()
        self._loaded["revenue"] = True

        def work():
            return client.request("GET", "/internal/revenue")

        def done(kind, value):
            if kind != "ok":
                # 401 (wrong token) / 503 (server not set up yet) come
                # back as a clear message, never a crash.
                self.revenue_text.delete("1.0", "end")
                self.revenue_text.insert("end", "❌ " + value)
                return
            lines = [
                self.t("revenue_total", n=value.get("total_usdt", "0.00")),
                self.t("revenue_payments_count",
                       n=value.get("payments_count", 0)),
                self.t("revenue_paid_users", n=value.get("paid_users", 0)),
                self.t("revenue_active_paid",
                       n=value.get("active_paid", 0)),
                self.t("revenue_active_manual",
                       n=value.get("active_manual", 0)),
                self.t("revenue_expired_paid",
                       n=value.get("expired_paid", 0)),
                self.t("revenue_expired_manual",
                       n=value.get("expired_manual", 0)),
            ]
            self.revenue_text.delete("1.0", "end")
            self.revenue_text.insert("end", "\n".join(lines))
            self._revenue_subscribers = value.get("subscribers") or []
            self._revenue_payments = value.get("payments") or []
            for row in self.revenue_tree.get_children():
                self.revenue_tree.delete(row)
            for s in self._revenue_subscribers:
                tid = str(s.get("telegram_id") or "")
                name = (s.get("name") or "").strip() or tid
                username = ("@" + s["username"]) if s.get("username") \
                    else self.t("no_username")
                amount = s.get("amount_usd")
                if amount is None:
                    cents = s.get("amount_cents") or 0
                    amount = "%.2f" % (cents / 100)
                self.revenue_tree.insert("", "end", values=(
                    name, username, tid,
                    self._revenue_source_label(s.get("source")),
                    amount,
                    self._fmt_ts(s.get("paid_at")),
                    self._fmt_ts(s.get("expires_at")),
                    s.get("days_left", 0),
                    self.t("rev_active_yes") if s.get("active")
                    else self.t("rev_active_no")))
            self._selected_revenue_id = None
            self._refresh_revenue_details_label()

        self.run_in_thread(work, done)

    def _refresh_revenue_details_label(self):
        """Details header: the selected subscriber, or the hint."""
        if not self._selected_revenue_id:
            self.revenue_details_label.config(
                text=self.t("revenue_select_subscriber"))
            for row in self.payments_tree.get_children():
                self.payments_tree.delete(row)
            return
        tid = self._selected_revenue_id
        row = next((s for s in self._revenue_subscribers
                    if str(s.get("telegram_id")) == tid), None)
        name = ((row or {}).get("name") or "").strip() or tid
        pays = [p for p in self._revenue_payments
                if str(p.get("telegram_id")) == tid]
        if pays:
            self.revenue_details_label.config(text=self.t(
                "revenue_details_for", name=name, uid=tid))
        else:
            self.revenue_details_label.config(
                text=self.t("revenue_no_payments"))
        for r in self.payments_tree.get_children():
            self.payments_tree.delete(r)
        for p in pays:
            self.payments_tree.insert("", "end", values=(
                self._fmt_ts(p.get("paid_at")),
                p.get("amount_usd") or "%.2f" % (
                    (p.get("amount_cents") or 0) / 100),
                p.get("tx_hash") or self.t("dash"),
                p.get("network") or self.t("dash")))

    def _on_revenue_selected(self, event=None):
        """A row click shows that subscriber's payment history."""
        sel = self.revenue_tree.selection()
        if not sel:
            self._selected_revenue_id = None
        else:
            values = self.revenue_tree.item(sel[0])["values"]
            self._selected_revenue_id = str(values[2]) \
                if len(values) > 2 else None
        self._refresh_revenue_details_label()

    # ------------------------------------------------------- esim tab
    def _build_esim_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_esim"))
        self.esim_warn_w = ttk.Label(tab, text="",
                                     foreground="red",
                                     font=("Segoe UI", 11, "bold"))
        self.esim_warn_w.pack(anchor="w", padx=12, pady=8)
        top = ttk.Frame(tab)
        top.pack(fill="x", padx=12)
        self.esim_refresh_btn = ttk.Button(top, text="",
                                           command=self._load_esim)
        self.esim_refresh_btn.pack(side="left")
        cols = ("country", "available", "total", "price", "data")
        self.esim_tree = ttk.Treeview(tab, columns=cols, show="headings",
                                      height=5)
        for key, width in (("country", 150), ("available", 80),
                           ("total", 80), ("price", 100), ("data", 100)):
            self.esim_tree.heading(key, text="")
            self.esim_tree.column(key, width=width)
        self.esim_tree.pack(fill="x", padx=12, pady=6)
        self.esim_add_frame = ttk.LabelFrame(tab, text="")
        self.esim_add_frame.pack(fill="x", padx=12, pady=6)
        self.esim_country_label = ttk.Label(self.esim_add_frame, text="")
        self.esim_country_label.grid(row=0, column=0, sticky="e", pady=4)
        self.esim_country_key = "Oman"
        self.esim_country = ttk.Combobox(
            self.esim_add_frame, values=[], state="readonly", width=18)
        self.esim_country.grid(row=0, column=1, sticky="w", pady=4)
        self.esim_country.bind("<<ComboboxSelected>>",
                               self._esim_country_picked)
        self.esim_code_label = ttk.Label(self.esim_add_frame, text="")
        self.esim_code_label.grid(row=1, column=0, sticky="e", pady=4)
        self.esim_code = ttk.Entry(self.esim_add_frame, width=50, show="•")
        self.esim_code.grid(row=1, column=1, sticky="w", pady=4)
        self.esim_price_label = ttk.Label(self.esim_add_frame, text="")
        self.esim_price_label.grid(row=2, column=0, sticky="e", pady=4)
        self.esim_price = ttk.Entry(self.esim_add_frame, width=10)
        self.esim_price.grid(row=2, column=1, sticky="w", pady=4)
        self.esim_data_label = ttk.Label(self.esim_add_frame, text="")
        self.esim_data_label.grid(row=3, column=0, sticky="e", pady=4)
        self.esim_data = ttk.Entry(self.esim_add_frame, width=10)
        self.esim_data.grid(row=3, column=1, sticky="w", pady=4)
        self.esim_add_btn = ttk.Button(self.esim_add_frame, text="",
                                       command=self._do_esim_add)
        self.esim_add_btn.grid(row=4, column=1, sticky="w", pady=8)
        self.esim_result = ttk.Label(tab, text="", wraplength=780)
        self.esim_result.pack(fill="x", padx=12, pady=4)
        self._refresh_esim_countries()

    def _refresh_esim_countries(self):
        names = [self._country_name(key) for _, key in COUNTRIES]
        self.esim_country.config(values=names)
        try:
            idx = [key for _, key in COUNTRIES].index(
                self.esim_country_key)
        except ValueError:
            idx = 1
        self.esim_country.current(idx)

    def _esim_country_picked(self, event=None):
        idx = self.esim_country.current()
        if 0 <= idx < len(COUNTRIES):
            self.esim_country_key = COUNTRIES[idx][1]

    def _load_esim(self):
        client = self._require_client()
        self._loaded["esim"] = True

        def work():
            return client.request("GET", "/internal/stats")

        def done(kind, value):
            if kind != "ok":
                messagebox.showerror(self.t("error_title"), value)
                return
            for row in self.esim_tree.get_children():
                self.esim_tree.delete(row)
            for c in (value.get("esim") or {}).get("countries") or []:
                price = c.get("price_cents")
                self.esim_tree.insert("", "end", values=(
                    self._country_name(c.get("country")),
                    c.get("available", 0), c.get("total", 0),
                    self.t("price_dollars", n=price // 100) if price
                    else self.t("dash"),
                    self.t("data_gb", n=c["data_gb"])
                    if c.get("data_gb") else self.t("dash")))

        self.run_in_thread(work, done)

    def _do_esim_add(self):
        country = self.esim_country_key
        code = self.esim_code.get().strip()
        if not code:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("esim_code_empty"))
            return
        try:
            price = int(self.esim_price.get().strip() or "0") or None
        except ValueError:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("esim_price_nan"))
            return
        try:
            data = float(self.esim_data.get().strip() or "0") or None
        except ValueError:
            messagebox.showwarning(self.t("warn_title"),
                                   self.t("esim_data_nan"))
            return
        payload = {"country": country, "code": code}
        if price:
            payload["price_cents"] = price * 100
        if data:
            payload["data_gb"] = data
        self.esim_result.config(text=self.t("esim_adding"))
        client = self._require_client()

        def work():
            return client.request("POST", "/internal/esim/add", payload)

        def done(kind, value):
            if kind != "ok":
                self.esim_result.config(text="❌ " + value)
                return
            self.esim_code.delete(0, "end")
            self.esim_result.config(
                text=self.t("esim_added_queued",
                            masked=value.get("code_masked")))
            self.poll_queue(value["queue_id"],
                            lambda k, d: self._esim_sync_done(k, d))
            self._load_esim()

        self.run_in_thread(work, done)

    def _esim_sync_done(self, kind, data):
        if kind == "ok":
            self.esim_result.config(text=self.t("esim_added_ok"))
        elif kind == "failed":
            self.esim_result.config(text=self.t(
                "esim_added_fail", e=(data or {}).get("error", "")))
        else:
            self.esim_result.config(text=self.t("esim_added_timeout"))

    # ----------------------------------------------------- status tab
    def _build_status_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text=self.t("tab_status"))
        self.status_refresh_btn = ttk.Button(tab, text="",
                                             command=self._load_status)
        self.status_refresh_btn.pack(anchor="w", padx=12, pady=8)
        self.status_text = tk.Text(tab, height=16, wrap="word",
                                   font=("Segoe UI", 11))
        self.status_text.pack(fill="both", expand=True, padx=12, pady=6)

    def _load_status(self):
        client = self._require_client()
        self._loaded["status"] = True

        def work():
            return client.request("GET", "/internal/status")

        def done(kind, value):
            if kind != "ok":
                self.status_text.delete("1.0", "end")
                self.status_text.insert("end", "❌ " + value)
                return
            names = {"bot": self.t("service_bot"),
                     "api": self.t("service_api"),
                     "watcher": self.t("service_watcher"),
                     "vault": self.t("service_vault")}
            lines = [self.t("status_hosted_up"), ""]
            services = value.get("services") or {}
            for key, label in names.items():
                state = services.get(key, "unknown")
                mark = {"active": self.t("state_up"),
                        "inactive": self.t("state_down"),
                        "failed": self.t("state_error")}.get(
                            state, self.t("state_unknown"))
                lines.append("%s: %s" % (label, mark))
            if value.get("services_checked_at"):
                lines.append("")
                lines.append(self.t(
                    "last_check",
                    t=self._fmt_ts(value["services_checked_at"])))
            self.status_text.delete("1.0", "end")
            self.status_text.insert("end", "\n".join(lines))

        self.run_in_thread(work, done)


def main():
    app = GrantToolApp()
    app.mainloop()


if __name__ == "__main__":
    main()
