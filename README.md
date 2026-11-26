# TelecomServiceGrantTool.exe — أداة Telecom Service لإدارة الدورة الخاصة
# TelecomServiceGrantTool.exe — Telecom Service admin tool for the special course

> **المالك / Owner:** Telecom Service (@Telecom_Service)
> **المشروع / Project:** دورات الأمن السيبراني 🛡️ — Cybersecurity Courses 🛡️

برنامج ويندوز صغير لخالد (المالك) يدير به الدورة الخاصة من جهازه، بدون
لمس أي ملفات على السيرفر وبدون أن يدفع أحد أو يصبح أدمن.
A small Windows program for Khaled (the owner) to manage the special
course from his PC, without touching any server files, and without
anyone paying or becoming an admin.

---

## 1. ما الذي يفعله البرنامج؟ / What does it do?

| # | الميزة / Feature | ماذا تفعل / What it does |
|---|---|---|
| 1 | **فتح الدورة / Grant course** | افتح الدورة الخاصة لأي مستخدم تليجرام 30 يومًا (أو عدد أيام تختاره) — بدون دفع وبدون أدمن. |
| 2 | **إلغاء الفتح / Revoke** | إلغاء الدورة بضغطة واحدة (بعد تأكيد). إلغاء اشتراك مدفوع مسموح من هذه الأداة فقط، ويُسجَّل في سجل التدقيق كـ `revoke_paid`. |
| 3 | **الأعضاء / Members** | شاشة واحدة لكل عضو معروف: الاسم، @اليوزر (أو "بدون يوزر")، رقم الآيدي، تاريخ الدخول، حالة الاشتراك (+ تاريخ الانتهاء)، وحالة اللقب. ومنها: منح/سحب الدورة واللقب. |
| 4 | **ألقاب الأعضاء / Member titles** | منح لقب «عضو مميز» أو سحبه — يختار خالد من يستحقه، ولا أحد يحصل عليه تلقائيًا. |
| 5 | **إحصائيات / Statistics** | عدد المشتركين النشطين، مدفوع مقابل منح يدوية، المنتهي، وملخص مخزون eSIM. |
| 6 | **شرائح eSIM / eSIM** | عرض المخزون لكل دولة (متاح/إجمالي، السعر، البيانات) وإضافة أكواد جديدة. |
| 7 | **سجل الدخول / Join log** | ضمن شاشة الأعضاء: تاريخ دخول كل عضو (القاهرة). لا إشعارات تليجرام بالدخول — السجل في البرنامج فقط، كما طلب خالد. |
| 8 | **حالة البوت / Bot status** | هل بوت الدورات وسيرفر التطبيق ومراقب الدفع وبوت خدماتي يعملون؟ + حالة السيرفر المستضاف. |

**اللغة / Language:** عربي + English — زر التبديل أعلى النافذة
(عربي / English)، والعربية هي الافتراضية. كل النصوص موجودة باللغتين.
The interface is bilingual (Arabic + English) — toggle at the top of
the window; Arabic is the default.

**اللقب / The title:** اللقب المعروض هو «⭐ عضو مميز»، لكن اللقب
الفعلي على تليجرام هو **«عضو مميز» بدون نجمة** — تليجرام يرفض
الإيموجي في الألقاب ("0-16 characters, emoji are not allowed").
The displayed label is "⭐ عضو مميز", but the title actually set on
Telegram is "عضو مميز" (no star) — Telegram rejects emoji in titles.

---

## 2. كيف يستخدمه خالد؟ / How Khaled uses it

1. شغّل `TelecomServiceGrantTool.exe` (دبل كليك، بدون تثبيت).
   Double-click `TelecomServiceGrantTool.exe` (no install needed).
2. **أول مرة فقط:** الصق رمز الأداة في خانة "الرمز" واضغط "حفظ الرمز".
   يُحفظ مشفرًا بـ DPAPI على جهازك — لن تحتاج لإدخاله مجددًا.
   **First run only:** paste the tool token and click "Save token".
   It is stored encrypted with Windows DPAPI on your PC.
   (الرمز يعطيه لك ميوز في رسالة خاصة — لا تشاركه مع أحد.)
   (Muse gives you the token in a private message — never share it.)
3. اكتب رقم الآيدي (أو اختر عضوًا من تبويب الأعضاء) واضغط الزر.
   Type the numeric Telegram ID (or pick a member) and click.
4. كيف تجيب رقم الآيدي؟ الشخص يبعت `/start` للبوت مرة، أو فوروارد أي
   رسالة منه، أو من `@userinfobot`. اليوزر (@...) لوحده لا يكفي.
   How to get the numeric ID? The person sends `/start` to the bot
   once, or forward any of their messages, or use `@userinfobot`.

