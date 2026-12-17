import streamlit as st
import pandas as pd
from fpdf import FPDF

st.set_page_config(page_title="Yüksekokul Öğrenci Asistanı", page_icon="🎓", layout="wide")

# Tarayıcının otomatik çeviri yapıp Türkçe metinleri bozmasını engeller
st.markdown('<meta name="google" content="notranslate">', unsafe_allow_html=True)

# Türkçe karakterleri PDF içinde sorunsuz göstermek için yardımcı fonksiyon
def tr_temizle(metin):
    degisim = {
        "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G",
        "ü": "u", "Ü": "U", "ö": "o", "Ö": "O",
        "ç": "c", "Ç": "C", "ı": "i", "İ": "I"
    }
    metin = str(metin)
    for eski, yeni in degisim.items():
        metin = metin.replace(eski, yeni)
    return metin

def pdf_olustur(df, baslik="Donem Not Ozeti", alt_bilgi=""):
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 12, tr_temizle(baslik), ln=True, align="C")

    if alt_bilgi:
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 8, tr_temizle(alt_bilgi), ln=True, align="C")
    pdf.ln(4)

    # Sütun genişliklerini otomatik paylaştır
    sutunlar = list(df.columns)
    sayfa_genisligi = pdf.w - 20
    col_w = sayfa_genisligi / len(sutunlar)

    # Tablo başlıkları
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(230, 238, 250)
    for sutun in sutunlar:
        pdf.cell(col_w, 10, tr_temizle(sutun), border=1, align="C", fill=True)
    pdf.ln()

    # Tablo satırları
    pdf.set_font("Helvetica", "", 10)
    for _, row in df.iterrows():
        for sutun in sutunlar:
            pdf.cell(col_w, 9, tr_temizle(row[sutun]), border=1, align="C")
        pdf.ln()

    return bytes(pdf.output())

st.title("🎓 Yüksekokul Öğrenci Asistanı")
st.write("Hangi bölümde olursanız olun kendi derslerinizi, kredilerinizi ve notlarınızı girerek GNO, final hedeflerinizi ve devamsızlık hakkınızı hesaplayın.")

# İki ana sekme oluşturma
tab_not, tab_devam = st.tabs(["📊 Not & GNO Hesaplayıcı", "📅 Devamsızlık Takipçisi"])

