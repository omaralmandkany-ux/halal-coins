# halal-coins

أحكام العملات الرقمية من قناة **كريبتو إسلام** (https://t.me/CrypoIslam)، تُقرأ تلقائياً كل 6 ساعات وتُحفظ في `coins.json`.
تستخدمها إضافة "مؤشر العملات الحلال" لتلوين العملات في Binance و OKX.

- `fetch_crypoislam.py`: برنامج قراءة القناة
- `.github/workflows/update.yml`: التشغيل التلقائي
- `coins.json`: النتيجة (s = halal / haram / doubt)
- `extension/halal-coin-extension.zip`: الإضافة

للتشغيل يدوياً: Actions ← تحديث أحكام العملات ← Run workflow
