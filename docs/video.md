# İmece: 90 saniyelik video senaryosu

Kural: yalnızca gerçekten çalışan şey söylenir ve manşet iddia ("hilecinin teminatı zincirde yanıyor")
ekranda görünür. Kayıt: 1080p, ekranda dashboard ve worker terminali; explorer sekmeleri önceden açık.
Seslendirme yaklaşık 2,3 kelime/sn; her sahnenin metni süresine sığacak kadar kısa.

| Saniye | Ekranda | Altyazı / seslendirme |
|---|---|---|
| 0–10 | Siyah ekranda üç satır yazı: "Gürültü gönderir." "Hiç eğitmez." "Ödemeden kaçar." Ardından İmece logosu/adı. | "Güvenmediğin bilgisayarlarda model eğitmek istiyorsun. Worker hile yapabilir, tembellik edebilir; iş veren ödemeden kaçabilir." |
| 10–25 | Üç dizüstünün fotoğrafı ya da bölünmüş ekran (A doğrulayıcı, B ve C worker'lar). Sonra explorer'da `createJob` tx'i: emanetteki MON görünür. Dashboard'da iş kartı açılır. | "İmece'de iş veren ödülü ve kendi teminatını Monad'daki kontrata kilitliyor. Üç bilgisayar teminat yatırıp katılıyor." |
| 25–50 | Dashboard, tur tablosu: dürüst güncellemeler yeşil KABUL; hilecinin satırı pembe RET, "teminat yandı". Kes: explorer'da `finalizeRound` tx'i, `Slashed` olayı. Worker terminalinde hilecinin "rejected" satırı. | "Her turda güncellemelerin hash'i ve loss'u zincire yazılıyor. Doğrulayıcı her birini ölçüyor. Dürüst olanlar kabul, bu worker gürültü gönderdi: reddedildi ve teminatı kontrat tarafından yakıldı. İşte tx." |
| 50–70 | Loss eğrisi tur tur iniyor. Örnek metin kutusu: 1. tur anlamsız harfler, son tur okunabilir kelimeler (iki kare yan yana). | "Kabul edilenlerin ortalaması yeni model oluyor. Loss iniyor, modelin yazdığı metin turdan tura düzeliyor. Her turun model hash'i zincirde: değiştirilemez bir soy ağacı." |
| 70–85 | Dashboard'daki ya da `docs/zincir.md`'deki sayılar: tx sayısı, ortalama onay süresi, tur süresi. | "Neden Monad: her katılım, her güncelleme, her tur ayrı bir tx. Bu koşuda [SABRİ: N] tx, ortalama [SABRİ: X] saniyede onay. Tur, eğitimi bekletmeden kapanıyor." |
| 85–90 | Kapanış kartı: "İmece", repo adresi, kontrat adresi, "Doğrulayıcı şimdilik iş veren; sırada komite." | "İmece: güvenmediğin bilgisayarlarla, teminatlı model eğitimi." |

## Çekim listesi (final koşu sırasında)

- [ ] Explorer'da `createJob` tx sayfası (sekme açık, adres çubuğu görünür)
- [ ] Dashboard: hilecinin RET satırının çıktığı an (ekran kaydı bu anı kaçırmasın)
- [ ] Explorer'da hilecinin slash edildiği `finalizeRound` tx'i
- [ ] Worker terminali: hilecinin reddedildiği satır
- [ ] Loss eğrisinin son hali ve ilk/son tur örnek metni
- [ ] Sabri'den tx sayısı ve onay süresi

## Sınır cümlesi

Kapanış kartındaki "doğrulayıcı şimdilik iş veren" cümlesi dürüst pitch kapı şartı için kalmalı;
süre yetmezse 70–85'i kısaltın, bunu değil.
