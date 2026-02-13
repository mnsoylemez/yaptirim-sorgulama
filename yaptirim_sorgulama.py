"""
Yaptırım Listesi Sorgulama Aracı (GUI)
ABD OFAC SDN + AB Yaptırım Listesi Tarama

Gerekli kütüphaneler:
    pip install requests pandas thefuzz python-Levenshtein lxml
"""

import sys
import io
import threading
import time
from datetime import datetime

# ─── Bağımlılık Kontrolü ────────────────────────────────────
EKSIK_KUTUPHANELER = []
try:
    import requests
except ImportError:
    EKSIK_KUTUPHANELER.append("requests")
try:
    import pandas as pd
except ImportError:
    EKSIK_KUTUPHANELER.append("pandas")
try:
    from thefuzz import fuzz
except ImportError:
    EKSIK_KUTUPHANELER.append("thefuzz")
try:
    from lxml import etree
except ImportError:
    EKSIK_KUTUPHANELER.append("lxml")

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

# ─── Ayarlar ────────────────────────────────────────────────
OFAC_SDN_URL = "https://www.treasury.gov/ofac/downloads/sdn.csv"
EU_SANCTIONS_URL = (
    "https://webgate.ec.europa.eu/fsd/fsf/public/files/"
    "xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw"
)
VARSAYILAN_ESIK = 80
REQUEST_TIMEOUT = 60
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


# ═════════════════════════════════════════════════════════════
#  VERİ KATMANI
# ═════════════════════════════════════════════════════════════

