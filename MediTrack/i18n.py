"""Language support for the MediTrack GUI (English <-> Arabic).
English text is the key; Arabic is looked up when the language is "ar".
The choice is remembered in settings.json next to this file."""
import json
from pathlib import Path

SETTINGS = Path(__file__).with_name("settings.json")
lang = "en"

AR = {
    # sign in
    "Your medication and health, in one place.": "أدويتك وصحتك في مكان واحد.",
    "Track every dose": "تابع كل جرعة",
    "Log your vital signs": "سجّل قياساتك الحيوية",
    "Keep your medical record": "احتفظ بسجلك الطبي",
    "Create an account": "إنشاء حساب",
    "Sign in": "تسجيل الدخول",
    "Email": "البريد الإلكتروني",
    "Password": "كلمة المرور",
    "Full name": "الاسم بالكامل",
    "Create account": "إنشاء الحساب",
    "I already have an account": "لدي حساب بالفعل",
    # navigation
    "Dashboard": "الرئيسية",
    "Medications": "الأدوية",
    "Vitals": "القياسات",
    "Medical record": "السجل الطبي",
    "Profile": "الملف الشخصي",
    "Sign out": "تسجيل الخروج",
    # dashboard
    "Good morning": "صباح الخير",
    "Good evening": "مساء الخير",
    "+ Add medication": "+ إضافة دواء",
    "Today's doses": "جرعات اليوم",
    "{n} remaining": "المتبقي: {n}",
    "Adherence": "الالتزام",
    "Recorded doses, 7 days": "الجرعات المسجلة، 7 أيام",
    "Active medications": "الأدوية الحالية",
    "Current schedules": "الجداول الجارية",
    "Next pending": "الجرعة القادمة",
    "Nothing pending": "لا توجد جرعات معلّقة",
    "Today's schedule": "جدول اليوم",
    "No doses today. Add a medication to start.": "لا توجد جرعات اليوم. أضف دواءً للبدء.",
    "Missed": "فائتة",
    "Skip": "تخطّي",
    "Taken ✓": "تم ✓",
    "Taken": "تم تناولها",
    "Pending": "قيد الانتظار",
    "Skipped": "تم تخطيها",
    "Glucose · last readings (mg/dL)": "السكر · آخر القراءات (mg/dL)",
    "No glucose readings yet": "لا توجد قراءات سكر بعد",
    "Latest vitals": "آخر القياسات",
    "Blood pressure": "ضغط الدم",
    "Glucose": "السكر",
    "Pulse": "النبض",
    "Weight (kg)": "الوزن (كجم)",
    # medications
    "Medication name": "اسم الدواء",
    "Dose (e.g. 500 mg)": "الجرعة (مثال: 500 ملجم)",
    "Frequency": "التكرار",
    "Times (08:00, 20:00)": "المواعيد (08:00, 20:00)",
    "Start date (YYYY-MM-DD)": "تاريخ البداية (YYYY-MM-DD)",
    "End date (optional)": "تاريخ النهاية (اختياري)",
    "Add medication": "إضافة دواء",
    "Medication": "الدواء",
    "Dose": "الجرعة",
    "Times": "المواعيد",
    "Start": "البداية",
    "End": "النهاية",
    "Status": "الحالة",
    "Upcoming": "قادم",
    "Completed": "منتهي",
    "Active": "نشط",
    "Stop selected": "إيقاف المحدد",
    "Select a medication first.": "اختر دواءً أولاً.",
    "Stop it after today? History is kept.": "إيقافه بعد اليوم؟ السجل السابق يبقى محفوظاً.",
    # vitals
    "Systolic (mmHg)": "الانقباضي (mmHg)",
    "Diastolic (mmHg)": "الانبساطي (mmHg)",
    "Glucose (mg/dL)": "السكر (mg/dL)",
    "Pulse (bpm)": "النبض (نبضة/د)",
    "Save reading": "حفظ القراءة",
    "Date": "التاريخ",
    "Weight": "الوزن",
    # medical record
    "Condition": "الحالة المرضية",
    "Diagnosis date (optional)": "تاريخ التشخيص (اختياري)",
    "Doctor notes": "ملاحظات الطبيب",
    "Attachment path": "مسار المرفق",
    "Attachment": "المرفق",
    "Save record": "حفظ السجل",
    "Attach a file": "إرفاق ملف",
    # profile
    "Age": "العمر",
    "Gender": "النوع",
    "Female": "أنثى",
    "Male": "ذكر",
    "Other": "آخر",
    "Save changes": "حفظ التغييرات",
    "Saved.": "تم الحفظ.",
    # messages coming from the back end
    "Please fill all required fields": "من فضلك املأ كل الحقول المطلوبة",
    "Password must be at least 8 characters": "كلمة المرور يجب ألا تقل عن 8 أحرف",
    "Age must be between 1 and 129": "العمر يجب أن يكون بين 1 و129",
    "Age must be a whole number.": "العمر يجب أن يكون رقماً صحيحاً.",
    "Gender must be Male, Female, or Other": "النوع يجب أن يكون ذكر أو أنثى أو آخر",
    "Email already exists": "البريد الإلكتروني مستخدم بالفعل",
    "Email not found": "البريد الإلكتروني غير موجود",
    "Incorrect password": "كلمة المرور غير صحيحة",
    "User not found": "المستخدم غير موجود",
    "Please enter numbers only.": "من فضلك أدخل أرقاماً فقط.",
    "Please enter finite numbers.": "من فضلك أدخل أرقاماً صالحة.",
    "Enter both systolic and diastolic, or neither.": "أدخل الانقباضي والانبساطي معاً، أو اتركهما فارغين.",
    "Enter at least one measurement.": "أدخل قياساً واحداً على الأقل.",
    "Systolic must be higher than diastolic.": "الانقباضي يجب أن يكون أعلى من الانبساطي.",
    "Blood pressure is out of range.": "قيمة الضغط خارج النطاق المسموح.",
    "Glucose must be between 0 and 2000.": "السكر يجب أن يكون بين 0 و2000.",
    "Pulse must be between 20 and 300.": "النبض يجب أن يكون بين 20 و300.",
    "Weight must be between 0 and 700.": "الوزن يجب أن يكون بين 0 و700.",
    "Pressure and pulse must be whole numbers.": "الضغط والنبض يجب أن يكونا أرقاماً صحيحة.",
    "Measurement not found.": "القياس غير موجود.",
    "Medication name is required.": "اسم الدواء مطلوب.",
    "Start date must be YYYY-MM-DD.": "تاريخ البداية يجب أن يكون بصيغة YYYY-MM-DD.",
    "End date must be YYYY-MM-DD.": "تاريخ النهاية يجب أن يكون بصيغة YYYY-MM-DD.",
    "Diagnosis date must be YYYY-MM-DD.": "تاريخ التشخيص يجب أن يكون بصيغة YYYY-MM-DD.",
    "End date cannot be before start date.": "تاريخ النهاية لا يمكن أن يسبق تاريخ البداية.",
    "Times must look like 08:00, 20:00": "المواعيد يجب أن تكون بصيغة 08:00, 20:00",
    "Enter at least one time.": "أدخل موعداً واحداً على الأقل.",
    "Times must be unique.": "المواعيد يجب ألا تتكرر.",
    "Active schedule not found.": "الجدول الجاري غير موجود.",
    "Active medication dose not found.": "الجرعة غير موجودة أو غير نشطة.",
    "Condition is required.": "الحالة المرضية مطلوبة.",
    "Check the database folder and file names.": "تأكد من فولدر الداتابيز وأسماء الملفات.",

    # --- added: accounts ---
    "Confirm password": "تأكيد كلمة المرور",
    "Age (optional)": "العمر (اختياري)",
    "Gender (optional)": "النوع (اختياري)",
    "Passwords do not match.": "كلمتا المرور غير متطابقتين.",
    "Please enter a valid email address": "من فضلك أدخل بريداً إلكترونياً صحيحاً",
    "Name or email is too long.": "الاسم أو البريد طويل جداً.",
    "Incorrect email or password": "البريد الإلكتروني أو كلمة المرور غير صحيحة",
    "Too many failed attempts. Try again in a few minutes.": "محاولات فاشلة كثيرة. جرّب بعد بضع دقائق.",
    "Change password": "تغيير كلمة المرور",
    "Current password": "كلمة المرور الحالية",
    "New password": "كلمة المرور الجديدة",
    "Confirm new password": "تأكيد كلمة المرور الجديدة",
    "Current password is incorrect": "كلمة المرور الحالية غير صحيحة",
    "The new password must be different from the current one.": "كلمة المرور الجديدة يجب أن تختلف عن الحالية.",
    "Password changed.": "تم تغيير كلمة المرور.",
    "Delete account": "حذف الحساب",
    "Delete my account": "حذف حسابي",
    "Enter your password to delete your account and all its data. This cannot be undone.": "أدخل كلمة المرور لحذف حسابك وكل بياناتك. لا يمكن التراجع عن ذلك.",
    "Delete your account and all your data for good?": "حذف حسابك وكل بياناتك نهائياً؟",
    # --- added: general ---
    "Save": "حفظ",
    "Cancel": "إلغاء",
    "Edit selected": "تعديل المحدد",
    "Delete selected": "حذف المحدد",
    "Select an item first.": "اختر عنصراً أولاً.",
    "That item already exists.": "هذا العنصر موجود بالفعل.",
    "Some of the data is not valid. Please check your entries.": "بعض البيانات غير صالحة. راجع ما أدخلته.",
    "Last 7 days": "آخر 7 أيام",
    "Ends today": "ينتهي اليوم",
    "Stopped": "متوقف",
    "Stop this medication now? History is kept.": "إيقاف هذا الدواء الآن؟ السجل يتم الاحتفاظ به.",
    # --- added: medications ---
    "Edit medication": "تعديل الدواء",
    "Delete this medication and its dose history? This cannot be undone.": "حذف هذا الدواء وسجل جرعاته؟ لا يمكن التراجع عن ذلك.",
    "Not started yet, so it was removed.": "لم يبدأ بعد، لذلك تم حذفه.",
    "Schedule not found.": "الجدول غير موجود.",
    "Medication name must be 255 characters or fewer.": "اسم الدواء يجب ألا يزيد عن 255 حرفاً.",
    "Dose must be 100 characters or fewer.": "الجرعة يجب ألا تزيد عن 100 حرف.",
    "Frequency must be 100 characters or fewer.": "التكرار يجب ألا يزيد عن 100 حرف.",
    "Status must be Taken, Missed or Skipped.": "الحالة يجب أن تكون تم أو فائتة أو تخطّي.",
    "You can't mark a future dose as missed.": "لا يمكن تسجيل جرعة قادمة كفائتة.",
    "It is too early to mark this dose as taken.": "الوقت مبكر جداً لتسجيل هذه الجرعة كمتناولة.",
    # --- added: vitals ---
    "Date & time (optional, YYYY-MM-DD HH:MM)": "التاريخ والوقت (اختياري، YYYY-MM-DD HH:MM)",
    "Edit reading": "تعديل القراءة",
    "Delete the selected reading? This cannot be undone.": "حذف القراءة المحددة؟ لا يمكن التراجع عن ذلك.",
    "Date and time must look like YYYY-MM-DD HH:MM.": "التاريخ والوقت يجب أن يكونا بصيغة YYYY-MM-DD HH:MM.",
    "Date and time cannot be in the future.": "التاريخ والوقت لا يمكن أن يكونا في المستقبل.",
    # --- added: medical records ---
    "Edit record": "تعديل السجل",
    "Open attachment": "فتح المرفق",
    "Delete the selected record? This cannot be undone.": "حذف السجل المحدد؟ لا يمكن التراجع عن ذلك.",
    "Record not found.": "السجل غير موجود.",
    "Condition must be 255 characters or fewer.": "الحالة يجب ألا تزيد عن 255 حرفاً.",
    "Doctor notes must be 10000 characters or fewer.": "ملاحظات الطبيب يجب ألا تزيد عن 10000 حرف.",
    "Attachment must be 1000 characters or fewer.": "المرفق يجب ألا يزيد عن 1000 حرف.",
    "Attachment file not found.": "ملف المرفق غير موجود.",
    "Attachment is larger than 25 MB.": "المرفق أكبر من 25 ميجابايت.",
}

WEEKDAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
AR_TO_EN = {v: k for k, v in AR.items()}


def load_language():
    global lang
    try:
        saved = json.loads(SETTINGS.read_text(encoding="utf-8")).get("lang")
        lang = saved if saved in ("en", "ar") else "en"
    except (OSError, ValueError):
        lang = "en"


def set_language(code):
    global lang
    lang = code
    try:
        SETTINGS.write_text(json.dumps({"lang": code}), encoding="utf-8")
    except OSError:
        pass  # not being able to remember the choice is not an error


def tr(text):
    """Translate a known English text; anything else (user data) is returned as is."""
    if lang == "ar" and isinstance(text, str):
        return AR.get(text, text)
    return text


def to_english(text):
    """Turn a displayed Arabic option (e.g. a gender) back into the stored English value."""
    return AR_TO_EN.get(text, text)


def long_date(d):
    if lang == "ar":
        return f"{WEEKDAYS_AR[d.weekday()]}، {d.day} {MONTHS_AR[d.month - 1]}"
    return d.strftime("%A, %d %B")


load_language()
