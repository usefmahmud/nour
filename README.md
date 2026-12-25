# نور — Nour

خريطة جماعية لانقطاعات الكهرباء في مصر. الناس تبلّغ بضغطة: **«النور قطع»** أو **«النور رجع»** — والخريطة بتجمع البلاغات في مناطق (~١.٥ كم) وبتعرض الحالة والمدة التقديرية لكل منطقة.

![واجهة نور](docs/preview/home.png)

> اللقطات ببيانات تجريبية للعرض — قاعدة البيانات بتبدأ فاضية.

![الخريطة](docs/preview/map.png)

## التشغيل

```bash
cd nour
~/.hermes/tools/py3/bin/python -m pip install -r api/requirements.txt
NOUR_HOST=127.0.0.1 NOUR_PORT=8792 ~/.hermes/tools/py3/bin/python api/main.py
```

افتح `http://127.0.0.1:8792/`.

لـ«بلّغ عن موقعي» من موبايل حقيقي محتاج HTTPS:
```bash
NOUR_TLS_CERT=/path/cert.pem NOUR_TLS_KEY=/path/key.pem \
NOUR_HOST=0.0.0.0 NOUR_PORT=8792 ~/.hermes/tools/py3/bin/python api/main.py
```

## الاختبارات

```bash
~/.hermes/tools/py3/bin/python -m pytest -q api/test_api.py
```

## الـAPI

| Method | Path | الوصف |
|---|---|---|
| GET | `/api/health` | فحص الخدمة |
| GET | `/api/meta` | المحافظات + الحالات |
| POST | `/api/events` | بلاغ قطع/رجوع |
| GET | `/api/stats?hours=24` | انقطاعات حالية، مدة، تجمعات، آخر البلاغات |

مثال:

```bash
curl -X POST http://127.0.0.1:8792/api/events \
  -H 'Content-Type: application/json' \
  -d '{"lat":30.0444,"lon":31.2357,"status":"out","source":"map"}'
```

## الحساب

- كل البلاغات بتتجمّع في مناطق بـradius ≈ ١.٥ كم.
- الحالة = آخر بلاغ في المنطقة (`out` أو `back`).
- أول `out` يفتح عدّاد المدة، وأول `back` بعده يقفله؛ لو لسه `out` المدة بتزيد لحد دلوقتي.
- متوسط المدة = متوسط الانقطاعات المكتملة.

## Roadmap

- [ ] نشر عام HTTPS + دومين
- [ ] Rate limiting + anti-spam
- [ ] حد أدنى للبلاغات قبل إعلان «انقطاع مؤكد» (حاليًا بلاغ واحد يكفي)
- [ ] خريطة حرارية زمنية لكل محافظة
- [ ] PWA + مشاركة الخريطة وقت الانقطاع (بدون إنترنت؟ Datalayer?)
- [ ] ربط اختياري بـIoT plugs / UPS
- [ ] اختبارات E2E
- [ ] تصدير CSV/JSON

## الخصوصية

إحداثيات + حالة + وقت + ملاحظة اختيارية فقط. مفيش IP/User-Agent/حسابات/تتبّع. تفاصيل في [docs/privacy.md](docs/privacy.md).

## الترخيص

MIT — شوف [LICENSE](LICENSE).
