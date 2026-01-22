# MT4 Bot Reverse Engineering System

نظام ذكي لاستنتاج الكود المصدري لبوت MT4 من خلال مراقبة سلوكه.

## 🎯 الهدف
استعادة كود MQ4 بنسبة 99% من خلال:
1. مراقبة شاشة MT4 بشكل مباشر
2. تحليل قرارات البوت (فتح/إغلاق صفقات، SL، TP)
3. ربط القرارات مع 50+ مؤشر فني
4. استنتاج المنطق وتوليد الكود

## 🏗️ البنية

```
mt4-reverse-engineer/
├── src/
│   ├── capture/          # التقاط شاشة MT4
│   ├── vision/           # تحليل الصورة بـ Claude Vision
│   ├── market/           # بيانات السوق والمؤشرات
│   ├── patterns/         # اكتشاف الأنماط
│   ├── generator/        # توليد كود MQ4
│   └── main.py           # نقطة البداية
├── data/
│   ├── screenshots/      # الصور الملتقطة
│   ├── trades/           # سجل الصفقات
│   └── analysis/         # نتائج التحليل
├── output/
│   └── generated_ea.mq4  # الكود المُولَّد
└── config.yaml           # الإعدادات
```

## 🚀 التشغيل

```bash
# تثبيت المتطلبات
pip install -r requirements.txt

# تشغيل المراقبة
python src/main.py --mode monitor

# تحليل البيانات المجمعة
python src/main.py --mode analyze

# توليد الكود
python src/main.py --mode generate
```

## ⚙️ الإعدادات

عدّل `config.yaml` حسب إعداداتك.