# ==========================================
# 1. SEKME: NOT & GNO HESAPLAYICI
# ==========================================
with tab_not:
    with st.expander("⚙️ Sınav Ağırlıkları ve Harf Notu Sistemi Ayarları (Varsayılan: %40 Vize - %60 Final, Geçme: 50)"):
        a_col1, a_col2, a_col3 = st.columns(3)
        with a_col1:
            vize_orani = st.number_input("Vize Etkisi (%)", min_value=1, max_value=99, value=40, step=5)
            final_orani = 100 - vize_orani
            st.caption(f"Final Etkisi: **%{final_orani}**")
        with a_col2:
            harf_sistemi = st.selectbox(
                "Harf Notu Sistemi",
                [
                    "Standart (AA: 90+, DD: 50+)",
                    "Geniş Aralık (AA: 84+, DD: 45+)",
                    "Sıkı Sistem (AA: 90+, DD: 60+)"
                ]
            )
        with a_col3:
            gecme_siniri = st.number_input("Minimum Geçme Notu", min_value=30, max_value=70, value=50, step=5)

    v_oran = vize_orani / 100.0
    f_oran = final_orani / 100.0

    def harf_esikleri(sistem):
        if sistem == "Geniş Aralık (AA: 84+, DD: 45+)":
            return [("AA", 84), ("BA", 77), ("BB", 71), ("CB", 66), ("CC", 61), ("DC", 56), ("DD", 45)]
        elif sistem == "Sıkı Sistem (AA: 90+, DD: 60+)":
            return [("AA", 90), ("BA", 85), ("BB", 80), ("CB", 75), ("CC", 70), ("DC", 65), ("DD", 60)]
        else:
            return [("AA", 90), ("BA", 85), ("BB", 80), ("CB", 75), ("CC", 70), ("DC", 60), ("DD", 50)]

    def harf_notu_hesapla(puan, sistem):
        esikler = harf_esikleri(sistem)
        katsayilar = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0}
        for harf, alt_sinir in esikler:
            if puan >= alt_sinir:
                return katsayilar[harf], harf
        return 0.0, "FF"

    col1, col2 = st.columns([2, 1])
    with col1:
        secim = st.radio(
            "Yapmak istediğiniz işlemi seçin:",
            ("1 - Tam GNO Hesapla (Vize + Final)", "2 - Sadece Final Hedefimi Göster (Vize notlarımla)")
        )
    with col2:
        ders_sayisi = st.number_input("Toplam Ders Sayınız:", min_value=1, max_value=20, value=5, step=1)

    st.divider()

    toplam_kredi = 0
    toplam_puan = 0
    toplam_vize_agirlikli = 0
    tahmini_gno_puan = 0
    gecilen_ders = 0
    kritik_ders_ad = ""
    en_yuksek_risk = -1
    girilen_vize_var = False
    ozet_veriler = []

    for i in range(int(ders_sayisi)):
        with st.container(key=f"ders_konteyner_{i}_{secim[:1]}"):
            c1, c2 = st.columns([3, 1])
            with c1:
                ders_adi = st.text_input(
                    f"{i+1}. Ders Adı",
                    value="",
                    placeholder="Dersin adını giriniz...",
                    key=f"ad_{i}_{secim[:1]}"
                )
                gosterilecek_ad = ders_adi.strip() if ders_adi.strip() else f"{i+1}. Ders"
            with c2:
                kredi = st.number_input(
                    "Kredi / AKTS",
                    min_value=1, max_value=15, value=3, step=1, key=f"kredi_{i}_{secim[:1]}"
                )

            vize_giris = st.number_input(
                f"{gosterilecek_ad} - Vize Notu",
                min_value=0.0, max_value=100.0, value=None, placeholder="Vize notunuzu girin...", step=1.0, key=f"vize_{i}_{secim[:1]}"
            )
            if vize_giris is not None:
                girilen_vize_var = True
            vize = vize_giris if vize_giris is not None else 0.0

            gecme_notu = (gecme_siniri - (vize * v_oran)) / f_oran

            if gecme_notu <= 0:
                st.success("🎉 Tebrikler, dersi başarıyla geçiyorsunuz!")
            elif gecme_notu > 100:
                st.error(f"⚠️ Maalesef bu dersten geçemiyorsunuz. (Gereken final notu: {round(gecme_notu, 2)})")
            else:
                st.info(f"🎯 Bu dersi başarıyla geçmek istiyorsanız finalden en az **{round(gecme_notu, 2)}** almanız gerekmektedir.")

            with st.expander(f"🎯 {gosterilecek_ad} için Hedef Harf Notları (Finalden kaç almalıyım?)"):
                hedef_liste = []
                for harf_adi, alt_sinir in harf_esikleri(harf_sistemi):
                    gereken = (alt_sinir - (vize * v_oran)) / f_oran
                    if gereken <= 0:
                        durum = "Garantilediniz ✅"
                    elif gereken > 100:
                        durum = f"İmkansız ❌ (Gereken: {round(gereken, 2)})"
                    else:
                        durum = f"{round(gereken, 2)}"
                    hedef_liste.append({"Hedef Harf": harf_adi, "Gereken Final Notu": durum})
                st.dataframe(pd.DataFrame(hedef_liste), use_container_width=True, hide_index=True)

            if secim.startswith("1"):
                final_giris = st.number_input(
                    f"{gosterilecek_ad} - Final Notu",
                    min_value=0.0, max_value=100.0, value=None, placeholder="Final notunuzu girin...", step=1.0, key=f"final_{i}"
                )
                final = final_giris if final_giris is not None else 0.0
                puan = (vize * v_oran) + (final * f_oran)
                katsayi, harf = harf_notu_hesapla(puan, harf_sistemi)

                if harf != "FF":
                    gecilen_ders += 1

                ders_puani = kredi * katsayi
                toplam_kredi += kredi
                toplam_puan += ders_puani
                st.write(f"📊 Ders Ortalaması: **{round(puan, 2)}** | Harf Notu: **{harf}**")

                ozet_veriler.append({
                    "Ders Adı": gosterilecek_ad,
                    "Kredi": kredi,
                    "Vize": vize,
                    "Final": final,
                    "Ortalama": round(puan, 2),
                    "Harf Notu": harf,
                    "Katsayı": katsayi
                })
            else:
                toplam_kredi += kredi
                toplam_vize_agirlikli += (vize * kredi)
                tahmini_katsayi, _ = harf_notu_hesapla(vize, harf_sistemi)
                tahmini_gno_puan += (tahmini_katsayi * kredi)

                risk_puani = (100 - vize) * kredi
                if risk_puani > en_yuksek_risk and vize_giris is not None:
                    en_yuksek_risk = risk_puani
                    kritik_ders_ad = gosterilecek_ad

                if gecme_notu > 100:
                    hedef_harf = "FF"
                else:
                    tahmini_final = max(0.0, gecme_notu)
                    tahmini_ort = (vize * v_oran) + (tahmini_final * f_oran)
                    _, hedef_harf = harf_notu_hesapla(tahmini_ort, harf_sistemi)

                ozet_veriler.append({
                    "Ders Adı": gosterilecek_ad,
                    "Kredi": kredi,
                    "Vize": vize,
                    "Gereken Final": round(max(0, gecme_notu), 2) if gecme_notu <= 100 else "Geçilemiyor",
                    "Harf Notu": hedef_harf
                })

            st.divider()

    pdf_alt_bilgi = ""

    # 1. MOD: TAM GNO KARNE ÖZETİ
    if secim.startswith("1") and toplam_kredi > 0:
        gno = toplam_puan / toplam_kredi
        pdf_alt_bilgi = f"Toplam Kredi: {toplam_kredi} | Donem GNO: {round(gno, 2)} / 4.00 | Gecilen Ders: {gecilen_ders}/{int(ders_sayisi)}"
        if st.button("🚀 Dönem Ortalamamı (GNO) Hesapla", type="primary"):
            st.subheader("🎓 Dönem Karne Özeti")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Dönem GNO", f"{round(gno, 2)} / 4.00")
            k2.metric("Toplam Kredi", f"{toplam_kredi}")
            k3.metric("Geçilen Ders", f"{gecilen_ders} / {int(ders_sayisi)}")

            if gno >= 3.50:
                k4.metric("Durum", "Yüksek Onur 🏆")
                st.balloons()
                st.success("🏆 Mükemmel! **Yüksek Onur Öğrencisi** seviyesindesiniz!")
            elif gno >= 3.00:
                k4.metric("Durum", "Onur ⭐")
                st.balloons()
                kalan = round(3.50 - gno, 2)
                st.success(f"⭐ Tebrikler! **Onur Öğrencisi** seviyesindesiniz! Yüksek Onur (3.50) için sadece **{kalan}** puan kaldı.")
            elif gno >= 2.00:
                k4.metric("Durum", "Başarılı ✅")
                kalan = round(3.00 - gno, 2)
                st.info(f"🎯 **Onur Öğrencisi (3.00)** olmanıza sadece **{kalan}** puan kaldı!")
            else:
                k4.metric("Durum", "Riskli ⚠️")
                st.error("⚠️ **Dikkat:** Ortalamanız **2.00'ın altında**! Akademik yetersizlik (sınama) veya **KYK burs/kredi kesilme riski** oluşabilir.")

    # 2. MOD: VİZE GENEL ORTALAMASI & POTANSİYEL GNO KARTLARI
    elif not secim.startswith("1") and toplam_kredi > 0 and girilen_vize_var:
        vize_ort = toplam_vize_agirlikli / toplam_kredi
        potansiyel_gno = tahmini_gno_puan / toplam_kredi
        pdf_alt_bilgi = f"Agirlikli Vize Ortalamasi: {round(vize_ort, 2)} / 100 | Potansiyel GNO: {round(potansiyel_gno, 2)} / 4.00"

        st.subheader("📌 Vize Genel Durum Özeti")
        v1, v2, v3 = st.columns(3)
        v1.metric("Ağırlıklı Vize Ortalaması", f"{round(vize_ort, 2)} / 100")
        v2.metric("Potansiyel GNO (Aynı Performansla)", f"{round(potansiyel_gno, 2)} / 4.00")
        v3.metric("En Kritik Ders", kritik_ders_ad if kritik_ders_ad else "-")

        if kritik_ders_ad:
            st.warning(f"💡 **Çalışma Önerisi:** Kredisi ve notu göz önüne alındığında finallerde en çok **{kritik_ders_ad}** dersine odaklanmanız ortalamanızı en hızlı yükseltecektir.")

    # Özet Tablo, İndirme Butonları (CSV + PDF) ve Grafik
    if ozet_veriler:
        st.subheader("📋 Dönem Özet Tablosu")
        df = pd.DataFrame(ozet_veriler)
        st.dataframe(df, use_container_width=True, hide_index=True)

        ind_col1, ind_col2, _ = st.columns([1, 1, 2])
        with ind_col1:
            csv_veri = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 Tabloyu İndir (CSV / Excel)",
                data=csv_veri,
                file_name="donem_not_ozeti.csv",
                mime="text/csv",
                use_container_width=True
            )
        with ind_col2:
            pdf_veri = pdf_olustur(df, baslik="Yuksekokul Ogrenci Asistani - Donem Not Ozeti", alt_bilgi=pdf_alt_bilgi)
            st.download_button(
                label="📄 Tabloyu İndir (PDF)",
                data=pdf_veri,
                file_name="donem_not_ozeti.pdf",
                mime="application/pdf",
                use_container_width=True
            )

        if secim.startswith("1"):
            st.subheader("📈 Ders Başarı Grafiği")
            grafik_df = df.set_index("Ders Adı")[["Ortalama"]]
            st.bar_chart(grafik_df)

