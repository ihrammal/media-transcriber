# Accessible Media Transcriber 1.4.1 — maintenance and update improvements

## English — 1.4.1

- Upgraded `av` from yanked 18.1.0 to 18.1.1 to fix a memory corruption bug
  when decoding audio with custom channel layouts.
- Automatic updates now download the installer in-app, verify its SHA-256
  fingerprint before launching it, skip `_QA` installer assets, and retry
  after offline launches instead of waiting 24 hours.

## العربية — 1.4.1

- ترقية مكتبة `av` من الإصدار المسحوب 18.1.0 إلى 18.1.1 لإصلاح خلل في الذاكرة
  عند فك ترميز الصوت بتخطيطات قنوات مخصصة.
- أصبحت التحديثات التلقائية تنزّل برنامج التثبيت داخل التطبيق وتتحقق من بصمة
  SHA-256 قبل تشغيله، وتتجاهل ملفات الاختبار `_QA`، وتعيد المحاولة بعد البدء
  دون اتصال بالإنترنت بدلًا من الانتظار 24 ساعة.

---

# Accessible Media Transcriber 1.4.0 — Pro edition

## English — 1.4.0

Everything in the free edition stays free. New in 1.4.0 is an optional Pro edition in the same program, with a 14-day free trial. All Pro items are in the new Pro menu (Alt+P); in the free edition each one explains itself and offers the trial.

- Export to more formats (Ctrl+Shift+F): WebVTT, Word (.docx) with a Title heading, accessible HTML transcript, CSV and JSON, together with SRT and text, several at once.
- Find and replace (Ctrl+F, Ctrl+H, F3, Shift+F3); the found line is read aloud and Replace all never changes timestamps.
- Glossary and automatic corrections (Ctrl+Shift+K) for names and terms, used by local Whisper and the cloud engines.
- Shift all timings (Ctrl+J), and line length with splitting of long captions (Ctrl+L).
- Caption style for rendered video (Ctrl+Shift+O): size, colour, background and position.
- Caption check and statistics (Ctrl+Shift+I): reading speed, duration, line length and overlap.
- Batch transcription applies corrections and saves the chosen Pro formats.
- Pro licence and trial window (Ctrl+F12): licence status, 14-day trial, key activation by paste or file, purchase. Keys are checked offline.
- Fixes: download progress for Medium, Large v3 and Turbo models; the per-session working folder is removed on exit; Open Output Folder no longer crashes when Windows cannot open the folder; the HTML guide opens in Arabic for the Arabic interface; clearer focus outlines on text boxes and number fields.

## العربية — 1.4.0

كل ما في الإصدار المجاني يبقى مجانيًا. الجديد في 1.4.0 إصدار احترافي اختياري داخل البرنامج نفسه مع فترة تجريبية مجانية لمدة 14 يومًا. توجد كل العناصر الاحترافية في قائمة احترافي الجديدة (Alt+P)، وفي الإصدار المجاني يشرح كل عنصر نفسه ويعرض الفترة التجريبية.

- التصدير إلى صيغ إضافية (Ctrl+Shift+F): ‏WebVTT ومستند Word بعنوان ونص HTML ميسّر وCSV وJSON، إلى جانب SRT والنص، بعدة صيغ معًا.
- البحث والاستبدال (Ctrl+F وCtrl+H وF3 وShift+F3)؛ يُقرأ السطر الذي وُجدت فيه النتيجة، ولا يغيّر «استبدال الكل» التوقيتات.
- مسرد المصطلحات والتصحيحات التلقائية (Ctrl+Shift+K) للأسماء والمصطلحات، يستخدمه Whisper المحلي والمحركات السحابية.
- إزاحة كل التوقيتات (Ctrl+J)، وطول الأسطر مع تقسيم النصوص الطويلة (Ctrl+L).
- نمط النصوص في الفيديو المُنتَج (Ctrl+Shift+O): الحجم واللون والخلفية والموضع.
- فحص النصوص المصاحبة وإحصاءاتها (Ctrl+Shift+I): سرعة القراءة والمدة وطول السطر والتداخل.
- تفريغ مجموعة ملفات يطبّق التصحيحات ويحفظ الصيغ الاحترافية المختارة.
- نافذة الرخصة الاحترافية والفترة التجريبية (Ctrl+F12): حالة الترخيص والفترة التجريبية والتفعيل باللصق أو من ملف والشراء. يجري التحقق من المفاتيح دون اتصال.
- إصلاحات: تقدّم تنزيل نماذج Medium وLarge v3 وTurbo؛ حذف مجلد العمل المؤقت عند الخروج؛ لم يعد فتح مجلد الإخراج يتسبب في توقف البرنامج؛ يفتح الدليل بالعربية مع الواجهة العربية؛ حدود تركيز أوضح لمربعات النص والأرقام.

