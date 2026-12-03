# Hospital Management System – Backend (FastAPI + PostgreSQL)

نظام إدارة مستشفيات متكامل – الباك إند باستخدام **FastAPI** و **PostgreSQL**.

## الميزات الرئيسية

### الأدوار (Roles) وبادئات الـ ID
| البادئة | المعنى              | Role              |
|---------|---------------------|-------------------|
| `a`     | إداري               | hospital_admin / super_admin |
| `d`     | طبيب / مساعد طبيب   | doctor / assistant_doctor |
| `s`     | مريض                | patient           |
| `o`     | موظف                | officer           |
| `w`     | حراسة               | ward              |
| `p`     | صيدلي               | pharmacist        |
| `r`     | سائق إسعاف          | driver            |

- رقم الهوية (national_id) يمكن استخدامه لحسابات متعددة (مريض + طبيب مثلاً) مع `account_type` مختلف.
- رقم `hospital_id_code` يُولَّد من النظام (مثل `s0000123456`).

### الوحدات
- **Super Admin**: إنشاء المستشفيات والصيدليات.
- **Hospital Admin**: الأقسام، العيادات، الطوابق، الغرف، الأسرة، تعيين الكوادر، الصلاحيات.
- **Mobile (Flutter)**: تسجيل مرضى، حجز مواعيد، نظام الدور، طوارئ إسعاف، صيدليات قريبة، إشعارات، موقع حي.
- **سيارات الإسعاف**: تتبع الموقع الحي، طلبات الطوارئ.
- **الصيدلية**: أدوية، طلبات، وصفات.
- **نظام الإشعارات والإنذار** من غرف التنظيم.

---

## البنية الهيكلية

```
hospital_backend/
├── app/
│   ├── api/
│   │   ├── v1/
│   │   │   ├── endpoints/
│   │   │   │   ├── auth.py          # تسجيل دخول / تسجيل
│   │   │   │   ├── hospitals.py     # Dashboard: مستشفيات + أقسام + عيادات + طوابق
│   │   │   │   ├── users.py         # إنشاء كوادر + تحديث بروفايل
│   │   │   │   ├── mobile.py        # واجهات تطبيق الموبايل
│   │   │   │   └── ambulance.py     # سيارات الإسعاف والطوارئ
│   │   │   ├── deps.py              # Auth dependencies
│   │   │   └── router.py
│   │   ├── dashboard/               # (جاهز للتوسيع)
│   │   └── mobile/                  # (جاهز للتوسيع)
│   ├── core/                        # config + security
│   ├── db/                          # session + base
│   ├── models/                      # SQLAlchemy models
│   ├── schemas/                     # Pydantic
│   ├── services/                    # (business logic)
│   └── utils/                       # ID generator + barcode
├── alembic/                         # migrations
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

تم فصل منطق **الداشبورد** و**الموبايل** في routers منفصلة (`/hospitals`, `/users` vs `/mobile`).

---

## التشغيل السريع

### 1. باستخدام Docker (موصى به)

```bash
cd hospital_backend
cp .env.example .env
# عدّل SECRET_KEY في .env

docker compose up -d --build
```

- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432
- Redis: localhost:6379

### 2. محلياً بدون Docker

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# شغّل PostgreSQL ثم:
cp .env.example .env
# عدّل DATABASE_URL

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Alembic (migrations)

```bash
alembic revision --autogenerate -m "initial"
alembic upgrade head
```

---

## أمثلة API

### تسجيل مريض (موبايل)
```http
POST /api/v1/auth/register/patient
{
  "first_name": "أحمد",
  "last_name": "محمد",
  "phone": "0944123456",
  "password": "123456",
  "national_id": "12345678",
  "address": {
    "country": "Syria",
    "city": "Damascus",
    "street": "شارع الثورة",
    "landmark": "بجانب المسجد"
  }
}
```

### تسجيل دخول
```http
POST /api/v1/auth/login
{
  "hospital_id_code": "s0000123456",
  "password": "123456"
}
```
أو باستخدام رقم الهوية + نوع الحساب:
```json
{
  "national_id": "12345678",
  "password": "123456",
  "account_type": "patient"
}
```

### طلب إسعاف (طوارئ)
```http
POST /api/v1/mobile/emergency
Authorization: Bearer <token>
{
  "latitude": 33.5138,
  "longitude": 36.2765
}
```

### إنشاء مستشفى (Super Admin)
```http
POST /api/v1/hospitals
{
  "name_ar": "مستشفى دمشق",
  "name_en": "Damascus Hospital",
  "code": "DAM-01",
  "address": {
    "country": "Syria",
    "city": "Damascus",
    "latitude": 33.51,
    "longitude": 36.27
  }
}
```

---

## الخطوات التالية المقترحة

1. إضافة WebSocket للإشعارات الحية (إنذار + الدور).
2. رفع الصور (وصفات، هوية، وجه) مع storage.
3. نظام صلاحيات تفصيلي (RolePermission).
4. تقارير وإحصائيات للداشبورد.
5. تكامل خرائط Google / OpenStreetMap بشكل أعمق.
6. اختبارات (pytest).
7. Celery للمهام الخلفية (إشعارات قبل ساعة من الدور).

---

## ملاحظات

- اللغة مدعومة عربي/إنجليزي في الحقول (name_ar / name_en).
- الوضع الليلي/النهاري يُدار من جهة الفرونت إند (Flutter / Web).
- الخرائط: الحقول `latitude` / `longitude` جاهزة، والعنوان النصي منفصل.
- التوثيق: `verification_status` + `verification_method` (identity | face).

تم بناء الأساسيات بشكل قابل للتوسع. يمكنك البدء من هنا وإضافة الـ endpoints حسب الحاجة.