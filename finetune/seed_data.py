"""Elle yazılmış, demo dokümanlarıyla birebir doğrulanmış soru-cevap tohum verisi.

Her kayıt: id, kaynak dosya + sayfa, aynı bilginin farklı soruluş biçimleri (variants),
referans cevap ve değerlendirmede aranacak anahtar bilgiler (facts).
"""

IK = "insan_kaynaklari_politikasi.pdf"
MASRAF = "masraf_ve_seyahat_proseduru.pdf"
GUV = "bilgi_guvenligi_politikasi.pdf"

QA = [
    # --- İnsan Kaynakları ---------------------------------------------------
    dict(id="ik-mesai", source=IK, page=1,
         variants=["Mesai saatleri nedir?", "Ofiste kaçta başlayıp kaçta bitiriyoruz?",
                   "Standart çalışma saatlerimiz neler?"],
         answer="Standart mesai hafta içi 09:00–18:00 arasındadır. [{IK}, s. 1]",
         facts=["09:00", "18:00"]),
    dict(id="ik-cekirdek", source=IK, page=1,
         variants=["Çekirdek çalışma saatleri hangi aralıkta?",
                   "Hangi saatlerde ulaşılabilir olmam bekleniyor?"],
         answer="Çekirdek çalışma saatleri 10:00–16:00 arasıdır; bu aralıkta ulaşılabilir "
                "olmanız beklenir. [{IK}, s. 1]",
         facts=["10:00", "16:00"]),
    dict(id="ik-hibrit", source=IK, page=1,
         variants=["Haftada kaç gün evden çalışabilirim?", "Uzaktan çalışma hakkım kaç gün?",
                   "Hibrit çalışma kuralı nedir?"],
         answer="Haftada en fazla 3 gün uzaktan çalışabilirsiniz. [{IK}, s. 1]",
         facts=["3 gün"]),
    dict(id="ik-ofis-gunu", source=IK, page=1,
         variants=["Hangi günler ofise gelmek zorunlu?", "Ofis günleri hangileri?"],
         answer="Salı ve perşembe günleri tüm ekipler için ofis günüdür. [{IK}, s. 1]",
         facts=["salı", "perşembe"]),
    dict(id="ik-izin-3yil", source=IK, page=2,
         variants=["3 yıllık bir çalışanın yıllık izni kaç gün?",
                   "Kıdemim 3 yıl, kaç gün yıllık izin kullanabilirim?"],
         answer="1–5 yıl kıdemi olan çalışanlar yılda 14 iş günü yıllık ücretli izin hakkına "
                "sahiptir; 3 yıllık kıdemle hakkınız 14 iş günüdür. [{IK}, s. 2]",
         facts=["14 iş günü"]),
    dict(id="ik-izin-10yil", source=IK, page=2,
         variants=["10 yıldır çalışan biri kaç gün izin alır?",
                   "Kıdemi 10 yıl olan çalışanın yıllık izin hakkı nedir?"],
         answer="5–15 yıl arası kıdemi olan çalışanlar yılda 20 iş günü yıllık izin hakkına "
                "sahiptir. [{IK}, s. 2]",
         facts=["20 iş günü"]),
    dict(id="ik-izin-18yil", source=IK, page=2,
         variants=["18 yıllık kıdemi olan çalışanın izni kaç gün?",
                   "15 yıldan uzun süredir çalışanlar kaç gün izin alır?"],
         answer="15 yıldan fazla kıdemi olan çalışanlar yılda 26 iş günü yıllık izin hakkına "
                "sahiptir. [{IK}, s. 2]",
         facts=["26 iş günü"]),
    dict(id="ik-izin-talep", source=IK, page=2,
         variants=["İzin talebini ne kadar önceden yapmalıyım?", "Yıllık izin nasıl talep edilir?"],
         answer="İzin talepleri en az 2 hafta önceden İK portalı üzerinden yapılmalıdır. "
                "[{IK}, s. 2]",
         facts=["2 hafta", "İK portalı"]),
    dict(id="ik-evlilik", source=IK, page=2,
         variants=["Evlenirken kaç gün izin veriliyor?", "Evlilik izni kaç gün?"],
         answer="Evlilik için 3 gün ücretli mazeret izni verilir. [{IK}, s. 2]",
         facts=["3 gün"]),
    dict(id="ik-babalik", source=IK, page=2,
         variants=["Babalık izni kaç gün?", "Çocuğum doğduğunda kaç gün izin alabilirim?"],
         answer="Babalık izni olarak 10 gün ücretli mazeret izni verilir. [{IK}, s. 2]",
         facts=["10 gün"]),
    dict(id="ik-vefat", source=IK, page=2,
         variants=["Birinci derece yakınım vefat ederse kaç gün izin alırım?",
                   "Vefat izni ne kadar?"],
         answer="Birinci derece yakının vefatında 3 gün ücretli mazeret izni verilir. "
                "[{IK}, s. 2]",
         facts=["3 gün"]),
    dict(id="ik-rapor", source=IK, page=2,
         variants=["Hastalık raporunu ne zaman teslim etmeliyim?",
                   "Kaç günü aşan hastalık izninde rapor gerekir?"],
         answer="2 günü aşan hastalık izinlerinde doktor raporu İK'ya en geç 3 iş günü içinde "
                "iletilmelidir. [{IK}, s. 2]",
         facts=["2 gün", "3 iş günü"]),
    # --- Masraf ve Seyahat --------------------------------------------------
    dict(id="ms-onay-dusuk", source=MASRAF, page=1,
         variants=["1.500 TL'lik bir harcamayı kim onaylar?",
                   "Küçük harcamalar için kimin onayı yeterli?"],
         answer="2.500 TL'ye kadar olan harcamalar doğrudan yöneticinin onayıyla yapılabilir. "
                "[{MASRAF}, s. 1]",
         facts=["2.500", "yönetici"]),
    dict(id="ms-onay-orta", source=MASRAF, page=1,
         variants=["12.000 TL'lik harcama için kimden onay almalıyım?",
                   "2.500 ile 20.000 TL arası harcamaları kim onaylar?"],
         answer="2.500 TL ile 20.000 TL arası harcamalar için departman direktörü onayı gerekir. "
                "[{MASRAF}, s. 1]",
         facts=["departman direktörü"]),
    dict(id="ms-onay-yuksek", source=MASRAF, page=1,
         variants=["35.000 TL'lik bir harcamayı kim onaylamalı?",
                   "20.000 TL üzeri masraflar için kimin onayı gerekir?"],
         answer="20.000 TL üzeri harcamalar için Finans Direktörü (CFO) onayı gerekir. "
                "[{MASRAF}, s. 1]",
         facts=["CFO"]),
    dict(id="ms-harcirah-yurtici", source=MASRAF, page=1,
         variants=["Yurt içi seyahatte günlük yemek harcırahı ne kadar?",
                   "Şehir dışı görevde günlük yemek için ne kadar harcayabilirim?"],
         answer="Yurt içi seyahatlerde günlük yemek harcırahı 1.200 TL'dir. [{MASRAF}, s. 1]",
         facts=["1.200"]),
    dict(id="ms-harcirah-yurtdisi", source=MASRAF, page=1,
         variants=["Yurt dışı günlük harcırah ne kadar?",
                   "Yurt dışı seyahatte günlük yemek ödeneği nedir?"],
         answer="Yurt dışı seyahatlerde günlük yemek harcırahı 75 Euro'dur. [{MASRAF}, s. 1]",
         facts=["75 Euro"]),
    dict(id="ms-konaklama", source=MASRAF, page=1,
         variants=["Yurt içinde otel için gecelik en fazla ne kadar ödenir?",
                   "Konaklama üst limiti nedir?"],
         answer="Yurt içi konaklama için gecelik üst limit 4.000 TL'dir. [{MASRAF}, s. 1]",
         facts=["4.000"]),
    dict(id="ms-beyan", source=MASRAF, page=2,
         variants=["Masrafları kaç gün içinde sisteme girmeliyim?",
                   "Masraf beyanı için süre sınırı var mı?"],
         answer="Harcamalar, fiş veya faturalarıyla birlikte harcama tarihinden itibaren en geç "
                "30 gün içinde masraf sistemine girilmelidir; 30 günü geçen beyanlar geri "
                "ödenmez. [{MASRAF}, s. 2]",
         facts=["30 gün"]),
    dict(id="ms-odeme", source=MASRAF, page=2,
         variants=["Onaylanan masraflar ne zaman ödenir?", "Masraf geri ödemesi hangi günler yapılır?"],
         answer="Onaylanan masraflar her ayın 15'inde ve son iş gününde maaş hesabına yatırılır. "
                "[{MASRAF}, s. 2]",
         facts=["15", "son iş günü"]),
    dict(id="ms-ucus", source=MASRAF, page=2,
         variants=["3 saatlik uçuşta hangi sınıfta uçabilirim?",
                   "Uçak biletini ne kadar önceden almalıyım?"],
         answer="4 saatin altındaki uçuşlarda ekonomi sınıfı kullanılır; biletler seyahat "
                "acentesi üzerinden en az 7 gün önceden alınmalıdır. [{MASRAF}, s. 2]",
         facts=["ekonomi", "7 gün"]),
    # --- Bilgi Güvenliği ----------------------------------------------------
    dict(id="gv-parola", source=GUV, page=1,
         variants=["Parola kuralları nelerdir?", "Şifrem en az kaç karakter olmalı?",
                   "Parolamı ne sıklıkla değiştirmeliyim?"],
         answer="Parolalar en az 12 karakter olmalı; büyük harf, küçük harf, rakam ve özel "
                "karakter içermelidir. 90 günde bir değiştirilir ve son 5 parola tekrar "
                "kullanılamaz. [{GUV}, s. 1]",
         facts=["12 karakter", "90 gün"]),
    dict(id="gv-mfa", source=GUV, page=1,
         variants=["Hangi sistemlerde MFA zorunlu?", "Çok faktörlü doğrulama nerede gerekli?"],
         answer="E-posta, VPN ve tüm bulut servislerinde çok faktörlü doğrulama (MFA) "
                "zorunludur. [{GUV}, s. 1]",
         facts=["VPN", "bulut"]),
    dict(id="gv-usb", source=GUV, page=1,
         variants=["Kişisel USB bellek kullanabilir miyim?",
                   "Şirket verisini hangi cihazlarda tutabilirim?"],
         answer="Hayır. Kişisel USB bellek kullanımı yasaktır; şirket verisi yalnızca şirket "
                "tarafından yönetilen ve disk şifrelemesi açık cihazlarda tutulabilir. "
                "[{GUV}, s. 1]",
         facts=["yasak", "disk şifrelemesi"]),
    dict(id="gv-olay", source=GUV, page=1,
         variants=["Şüpheli bir e-posta aldım, ne yapmalıyım?",
                   "Güvenlik olayını ne kadar sürede bildirmeliyim?"],
         answer="Şüpheli e-posta veya güvenlik olayları en geç 1 saat içinde "
                "guvenlik@ornek-teknoloji.example adresine bildirilmelidir. [{GUV}, s. 1]",
         facts=["1 saat", "guvenlik@ornek-teknoloji.example"]),
    dict(id="gv-siniflar", source=GUV, page=1,
         variants=["Veri sınıflandırma seviyeleri nelerdir?",
                   "Gizli verileri şirket dışına nasıl gönderebilirim?"],
         answer="Veriler Genel, Dahili, Gizli ve Çok Gizli olarak dört sınıfa ayrılır. Gizli ve "
                "Çok Gizli veriler şirket dışına yalnızca şifreli olarak gönderilebilir. "
                "[{GUV}, s. 1]",
         facts=["Çok Gizli", "şifreli"]),
]

# Dokümanlarda cevabı OLMAYAN sorular: model uydurmak yerine reddetmeyi öğrenir
OUT_OF_SCOPE = [
    "Şirketin 2025 cirosu ne kadar?",
    "Genel müdürümüz kim?",
    "Yemek kartına ayda ne kadar yükleniyor?",
    "Özel sağlık sigortası aileyi kapsıyor mu?",
    "Doğum izni kaç hafta?",
    "Servis güzergahları nereden geçiyor?",
    "Yıl sonu primi ne zaman ödenir?",
    "Kod incelemesi (code review) kuralları nelerdir?",
    "Şirket araçlarını hafta sonu kullanabilir miyim?",
    "Fazla mesai ücreti nasıl hesaplanır?",
    "Hangi bulut sağlayıcısını kullanıyoruz?",
    "Ofiste evcil hayvan kabul ediliyor mu?",
]