---

# Previous release: Accessible Media Transcriber 1.3.1

## English — 1.3.1

- Maintenance release: Settings no longer puts keyboard focus on unnamed scroll groups. Each page has a translated name and clearer keyboard instructions. The startup checkbox explicitly says it checks for updates in both languages.

- Renamed the app to reflect audio and video transcription. Existing profile and executable names remain compatible with previous installations.
- Audio and video selection share English and Arabic terminology. Audio can be exported as text/subtitles or rendered as a captioned video with a plain background.
- Accessibility options live in Preferences; Ctrl+Shift+A opens that page directly without a duplicate menu.
- Express installation uses the default folder, Start menu shortcut and Base model. Custom installation offers a destination, optional Start menu/desktop shortcuts, and Tiny, Base, Small or API-only setup.
- Preferences offer offline model selection and cloud provider/model selection with API keys.
- Help → Report a Problem now offers email to iman.rammal@gmail.com, copying the address, and GitHub reporting. Email opens a draft for the user to review and send.
- Welcome and farewell panels close within three seconds and have saved opt-out checkboxes, both in the panels and in Preferences. Their delayed focus helper respects a user interacting with the checkbox.
- Clean exits skip the extra confirmation; unsaved transcripts and active tasks still require confirmation.
- Added batch transcription, transcript recovery, and adjustable interface text size.
- Automated regression checks and local recording trials cover transcription and captioned-video rendering. Comparison reports also cover Whisper Small and Qwen3-ASR 0.6B. These are exploratory results without human reference transcripts, not an accuracy benchmark; retain Whisper as the offline default.
- Screen-reader verification status and remaining manual checks are recorded in ACCESSIBILITY_REVIEW.md.

## العربية — 1.3.1

- إصدار إصلاحات: لم يعد التنقل بلوحة المفاتيح يتوقف على مجموعات تمرير غير مسماة في التفضيلات. لكل صفحة اسم مترجم وتعليمات تنقل أوضح، ويذكر خيار بدء التشغيل صراحةً التحقق من وجود تحديثات.

- أصبح اسم التطبيق «مفرّغ الوسائط الميسّر» ليشمل تفريغ الصوت والفيديو، مع الحفاظ على توافق الإعدادات السابقة.
- وُحّدت المصطلحات في الواجهتين، ويمكن تصدير الصوت كنص أو تسميات توضيحية، أو إنشاء فيديو بالتسميات على خلفية بسيطة.
- جُمعت خيارات إمكانية الوصول في التفضيلات، ويفتحها الاختصار Ctrl+Shift+A مباشرة دون قائمة مكررة.
- يختار التثبيت السريع المجلد الافتراضي واختصار قائمة ابدأ ونموذج Base. يتيح التثبيت المخصص اختيار المجلد والاختصارات ونموذج Tiny أو Base أو Small، أو العمل بمفاتيح API فقط.
- يمكن اختيار النموذج المحلي أو مزوّد الخدمة السحابية ونموذجه من التفضيلات.
- يتيح خيار «الإبلاغ عن مشكلة» مراسلة iman.rammal@gmail.com أو نسخ العنوان أو الإبلاغ عبر GitHub. يفتح البريد مسودة ليراجعها المستخدم ويرسلها بنفسه.
- تختفي رسالتا الترحيب والوداع خلال ثلاث ثوانٍ، ويمكن تعطيلهما وحفظ الاختيار.
- أُضيف التفريغ الدفعي واستعادة النصوص غير المكتملة وتكبير نص الواجهة.
- نجح ١٥٤ اختبارًا آليًا، ويشمل التحقق المحلي تفريغ تسجيلات صوت وفيديو وإنشاء فيديو بالنصوص المصاحبة منها. تظل Whisper الخيار المحلي الافتراضي؛ فالمقارنة الاستكشافية مع Qwen لا تكفي لإثبات تفوّقه دون نصوص مرجعية بشرية واختبار التوقيت.