# ==========================================
# 2. SEKME: DEVAMSIZLIK TAKİPÇİSİ
# ==========================================
with tab_devam:
    st.subheader("📅 Devamsızlık Hakkı Hesaplayıcı")
    st.write("Dönem içindeki toplam ders saatinize ve üniversitenizin devamsızlık sınırına göre kaç saat devamsızlık yapabileceğinizi hesaplayın.")

    d_col1, d_col2 = st.columns(2)
    with d_col1:
        haftalik_saat = st.number_input("Haftalık Ders Saati:", min_value=1, max_value=20, value=3, step=1)
        toplam_hafta = st.number_input("Toplam Dönem Haftası:", min_value=1, max_value=20, value=14, step=1)
    with d_col2:
        devamsizlik_yuzdesi = st.slider("Devamsızlık Sınırı (%)", min_value=10, max_value=50, value=30, step=5)
        yapilan_devamsizlik = st.number_input("Şu Ana Kadar Yapılan Devamsızlık (Saat):", min_value=0, max_value=100, value=0, step=1)

    toplam_ders_saati = haftalik_saat * toplam_hafta
    maks_devamsizlik = int(toplam_ders_saati * (devamsizlik_yuzdesi / 100.0))
    kalan_hak = maks_devamsizlik - yapilan_devamsizlik

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Toplam Ders Saati", f"{toplam_ders_saati} saat")
    m2.metric("Toplam Devamsızlık Hakkı", f"{maks_devamsizlik} saat")
    m3.metric("Kalan Hakkınız", f"{max(0, kalan_hak)} saat")

    if kalan_hak < 0:
        st.error(f"⚠️ Devamsızlık sınırını **{abs(kalan_hak)} saat** aştınız! Dersten devamsızlıktan kalma riskiniz var.")
    elif kalan_hak == 0:
        st.warning("🚨 Devamsızlık hakkınız tamamen doldu! Bundan sonraki dersleri kaçırmamalısınız.")
    else:
        st.success(f"✅ Bu dersten en fazla **{kalan_hak} saat** daha devamsızlık yapabilirsiniz.")