class VeriYoneticisi:
    """OFAC ve AB yaptırım listelerini indirir ve sorgular."""

    def __init__(self):
        self.ofac_df = None
        self.ab_df = None
        self.ofac_yuklendi = False
        self.ab_yuklendi = False

    # ── İndirme ──────────────────────────────────────────────

    def ofac_indir(self, log_fn=None):
        """OFAC SDN listesini indirir."""
        if log_fn:
            log_fn("OFAC SDN listesi indiriliyor...")
        try:
            r = requests.get(OFAC_SDN_URL, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            r.raise_for_status()
            self.ofac_df = pd.read_csv(
                io.StringIO(r.text),
                header=None,
                names=[
                    "ent_num", "SDN_Name", "SDN_Type", "Program", "Title",
                    "Call_Sign", "Vess_type", "Tonnage", "GRT", "Vess_flag",
                    "Vess_owner", "Remarks",
                ],
                dtype=str,
                on_bad_lines="skip",
            )
            self.ofac_df["SDN_Name"] = self.ofac_df["SDN_Name"].fillna("").str.strip()
            self.ofac_df = self.ofac_df[self.ofac_df["SDN_Name"] != ""]
            self.ofac_yuklendi = True
            if log_fn:
                log_fn(f"OFAC: {len(self.ofac_df):,} kayıt yüklendi.")
        except Exception as e:
            if log_fn:
                log_fn(f"OFAC indirilemedi: {e}")

    def ab_indir(self, log_fn=None):
        """AB yaptırım listesini indirir."""
        if log_fn:
            log_fn("AB Yaptırım listesi indiriliyor...")
        try:
            r = requests.get(EU_SANCTIONS_URL, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            r.raise_for_status()
            root = etree.fromstring(r.content)
            nsmap = root.nsmap
            ns_uri = nsmap.get(None, "")
            ns = "{" + ns_uri + "}" if ns_uri else ""

            kayitlar = []
            for entity in root.iter(f"{ns}sanctionEntity"):
                entity_id = entity.get("euReferenceNumber", "")
                subject_type = ""
                st = entity.find(f".//{ns}subjectType")
                if st is not None:
                    code = st.find(f"{ns}code")
                    if code is not None:
                        subject_type = code.text or ""
                for na in entity.iter(f"{ns}nameAlias"):
                    wn = na.get("wholeName", "")
                    if wn:
                        kayitlar.append(
                            {"EU_Ref": entity_id, "İsim": wn.strip(), "Tip": subject_type}
                        )

            if not kayitlar:
                for elem in root.iter():
                    if "wholeName" in elem.attrib:
                        kayitlar.append(
                            {"EU_Ref": "", "İsim": elem.attrib["wholeName"].strip(), "Tip": ""}
                        )

            self.ab_df = pd.DataFrame(kayitlar)
            if not self.ab_df.empty:
                self.ab_df = self.ab_df[self.ab_df["İsim"] != ""]
                self.ab_yuklendi = True
                if log_fn:
                    log_fn(f"AB: {len(self.ab_df):,} isim kaydı yüklendi.")
            else:
                if log_fn:
                    log_fn("AB listesi parse edildi ancak kayıt bulunamadı.")
        except Exception as e:
            if log_fn:
                log_fn(f"AB listesi indirilemedi: {e}")

    # ── Sorgulama ────────────────────────────────────────────

    def sorgula(self, arama_terimi, esik=VARSAYILAN_ESIK):
        """Her iki listede arama yapar, sonuçları döndürür."""
        sonuclar = []
        arama_lower = arama_terimi.lower()

        # OFAC
        if self.ofac_yuklendi and self.ofac_df is not None:
            for _, row in self.ofac_df.iterrows():
                isim = str(row["SDN_Name"])
                isim_lower = isim.lower()
                if arama_lower in isim_lower:
                    sonuclar.append({
                        "Kaynak": "OFAC (ABD)",
                        "İsim": isim,
                        "Tip": str(row.get("SDN_Type", "")),
                        "Program": str(row.get("Program", "")),
                        "Benzerlik": 100,
                        "Eşleşme": "TAM",
                    })
                else:
                    skor = fuzz.token_sort_ratio(arama_lower, isim_lower)
                    if skor >= esik:
                        sonuclar.append({
                            "Kaynak": "OFAC (ABD)",
                            "İsim": isim,
                            "Tip": str(row.get("SDN_Type", "")),
                            "Program": str(row.get("Program", "")),
                            "Benzerlik": skor,
                            "Eşleşme": "BULANIK",
                        })

        # AB
        if self.ab_yuklendi and self.ab_df is not None:
            for _, row in self.ab_df.iterrows():
                isim = str(row["İsim"])
                isim_lower = isim.lower()
                if arama_lower in isim_lower:
                    sonuclar.append({
                        "Kaynak": "AB (EU)",
                        "İsim": isim,
                        "Tip": str(row.get("Tip", "")),
                        "Program": "",
                        "Benzerlik": 100,
                        "Eşleşme": "TAM",
                    })
                else:
                    skor = fuzz.token_sort_ratio(arama_lower, isim_lower)
                    if skor >= esik:
                        sonuclar.append({
                            "Kaynak": "AB (EU)",
                            "İsim": isim,
                            "Tip": str(row.get("Tip", "")),
                            "Program": "",
                            "Benzerlik": skor,
                            "Eşleşme": "BULANIK",
                        })

        sonuclar.sort(key=lambda x: x["Benzerlik"], reverse=True)
        return sonuclar


# ═════════════════════════════════════════════════════════════
#  GUI KATMANI
# ═════════════════════════════════════════════════════════════

class UygulamaGUI:
    """Tkinter tabanlı kullanıcı arayüzü."""

    def __init__(self, root):
        self.root = root
        self.root.title("Yaptırım Listesi Sorgulama Aracı")
        self.root.geometry("900x660")
        self.root.minsize(750, 550)

        self.veri = VeriYoneticisi()
        self.yukleniyor = False

        self._stil_ayarla()
        self._arayuz_olustur()

        # Başlangıçta listeleri indir
        self.root.after(300, self._listeleri_indir)

    # ── Stil ─────────────────────────────────────────────────

    def _stil_ayarla(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background="#f5f5f5")
        style.configure("Header.TLabel", background="#1a237e", foreground="white",
                         font=("Segoe UI", 14, "bold"), padding=12)
        style.configure("Status.TLabel", background="#e8eaf6", font=("Segoe UI", 9),
                         padding=4)
        style.configure("TLabel", background="#f5f5f5", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("Accent.TButton", font=("Segoe UI", 11, "bold"))
        style.configure("TLabelframe", background="#f5f5f5")
        style.configure("TLabelframe.Label", background="#f5f5f5",
                         font=("Segoe UI", 10, "bold"))

    # ── Arayüz ──────────────────────────────────────────────

    def _arayuz_olustur(self):
        # Başlık
        header = ttk.Label(self.root, text="  Yaptırım Listesi Sorgulama Aracı  |  OFAC + AB",
                           style="Header.TLabel")
        header.pack(fill=tk.X)

        # Durum çubuğu
        self.durum_var = tk.StringVar(value="Başlatılıyor...")
        durum_bar = ttk.Label(self.root, textvariable=self.durum_var, style="Status.TLabel")
        durum_bar.pack(fill=tk.X)

        # Ana çerçeve
        ana = ttk.Frame(self.root, padding=12)
        ana.pack(fill=tk.BOTH, expand=True)

        # ── Arama paneli ──
        arama_frame = ttk.LabelFrame(ana, text="Sorgulama", padding=10)
        arama_frame.pack(fill=tk.X, pady=(0, 8))

        # Satır 1: İsim girişi
        ttk.Label(arama_frame, text="Firma / Şahıs Adı:").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8))
        self.arama_entry = ttk.Entry(arama_frame, font=("Segoe UI", 12), width=40)
        self.arama_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 8))
        self.arama_entry.bind("<Return>", lambda e: self._sorgula())

        self.sorgula_btn = ttk.Button(arama_frame, text="Sorgula",
                                       style="Accent.TButton", command=self._sorgula)
        self.sorgula_btn.grid(row=0, column=2, padx=(0, 4))

        self.temizle_btn = ttk.Button(arama_frame, text="Temizle", command=self._temizle)
        self.temizle_btn.grid(row=0, column=3)

        # Satır 2: Eşik ayarı + kaynak seçimi
        ttk.Label(arama_frame, text="Benzerlik Eşiği (%):").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 8), pady=(8, 0))
        self.esik_var = tk.IntVar(value=VARSAYILAN_ESIK)
        esik_spin = ttk.Spinbox(arama_frame, from_=50, to=100, width=5,
                                 textvariable=self.esik_var, font=("Segoe UI", 11))
        esik_spin.grid(row=1, column=1, sticky=tk.W, pady=(8, 0))

        kaynak_frame = ttk.Frame(arama_frame)
        kaynak_frame.grid(row=1, column=2, columnspan=2, sticky=tk.E, pady=(8, 0))
        self.ofac_var = tk.BooleanVar(value=True)
        self.ab_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(kaynak_frame, text="OFAC", variable=self.ofac_var).pack(side=tk.LEFT, padx=4)
        ttk.Checkbutton(kaynak_frame, text="AB", variable=self.ab_var).pack(side=tk.LEFT, padx=4)

        arama_frame.columnconfigure(1, weight=1)

        # ── Sonuç tablosu ──
        tablo_frame = ttk.LabelFrame(ana, text="Sonuçlar", padding=6)
        tablo_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        kolonlar = ("kaynak", "isim", "tip", "program", "benzerlik", "eslesme")
        self.tree = ttk.Treeview(tablo_frame, columns=kolonlar, show="headings", height=12)

        self.tree.heading("kaynak", text="Kaynak")
        self.tree.heading("isim", text="İsim")
        self.tree.heading("tip", text="Tip")
        self.tree.heading("program", text="Program")
        self.tree.heading("benzerlik", text="Benzerlik %")
        self.tree.heading("eslesme", text="Eşleşme")

        self.tree.column("kaynak", width=90, minwidth=70)
        self.tree.column("isim", width=280, minwidth=150)
        self.tree.column("tip", width=90, minwidth=60)
        self.tree.column("program", width=120, minwidth=80)
        self.tree.column("benzerlik", width=85, minwidth=70, anchor=tk.CENTER)
        self.tree.column("eslesme", width=80, minwidth=60, anchor=tk.CENTER)

        vsb = ttk.Scrollbar(tablo_frame, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(tablo_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        vsb.grid(row=0, column=1, sticky=tk.NS)
        hsb.grid(row=1, column=0, sticky=tk.EW)
        tablo_frame.rowconfigure(0, weight=1)
        tablo_frame.columnconfigure(0, weight=1)

        # Tag renkleri
        self.tree.tag_configure("tam", background="#ffcdd2")
        self.tree.tag_configure("bulanik", background="#fff9c4")
        self.tree.tag_configure("temiz", background="#c8e6c9")

        # ── Log alanı ──
        log_frame = ttk.LabelFrame(ana, text="Günlük", padding=4)
        log_frame.pack(fill=tk.X)
        self.log_text = scrolledtext.ScrolledText(log_frame, height=4,
                                                   font=("Consolas", 9),
                                                   state=tk.DISABLED, wrap=tk.WORD)
        self.log_text.pack(fill=tk.X)

        # ── Alt bilgi ──
        alt = ttk.Label(ana, text="Bu araç yalnızca bilgi amaçlıdır. "
                         "Resmi doğrulama: sanctionssearch.ofac.treas.gov | sanctionsmap.eu",
                         font=("Segoe UI", 8), foreground="#666")
        alt.pack(pady=(4, 0))

    # ── Log ──────────────────────────────────────────────────

    def _log(self, mesaj):
        zaman = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{zaman}] {mesaj}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    # ── Liste İndirme ────────────────────────────────────────

    def _listeleri_indir(self):
        if EKSIK_KUTUPHANELER:
            messagebox.showerror(
                "Eksik Kütüphaneler",
                f"Şu kütüphaneler kurulu değil:\n{', '.join(EKSIK_KUTUPHANELER)}\n\n"
                f"Kurulum:\npip install {' '.join(EKSIK_KUTUPHANELER)} python-Levenshtein"
            )
            self.durum_var.set("Eksik kütüphaneler — kurulum gerekli.")
            return

        self.yukleniyor = True
        self.sorgula_btn.configure(state=tk.DISABLED)
        self.durum_var.set("Listeler indiriliyor...")

        def indir():
            self.veri.ofac_indir(log_fn=self._log_thread)
            self.veri.ab_indir(log_fn=self._log_thread)
            self.root.after(0, self._indirme_bitti)

        threading.Thread(target=indir, daemon=True).start()

    def _log_thread(self, mesaj):
        """Thread-safe log."""
        self.root.after(0, lambda: self._log(mesaj))

    def _indirme_bitti(self):
        self.yukleniyor = False
        self.sorgula_btn.configure(state=tk.NORMAL)

        parca = []
        if self.veri.ofac_yuklendi:
            parca.append(f"OFAC: {len(self.veri.ofac_df):,}")
        if self.veri.ab_yuklendi:
            parca.append(f"AB: {len(self.veri.ab_df):,}")

        if parca:
            self.durum_var.set(f"Hazır  |  {' • '.join(parca)} kayıt  |  Sorgulayabilirsiniz.")
            self._log("Listeler hazır.")
        else:
            self.durum_var.set("Listeler indirilemedi. İnternet bağlantınızı kontrol edin.")
            self._log("Hiçbir liste yüklenemedi.")

    # ── Yenile ───────────────────────────────────────────────

    def _listeleri_yenile(self):
        if not self.yukleniyor:
            self._listeleri_indir()

    # ── Sorgulama ────────────────────────────────────────────

    def _sorgula(self):
        arama = self.arama_entry.get().strip()
        if not arama:
            messagebox.showinfo("Bilgi", "Lütfen bir firma veya şahıs adı girin.")
            return
        if len(arama) < 2:
            messagebox.showinfo("Bilgi", "En az 2 karakter girin.")
            return
        if self.yukleniyor:
            messagebox.showinfo("Bilgi", "Listeler henüz indiriliyor, lütfen bekleyin.")
            return

        esik = self.esik_var.get()

        # Kaynak filtresi — geçici olarak DataFrame'leri gizle
        orijinal_ofac = self.veri.ofac_yuklendi
        orijinal_ab = self.veri.ab_yuklendi

        if not self.ofac_var.get():
            self.veri.ofac_yuklendi = False
        if not self.ab_var.get():
            self.veri.ab_yuklendi = False

        self.durum_var.set(f"'{arama}' aranıyor...")
        self.root.update_idletasks()

        self._log(f"Sorgu: '{arama}' (eşik: %{esik})")
        baslangic = time.time()

        sonuclar = self.veri.sorgula(arama, esik=esik)

        # Geri yükle
        self.veri.ofac_yuklendi = orijinal_ofac
        self.veri.ab_yuklendi = orijinal_ab

        sure = time.time() - baslangic

        # Tabloyu temizle
        for item in self.tree.get_children():
            self.tree.delete(item)

        if sonuclar:
            for s in sonuclar:
                tag = "tam" if s["Eşleşme"] == "TAM" else "bulanik"
                self.tree.insert("", tk.END, values=(
                    s["Kaynak"], s["İsim"], s["Tip"],
                    s["Program"], s["Benzerlik"], s["Eşleşme"]
                ), tags=(tag,))

            self.durum_var.set(
                f"'{arama}' → {len(sonuclar)} eşleşme bulundu  |  {sure:.1f}s")
            self._log(f"{len(sonuclar)} eşleşme bulundu ({sure:.1f}s).")
        else:
            self.tree.insert("", tk.END, values=(
                "", f"'{arama}' listede bulunamadı.", "", "", "", "TEMİZ"
            ), tags=("temiz",))
            self.durum_var.set(f"'{arama}' → Temiz. Eşleşme yok.  |  {sure:.1f}s")
            self._log(f"Eşleşme bulunamadı ({sure:.1f}s).")

    # ── Temizle ──────────────────────────────────────────────

    def _temizle(self):
        self.arama_entry.delete(0, tk.END)
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.durum_var.set("Hazır.")


# ═════════════════════════════════════════════════════════════
#  GİRİŞ NOKTASI
# ═════════════════════════════════════════════════════════════

def main():
    root = tk.Tk()
    UygulamaGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