---

# Previous release: Accessible Video Transcriber 1.3.0

## English

- Bundled multilingual Whisper Tiny, Base and Small for local transcription without API keys or a model download.
- Migrated to PySide6; third-party LGPL rights remain independent of app terms.

- All preferences now share one window with General, Speech and translation,
  API keys, and Accessibility tabs. Open it with Ctrl+, or use Ctrl+Shift+A to
  open its Accessibility page.
- Use Left/Right Arrow while focused on the tabs, or Ctrl+Tab and
  Ctrl+Shift+Tab from any page. Tab and Shift+Tab move between controls.
- Turn off **Read control hints and details** to reduce screen-reader verbosity.
  Control names, values, errors and completion messages remain available.
  Hints stay enabled by default for existing users.
- General preferences include interface language, timestamps and automatic
  update checking. Accessibility includes contrast, focus visibility,
  simplified layout, progress announcements and sounds.
- API-key test results are announced once in the result dialog.
- English and Arabic labels and right-to-left settings layout are supported.
- Arabic mode now refreshes group and menu descriptions when switching languages,
  translates welcome/farewell and update dialogs, and uses «إمكانية الوصول»
  consistently. Qt standard dialog buttons also use Arabic.
- Updated the English and Arabic user agreements to application version 1.3.0,
  corrected the Arabic author name, and linked the full agreement from Help.
- Added LinkedIn and Instagram contact links; removed phone and WhatsApp references.
- Fixed a packaged Qt startup failure caused by an incompatible bundled ICU DLL.

Install the attached AccessibleVideoTranscriber_Setup_1.3.0.exe. Existing
preferences are retained. Version 1.2 users can choose Help > Check for Updates
(Ctrl+U); automatic checks follow the saved startup preference.

## العربية

- يتضمن المثبّت نماذج Whisper Tiny وBase وSmall متعددة اللغات للتفريغ المحلي دون مفاتيح API أو تنزيل نموذج.
- انتقل التطبيق إلى PySide6، مع الحفاظ على الحقوق التي تمنحها تراخيص المكوّنات التابعة لأطراف ثالثة.

- جُمعت التفضيلات في نافذة واحدة تضم علامات التبويب: عام، والتفريغ والترجمة،
  ومفاتيح API، وإمكانية الوصول. افتحها باستخدام Ctrl+, أو افتح صفحة إمكانية
  الوصول باستخدام Ctrl+Shift+A.
- تنقل بين علامات التبويب بالسهمين الأيسر والأيمن عند التركيز عليها، أو
  باستخدام Ctrl+Tab وCtrl+Shift+Tab من أي صفحة. استخدم Tab وShift+Tab للتنقل
  بين عناصر التحكم.
- أوقف خيار «قراءة تلميحات عناصر التحكم وتفاصيلها» لتقليل المعلومات التي
  يقرؤها قارئ الشاشة. تبقى أسماء العناصر والقيم والأخطاء ورسائل اكتمال المهام
  متاحة. التلميحات مفعّلة افتراضيًا.
- تشمل الإعدادات العامة لغة الواجهة والطوابع الزمنية والتحقق التلقائي من
  التحديثات، وتشمل إعدادات الوصول التباين والتركيز والتخطيط المبسط وإعلانات
  التقدم والأصوات.
- تظهر نتائج اختبار مفاتيح API مرة واحدة في مربع النتيجة.
- صُححت الأسماء والأوصاف عند تبديل لغة الواجهة، وتُرجمت رسائل الترحيب والوداع
  والتحديثات وأزرار مربعات الحوار إلى العربية، ووُحّد مصطلح «إمكانية الوصول».
- حُدثت اتفاقية المستخدم إلى إصدار التطبيق 1.3.0، وصُحح اسم المؤلف، وأضيفت
  روابط لينكدإن وإنستغرام، وأزيلت معلومات الهاتف وواتساب.
- أُصلح خلل كان يمنع النسخة المجمعة من بدء التشغيل.

ثبّت الملف AccessibleVideoTranscriber_Setup_1.3.0.exe المرفق. تُحفظ التفضيلات
الحالية. للتحقق من التحديثات استخدم قائمة المساعدة أو Ctrl+U.
