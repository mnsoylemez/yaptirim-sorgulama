# Yaptırım Listesi Sorgulama Aracı

ABD (OFAC SDN) ve Avrupa Birliği yaptırım listelerinde isim/firma araması yapan bir masaüstü uygulamadır.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License](https://img.shields.io/badge/Lisans-MIT-green)

## Amaç

Uluslararası ticaret ve finans alanında çalışan kurum ve kişilerin, karşı tarafın yaptırım listelerinde olup olmadığını hızlıca kontrol edebilmesi için geliştirilmiştir. Araç, halka açık resmi veri kaynaklarını kullanır.

## Veri Kaynakları

| Kaynak | Kurum | Format |
|--------|-------|--------|
| [OFAC SDN Listesi](https://www.treasury.gov/ofac/downloads/sdn.csv) | ABD Hazine Bakanlığı | CSV |
| [AB Konsolidasyon Listesi](https://webgate.ec.europa.eu/fsd/fsf) | Avrupa Komisyonu | XML |

Listeler, uygulama her açıldığında güncel olarak indirilir.

## Özellikler

- Tkinter tabanlı masaüstü arayüz
- OFAC ve AB listelerinde eş zamanlı arama
- Bulanık eşleşme desteği (fuzzy matching) — yazım farkları ve kısaltmaları yakalar
- Ayarlanabilir benzerlik eşiği
- Kaynak bazlı filtreleme (yalnızca OFAC, yalnızca AB veya her ikisi)
- Sonuçlar tabloda renk kodlarıyla gösterilir (kırmızı: tam eşleşme, sarı: bulanık)

## Kurulum

Python 3.8 veya üzeri gereklidir.

```bash
git clone https://github.com/mnsoylemez/yaptirim-sorgulama.git
cd yaptirim-sorgulama
pip install -r requirements.txt
```

## Gerekli Kütüphaneler

```
requests
pandas
thefuzz
python-Levenshtein
lxml
```

Bu kütüphaneler `requirements.txt` dosyasında tanımlıdır.

## Kullanım

```bash
python yaptirim_sorgulama.py
```

Uygulama açıldığında listeleri otomatik indirir. İndirme tamamlandıktan sonra arama kutusuna isim veya firma adı yazıp "Sorgula" butonuna basmanız yeterlidir.

## Ekran Görüntüsü

```
┌─────────────────────────────────────────────────────┐
│  Yaptırım Listesi Sorgulama Aracı  |  OFAC + AB    │
├─────────────────────────────────────────────────────┤
│  Firma / Şahıs Adı: [_______________] [Sorgula]    │
│  Benzerlik Eşiği:   [80]   ☑ OFAC  ☑ AB           │
├─────────────────────────────────────────────────────┤
│  Kaynak    │ İsim         │ Tip │ Benzerlik │ ...   │
│  OFAC(ABD) │ EXAMPLE CORP │ -1  │ 100       │ TAM   │
└─────────────────────────────────────────────────────┘
```

## Sınırlamalar

- Bu araç yalnızca bilgi amaçlıdır. Resmi uyumluluk süreçlerinin yerini almaz.
- Eşleşme sonuçları, resmi kurumların kendi sorgulama araçlarından doğrulanmalıdır:
  - OFAC: https://sanctionssearch.ofac.treas.gov/
  - AB: https://www.sanctionsmap.eu/
- Bulanık eşleşme, benzer ancak farklı isimleri de döndürebilir. Sonuçlar dikkatle değerlendirilmelidir.
- İnternet bağlantısı gereklidir.

## Lisans

MIT
