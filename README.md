# Egypt Post Discord Tracker

متابع شحنة البريد المصري `LT148565168SG` ويرسل Discord Embed منظم عند تغيّر الحالة أو ظهور حدث جديد. يعمل محليًا، أو كـGitHub Actions مجدول كل 30 دقيقة بدون سيرفر دائم.

## GitHub Actions — التشغيل المجاني

الـworkflow موجود في `.github/workflows/track.yml` ويعمل عند الدقيقة 17 و47 من كل ساعة، أو يدويًا من تبويب **Actions**. كل تشغيل مؤقت: يفحص الشحنة، يقارن `data/tracker.db`، يرسل Discord عند وجود تغيير، ثم يحفظ قاعدة البيانات في commit جديد.

الـrepository الموصى به Private. على GitHub أضف Repository Secrets التالية من **Settings → Secrets and variables → Actions**:

- `DISCORD_WEBHOOK_URL`: رابط Discord Webhook.
- `EGYPTPOST_COOKIE`: قيمة Cookie الحالية من طلب المتصفح.

لا تضع هذه القيم في source files أو logs. الـworkflow يمررها للـprocess فقط.

للتجربة الفورية: افتح **Actions → Egypt Post Tracking → Run workflow**. الجدولة تعمل على UTC وقد تتأخر قليلًا تحت ضغط GitHub. لا يوجد ضمان أن التنفيذ يحدث في نفس الثانية.

## التشغيل المحلي

```bash
cp .env.example .env
python3 -m unittest discover -s tests -v
python3 -m tracker.app
# فحص واحد مثل GitHub Actions:
python3 -m tracker.app --once
```

## سلوك التغييرات

الرسائل تفرق بين `Shipment Status Update` و`New Tracking Event` و`Tracking Event Updated`. تغيير وقت أو مكان نفس الحدث ينتج fingerprint جديدًا ورسالة مستقلة. الرسائل تستخدم ألوانًا وthumbnails مختلفة حسب نوع التغيير.

## ملاحظة عن مصر Post

العميل يستخدم الطلب الفعلي إلى `https://egyptpost.gov.eg/ar-EG/TrackTrace/GetShipmentDetails?barcode=...` مع headers وCookie قابلة للتهيئة. إذا انتهت Cookie أو حُجب IP الخاص بـGitHub Actions، سيفشل التشغيل ويحافظ على آخر state بدون إرسال نتيجة وهمية. حدّث `EGYPTPOST_COOKIE` في Secrets عند الحاجة.
