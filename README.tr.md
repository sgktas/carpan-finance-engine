# Çarpan Finance Engine

Banka tahsilatlarını faturalarla karşılaştırır ve her satır için gerekçeli bir Excel raporu üretir. Varsayılan olarak çevrimdışı çalışır. Bankaya bağlanmaz, muhasebe kaydı oluşturmaz.

## Windows’ta örneği deneyin

Python 3.11 veya üstüyle proje klasöründe çalıştırın.

```powershell
py -3 -m pip install -r requirements.txt
py -3 engine.py examples/bank.csv examples/invoices.csv rapor.xlsx
py -3 engine.py examples/bank.csv examples/invoices.csv kontrol.xlsx --ask "İnceleme bekleyenleri göster"
py -3 -m unittest -v
```

Her denemede yeni bir çıktı adı verin. Örnekler yapaydır. 7 hareketten 1 tanesi eşleşme önerisi alır. Kalan 6 hareket ve 4 fatura incelenmelidir.

## Kendi dosyanızı hazırlayın

- Banka dosyasında İşlem No, Referans, Tutar ve Para Birimi sütunlarını kullanın. Fatura dosyasında Fatura No, Tutar ve Para Birimi yeterlidir.
- Referans alanına tek başına fatura numarasını yazın. Numaraları baştaki sıfırları koruyacak şekilde metin olarak saklayın.
- Her dosya tek sayfalı, formülsüz XLSX veya UTF-8 CSV olmalıdır. Her çalıştırmada tek firmaya ait, güvendiğiniz dosyaları kullanın.
- TRY, USD, EUR ve GBP cinsinden pozitif tahsilatlar desteklenir. 1.250,00 geçerlidir. 1.250 belirsiz olduğu için incelemeye ayrılır. Kısmi ödeme, iade ve kur dönüşümü kapsam dışıdır.

## Raporu okuyun

**Summary** tüm satırların sayısını, **Bank** hareketleri ve gerekçelerini, **Unmatched invoices** öneri verilmeyen faturaları gösterir. Öneri verilmeyen fatura için doğrudan ödenmedi sonucu çıkarılamaz.

| Gerekçe | Anlamı |
| --- | --- |
| unique_exact_match | Tekil referans, para birimi ve tutar aynı. İnsan kontrolü gerekir. |
| repeated_payment_reference | Aynı referans birden fazla harekette var. |
| missing_or_duplicate_id | Banka işlem numarası eksik veya tekrar ediyor. |
| duplicate_invoice | Aynı fatura numarası birden çok satırda bulunuyor. |
| amount_mismatch / currency_mismatch | Tutar veya para birimi farklı. |
| missing_reference / invoice_not_found | Referans boş veya fatura bulunamadı. |
| invalid_amount / unsupported_currency | Tutar geçersiz veya para birimi desteklenmiyor. |

Yerel metin sınıflandırıcısı kısa Türkçe ve İngilizce isteklerden rapor görünümünü seçer. Belirsiz sütun başlıkları için öneri sunabilir. Tutar ve eşleşme kararlarını açık kurallar belirler. Tüm satırları görmek için ilk komutu veya `--view all` seçeneğini kullanın.

## İsteğe bağlı Otomasyon Stüdyosu

Yalnız `--studio` seçeneği dış servislere bağlanır. Ortam değişkenlerinde `OPENAI_API_KEY`, yapılandırılmış yanıtı destekleyen bir `OPENAI_MODEL` ve `TYPESAFE_API_KEY` tanımlayın. İsteğe bağlı `TYPESAFE_MODEL` değeri varsayılan olarak `jev-latest` olur. Anahtarları proje dosyalarına yazmayın.

```powershell
py -3 engine.py examples/bank.csv examples/invoices.csv denetim.xlsx --studio "Yalnızca para birimi uyuşmayanları göster"
```

OpenAI 12 hazır filtreden birini önerir veya isteği reddeder. Jev hem talebe uygunluğu hem de yalnızca rapor istendiğini denetler. İki kontrolde de kabul olasılığı ve güven değeri en az 0,85 olmalıdır. Denetim başarısız olursa işlem durur. Sonucu raporun Summary sayfasından kontrol edin. Modelin ürettiği kod çalıştırılmaz.

Her iki sağlayıcıya yazdığınız talebin tamamı ve sabit görev bilgileri, Jev’e ayrıca filtre önerisi gider. Talebe müşteri bilgisi veya sır yazmayın. Komut geçmişi metni saklayabilir. Dosya yolları ve satırlar otomatik gönderilmez. API kullanımı ücretli olabilir. Örnek dosyalarda B05 satırını görmek için ücretsiz ve çevrimdışı karşılığı `--view currency_mismatch` seçeneğidir.

Servis bağlantıları sahte yanıtlarla sınandı. Gerçek API çağrısı doğrulanmadı.

Bu deneysel açık kaynak motor, ticari Çarpan Finance web uygulamasından bağımsızdır. [AGPLv3 lisansı](LICENSE) yalnızca bu depodaki proje için geçerlidir.