> ⚠️ **ملاحظة مهمة / Important:** الأكواد (eSIM) سرية — لا تشارك
> الشاشة أثناء إدخال كود، ولا ترسل كودًا لأحد.
> eSIM codes are secret — never share your screen while entering a
> code, and never send a code to anyone.

---

## 3. الحماية / Security

- **الرمز ليس في البرنامج:** لا يوجد رمز داخل الـ `.exe` أبدًا. يُحفظ
  مشفرًا بـ Windows DPAPI (مفتاح حساب ويندوز الخاص بخالد فقط) في
  `%APPDATA%\TelecomService\GrantTool\token.dat`. البرنامج يعرض
  البصمة فقط (أول 8 حروف من SHA-256).
  **Token is never in the binary:** it is stored encrypted with
  Windows DPAPI (Khaled's Windows account only). Only the
  fingerprint (first 8 hex chars of SHA-256) is ever shown.
- **السيرفر يحفظ الهاش فقط:** السيرفر يقارن SHA-256 للرمز بـ
  `hmac.compare_digest` — الرمز الخام غير موجود على السيرفر أبدًا.
  **Server stores the hash only**, compared with `hmac.compare_digest`.
- **تدوير/إلغاء الرمز:** ملف الرموز على السيرفر يُقرأ مع كل طلب،
  فيمكن إلغاء رمز من `POST /internal/grant-token/revoke` (بالسر
  الداخلي) بدون إعادة تشغيل.
  **Token rotation/revocation:** the server re-reads the tokens file
  on every request.
- **HTTPS فقط** لنطاق واحد مثبت (`cybercourses.pythonanywhere.com`)،
  مع التحقق من الشهادة ومهلة 10 ثوانٍ. لا يوجد HTTP.
  **HTTPS only**, pinned host, certificate validation, 10s timeout.
- **حد الطلبات:** 10 طلبات منح/دقيقة لكل رمز (429 بعدها).
  **Rate limit:** 10 grant-type calls / token / minute (429 after).
- **سجل تدقيق:** كل منح/إلغاء/إضافة eSIM/لقب يُكتب في
  `hosted_grant_audit.log` على السيرفر (الوقت، الآيدي، النتيجة، بصمة
  الرمز) — بدون الرمز وبدون أي كود eSIM كامل (الكود يُسجَّل مموهًا فقط).
  **Audit log:** every call is logged with a token fingerprint —
  never the token, never a full eSIM code (masked only).
- **البرنامج غير موقَّع:** التوقيع يحتاج شهادة مدفوعة — SmartScreen
  قد يحذّر في أول تشغيل، وهذا متوقع.
  **Not code-signed:** signing needs a paid certificate — SmartScreen
  may warn on first run; that is expected.

---

## 4. كيف يعمل؟ (للمطور) / How it works (for the developer)

```
Khaled's PC (.exe, token in DPAPI)
        │ HTTPS + X-Grant-Token (hash-checked on server)
        ▼
Hosted API (PythonAnywhere, app/server/app.py)
  ├─ /internal/grant, /internal/grant-revoke   → app unlocked at once
  │   + queued for the VM puller
  ├─ /internal/member-title                    → queued (grant/remove)
  ├─ /internal/esim/add                       → queued
  ├─ /internal/subscribers, /internal/stats, /internal/status,
  │  /internal/member-titles, /internal/member-joins,
  │  /internal/members, /internal/grant-status, /internal/queue-status
  └─ /internal/subscriber-snapshot, /internal/grants/pending,
     /internal/grants/ack, /internal/grant-token/revoke
        │ (X-Internal-Secret)
        ▼
VM puller (payment-watcher/grant_pull.py, --loop 60)
  ├─ applies grants (grant.py), revokes (manual + paid),
  │  eSIM adds (esim_inventory, locked, duplicates rejected),
  │  titles (tg.py CLI: promoteChatMember all-False +
  │  setChatAdministratorCustomTitle "عضو مميز")
  ├─ notifies Khaled on Telegram per applied change (tg.py)
  └─ pushes snapshot (subscribers + eSIM summary + services +
     titled members) back to the hosted API
```

- **إزالة اللقب / Removing a title:** `promoteChatMember` بكل الصلاحيات
  `False` — وهي طريقة الإزالة الموثقة في Bot API
  ("Pass False for all boolean parameters to demote a user").
  لا حظر ولا إلغاء حظر (فذلك يُخرج العضو من الجروب).
  **Demote = promoteChatMember with all privileges False** (the Bot
  API's documented demote). No ban/unban (that would remove the
  member from the group).
- **منح اللقب / Granting a title:** ترقية بكل الصلاحيات `False` (عضو
  إداري بلا صلاحيات — يظهر اللقب بجانب اسمه ولا يستطيع فعل أي شيء
  إداري) + تعيين اللقب. قبلها يتحقق الساحب من حالة العضو الحالية
  (فإن كان إداريًا من قبل شخص آخر، يرفض بأمان).
  **Grant = promote all-False + set title.** The puller checks the
  member's current status first.
- **سجل الدخول / Join log:** البوت يكتب `bot/member_joins.jsonl`
  (سجل لكل انضمام، بدون بوتات وبدون المالك؛ تليجرام لا يعطي IP).
  **Join log:** the bot appends to `bot/member_joins.jsonl`.

---

## 5. النشر (للمطور — لا ينفذه البرنامج) / Deploy (developer only)

1. **السيرفر المستضاف (PythonAnywhere):**
   - ارفع `app/server/app.py` إلى `/home/cybercourses/courses-api/`.
   - ارفع `hidden_files/grant-tokens.json` إلى نفس المجلد باسم
     `hosted_grant_tokens.json` (يحتوي الهاشات فقط — آمن للنقل).
     Upload `hidden_files/grant-tokens.json` as
     `hosted_grant_tokens.json` next to `app.py` (hashes only).
   - Reload من لوحة PythonAnywhere.
   - تحقق: `curl https://cybercourses.pythonanywhere.com/health`
     ثم اختبار مصادقة الرمز (401 برمز خاطئ، 503 بدون إعداد).
2. **الساحب على الـ VM:**
   - انسخ `payment-watcher/grant-pull.service` إلى
     `/etc/systemd/system/` ثم:
     `systemctl daemon-reload && systemctl enable --now grant-pull`
   - تحقق: `systemctl is-active grant-pull` و
     `journalctl -u grant-pull -n 20`.
3. **أعد تشغيل سيرفر الـ API المحلي** ليأخذ نسخة `app.py` الجديدة
   (الخدمة `cyber-courses-api`).
4. **أعطِ خالد الرمز** (من `hidden_files/grant-exe-token`) في رسالة
   خاصة، وملف الـ `.exe` بعد بنائه.
   Give Khaled the token (from `hidden_files/grant-exe-token`) in a
   private message, plus the built `.exe`.
5. **البناء / Build the exe:**
   - GitHub Actions (الأساسي): أنشئ مستودعًا من مجلد `grant-exe/`
     وادفع `grant_gui.py` + `.github/workflows/build-grant-exe.yml`؛
     الـ Action يبني `TelecomServiceGrantTool.exe` ويرفعه كـ artifact.
     Create a repo from the `grant-exe/` folder and push; the Action
     builds the exe.
   - أو محليًا على ويندوز: `build.bat` (يحتاج Python 3.11+).
     Or locally on Windows: run `build.bat`.

---

## 6. عوائق معروفة (قبل التسليم) / Known blockers

1. **⛔ صلاحية إضافة المشرفين (الألقاب):** تم التحقق مباشرة
   (2026-11-26): البوت إداري في الجروب لكن
   `can_promote_members = false` — منح/سحب الألقاب **سيفشل** حتى
   يفعّل خالد الصلاحية من هاتفه: الجروب → الإعدادات → المشرفون →
   البوت `@cyber_courses_bot` → السماح بـ "إضافة مشرفين جدد".
   **Blocker (verified live):** the bot is an admin but
   `can_promote_members` is **false** — titles will fail until Khaled
   enables "Add new admins" for the bot in the group settings.
2. **لم يُنشر بعد:** النقاط 1–4 من قسم النشر أعلاه لم تُنفذ بعد —
   الـ `.exe` لم يُبنَ، والسيرفر لم يُحدَّث.
   **Not deployed yet:** the deploy steps above still need doing;
   no `.exe` has been built.

---

## 7. الاختبارات / Tests

```bash
cd telegram-courses/app/server && python3 -m unittest test_app
cd ../../payment-watcher && python3 test_grant.py && python3 test_grant_pull.py
cd ../grant-exe && xvfb-run -a python3 test_grant_gui.py
```

- `test_app.py`: 39 اختبارًا (نقاط النهاية الجديدة + القديمة).
- `test_grant.py`: 20 اختبارًا (أداة المنح CLI).
- `test_grant_pull.py`: 15 اختبارًا (الساحب: منح/إلغاء مدفوع/eSIM/ألقاب/إعادة 429/لقطة).
- `test_grant_gui.py`: 8 اختبارات (الواجهة + التبديل عربي/English + مخزن الرمز + حظر النطاقات).
- إجمالي الواجهات الجديدة: 39 + 20 + 15 + 8 = **82 اختبارًا، كلها ناجحة**.
