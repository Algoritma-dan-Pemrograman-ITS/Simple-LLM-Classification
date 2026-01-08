"""
Modul utama untuk klasifikasi teks menggunakan Gemini API.
Menggunakan google-genai SDK (versi baru).
"""

import os
import json
import time
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum

from google import genai
from google.genai import types
from google.genai.errors import ServerError
from dotenv import load_dotenv

from config import CLASSIFICATION_CATEGORIES, VALIDATION_RULES, GEMINI_CONFIG


class KategoriKlaim(Enum):
    """Enum untuk kategori klaim."""
    KLAIM_KESEHATAN = "KLAIM_KESEHATAN"
    KLAIM_KECELAKAAN = "KLAIM_KECELAKAAN"
    KLAIM_JIWA = "KLAIM_JIWA"
    KLAIM_PROPERTI = "KLAIM_PROPERTI"
    KLAIM_PERJALANAN = "KLAIM_PERJALANAN"
    KLAIM_TIDAK_VALID = "KLAIM_TIDAK_VALID"


@dataclass
class VerdictKlaim:
    """Hasil verdict kesesuaian klaim dengan rules."""
    status: str  # LENGKAP, TIDAK_LENGKAP, PERLU_REVIEW
    skor_kelengkapan: float  # 0.0 - 1.0
    dokumen_tersedia: list = field(default_factory=list)
    dokumen_kurang: list = field(default_factory=list)
    nominal_klaim: int = 0
    nominal_sesuai: bool = True
    catatan_nominal: str = ""
    tanggal_kejadian: str = ""
    tanggal_klaim: str = ""
    dalam_batas_waktu: bool = True
    catatan_waktu: str = ""
    catatan_tambahan: list = field(default_factory=list)


@dataclass
class HasilKlasifikasi:
    """Hasil klasifikasi dari Gemini."""
    kategori: str
    nama_kategori: str
    confidence_score: float
    alasan: str
    prioritas: str
    dokumen_diperlukan: list = field(default_factory=list)
    batas_waktu_hari: int = 0
    batas_maksimum_klaim: int = 0
    ringkasan_kasus: str = ""
    rekomendasi: str = ""
    verdict: VerdictKlaim = None
    raw_response: dict = field(default_factory=dict)


class KlasifikasiKlaim:
    """
    Kelas untuk melakukan klasifikasi klaim menggunakan Gemini API.
    
    Contoh penggunaan:
        classifier = KlasifikasiKlaim()
        hasil = classifier.klasifikasi(teks_klaim)
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Inisialisasi classifier.
        
        Args:
            api_key: API key untuk Gemini. Jika tidak diberikan, akan dibaca dari env.
        """
        load_dotenv()
        
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY tidak ditemukan. "
                "Set di environment variable atau berikan langsung ke constructor."
            )
        
        # Initialize client dengan API baru
        self.client = genai.Client(api_key=self.api_key)
        self.model_name = GEMINI_CONFIG["model"]
        
        self.categories = CLASSIFICATION_CATEGORIES
        self.rules = VALIDATION_RULES
    
    def _build_prompt(self, teks_klaim: str) -> str:
        """
        Membangun prompt untuk klasifikasi.
        
        Args:
            teks_klaim: Teks klaim yang akan diklasifikasi.
            
        Returns:
            Prompt yang sudah diformat.
        """
        kategori_info = "\n".join([
            f"- {key}: {val['nama']} - {val['deskripsi']}"
            for key, val in self.categories.items()
        ])
        
        prompt = f"""Anda adalah sistem klasifikasi klaim asuransi yang ahli. 
Tugas Anda adalah menganalisis teks klaim berikut dan mengklasifikasikannya ke dalam kategori yang tepat.

## KATEGORI YANG TERSEDIA:
{kategori_info}

## TEKS KLAIM YANG AKAN DIKLASIFIKASI:
\"\"\"
{teks_klaim}
\"\"\"

## INSTRUKSI:
1. Baca dan pahami teks klaim dengan teliti
2. Identifikasi jenis klaim berdasarkan konteks dan kata kunci
3. Tentukan kategori yang paling sesuai
4. Berikan confidence score (0.0 - 1.0) berdasarkan kejelasan informasi
5. Identifikasi dokumen apa saja yang DISEBUTKAN/DILAMPIRKAN dalam teks klaim
6. Ekstrak nominal klaim dalam angka (tanpa Rp, titik, atau koma)
7. Jika informasi tidak jelas atau tidak lengkap, klasifikasikan sebagai KLAIM_TIDAK_VALID

## FORMAT RESPONSE (JSON):
{{
    "kategori": "KODE_KATEGORI",
    "confidence_score": 0.95,
    "alasan": "Penjelasan singkat mengapa klaim ini masuk kategori tersebut",
    "ringkasan_kasus": "Ringkasan singkat dari kasus klaim ini",
    "rekomendasi": "Langkah selanjutnya yang disarankan untuk pemrosesan klaim",
    "entitas_teridentifikasi": {{
        "nama_pengklaim": "nama jika ada",
        "tanggal_kejadian": "tanggal jika ada (format: DD-MM-YYYY jika memungkinkan)",
        "lokasi": "lokasi jika ada",
        "nominal_klaim": 140000000
    }},
    "dokumen_disebutkan": ["KTP", "Kartu Asuransi", "Surat Rujukan", "dll yang disebutkan dalam teks"]
}}

PENTING: 
- "nominal_klaim" harus berupa angka integer, bukan string
- "dokumen_disebutkan" adalah array berisi dokumen yang DISEBUTKAN/DILAMPIRKAN dalam teks klaim

Berikan response dalam format JSON yang valid."""

        return prompt
    
    def klasifikasi(self, teks_klaim: str, max_retries: int = 3) -> HasilKlasifikasi:
        """
        Melakukan klasifikasi terhadap teks klaim.
        
        Args:
            teks_klaim: Teks klaim yang akan diklasifikasi.
            max_retries: Jumlah maksimum retry jika terjadi error server.
            
        Returns:
            HasilKlasifikasi dengan detail kategori dan informasi tambahan.
        """
        if not teks_klaim or not teks_klaim.strip():
            return HasilKlasifikasi(
                kategori="KLAIM_TIDAK_VALID",
                nama_kategori="Klaim Tidak Valid",
                confidence_score=0.0,
                alasan="Teks klaim kosong atau tidak valid",
                prioritas="rendah",
                dokumen_diperlukan=[],
                ringkasan_kasus="Tidak ada informasi",
                rekomendasi="Mohon berikan informasi klaim yang lengkap"
            )
        
        prompt = self._build_prompt(teks_klaim)
        
        for attempt in range(max_retries):
            try:
                # Menggunakan API baru google-genai
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=GEMINI_CONFIG["temperature"],
                        max_output_tokens=GEMINI_CONFIG["max_output_tokens"],
                        response_mime_type="application/json"
                    )
                )
                
                result = json.loads(response.text)
                
                kategori = result.get("kategori", "KLAIM_TIDAK_VALID")
                
                # Validasi kategori
                if kategori not in self.categories:
                    kategori = "KLAIM_TIDAK_VALID"
                
                kategori_info = self.categories.get(kategori, self.categories["KLAIM_TIDAK_VALID"])
                
                # Buat verdict
                verdict = self._buat_verdict(
                    kategori=kategori,
                    result=result,
                    batas_waktu=self.rules["batas_waktu_klaim"].get(kategori, 0),
                    batas_maksimum=self.rules["batas_maksimum_klaim"].get(kategori, 0)
                )
                
                return HasilKlasifikasi(
                    kategori=kategori,
                    nama_kategori=kategori_info["nama"],
                    confidence_score=result.get("confidence_score", 0.0),
                    alasan=result.get("alasan", ""),
                    prioritas=kategori_info["prioritas"],
                    dokumen_diperlukan=self.rules["dokumen_wajib"].get(kategori, []),
                    batas_waktu_hari=self.rules["batas_waktu_klaim"].get(kategori, 0),
                    batas_maksimum_klaim=self.rules["batas_maksimum_klaim"].get(kategori, 0),
                    ringkasan_kasus=result.get("ringkasan_kasus", ""),
                    rekomendasi=result.get("rekomendasi", ""),
                    verdict=verdict,
                    raw_response=result
                )
                
            except ServerError as e:
                # Handle 503 dan error server lainnya dengan retry
                wait_time = (2 ** attempt) + 1  # Exponential backoff: 2, 3, 5 seconds
                print(f"⚠️  Server error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    print(f"   Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    print("   Max retries reached.")
                    return HasilKlasifikasi(
                        kategori="KLAIM_TIDAK_VALID",
                        nama_kategori="Klaim Tidak Valid",
                        confidence_score=0.0,
                        alasan=f"Server overloaded setelah {max_retries} percobaan",
                        prioritas="rendah",
                        ringkasan_kasus="Error: Server tidak tersedia",
                        rekomendasi="Silakan coba lagi dalam beberapa menit"
                    )
                    
            except json.JSONDecodeError as e:
                print(f"Error parsing JSON response: {e}")
                return HasilKlasifikasi(
                    kategori="KLAIM_TIDAK_VALID",
                    nama_kategori="Klaim Tidak Valid",
                    confidence_score=0.0,
                    alasan=f"Gagal memproses response: {str(e)}",
                    prioritas="rendah",
                    ringkasan_kasus="Error dalam pemrosesan",
                    rekomendasi="Silakan coba lagi atau hubungi administrator"
                )
            except Exception as e:
                print(f"Error during classification: {e}")
                raise
        
        # Fallback jika loop selesai tanpa return
        return HasilKlasifikasi(
            kategori="KLAIM_TIDAK_VALID",
            nama_kategori="Klaim Tidak Valid",
            confidence_score=0.0,
            alasan="Gagal memproses klaim",
            prioritas="rendah",
            ringkasan_kasus="Error tidak terduga",
            rekomendasi="Silakan coba lagi"
        )
    
    def _buat_verdict(
        self, 
        kategori: str, 
        result: dict, 
        batas_waktu: int, 
        batas_maksimum: int
    ) -> VerdictKlaim:
        """
        Membuat verdict kesesuaian klaim dengan rules.
        
        Args:
            kategori: Kode kategori klaim.
            result: Response dari Gemini.
            batas_waktu: Batas waktu klaim dalam hari.
            batas_maksimum: Batas maksimum nominal klaim.
            
        Returns:
            VerdictKlaim object.
        """
        dokumen_wajib = self.rules["dokumen_wajib"].get(kategori, [])
        dokumen_disebutkan = result.get("dokumen_disebutkan", [])
        entitas = result.get("entitas_teridentifikasi", {})
        
        # Normalize dokumen untuk perbandingan (lowercase)
        dokumen_wajib_lower = [d.lower() for d in dokumen_wajib]
        dokumen_disebutkan_lower = [d.lower() for d in dokumen_disebutkan]
        
        # Cek dokumen yang tersedia dan kurang
        dokumen_tersedia = []
        dokumen_kurang = []
        
        for doc in dokumen_wajib:
            doc_lower = doc.lower()
            # Cek apakah dokumen disebutkan (partial match)
            found = False
            for mentioned in dokumen_disebutkan_lower:
                if doc_lower in mentioned or mentioned in doc_lower:
                    found = True
                    break
            
            if found:
                dokumen_tersedia.append(doc)
            else:
                dokumen_kurang.append(doc)
        
        # Hitung skor kelengkapan dokumen
        if len(dokumen_wajib) > 0:
            skor_kelengkapan = len(dokumen_tersedia) / len(dokumen_wajib)
        else:
            skor_kelengkapan = 1.0
        
        # Cek nominal klaim
        nominal_klaim = entitas.get("nominal_klaim", 0)
        if isinstance(nominal_klaim, str):
            # Parse string nominal ke integer
            nominal_str = nominal_klaim.replace("Rp", "").replace(".", "").replace(",", "").strip()
            try:
                nominal_klaim = int(nominal_str)
            except ValueError:
                nominal_klaim = 0
        
        nominal_sesuai = True
        catatan_nominal = ""
        if nominal_klaim > 0 and batas_maksimum > 0:
            if nominal_klaim > batas_maksimum:
                nominal_sesuai = False
                catatan_nominal = f"Nominal klaim (Rp {nominal_klaim:,}) melebihi batas maksimum (Rp {batas_maksimum:,})".replace(",", ".")
            else:
                catatan_nominal = f"Nominal klaim (Rp {nominal_klaim:,}) dalam batas yang diperbolehkan".replace(",", ".")
        
        # Cek tanggal (simplified - hanya mencatat)
        tanggal_kejadian = entitas.get("tanggal_kejadian", "")
        tanggal_klaim = datetime.now().strftime("%d-%m-%Y")
        dalam_batas_waktu = True  # Default true, bisa di-implement lebih detail
        catatan_waktu = f"Batas waktu klaim: {batas_waktu} hari sejak kejadian"
        
        # Tentukan status
        catatan_tambahan = []
        
        if skor_kelengkapan >= 1.0 and nominal_sesuai:
            status = "LENGKAP"
            catatan_tambahan.append("✅ Semua dokumen wajib sudah dilampirkan")
        elif skor_kelengkapan >= 0.6:
            status = "PERLU_REVIEW"
            catatan_tambahan.append(f"⚠️ Beberapa dokumen belum dilampirkan ({len(dokumen_kurang)} dokumen)")
        else:
            status = "TIDAK_LENGKAP"
            catatan_tambahan.append(f"❌ Banyak dokumen belum dilampirkan ({len(dokumen_kurang)} dokumen)")
        
        if not nominal_sesuai:
            catatan_tambahan.append("⚠️ Nominal klaim melebihi batas maksimum")
        
        return VerdictKlaim(
            status=status,
            skor_kelengkapan=skor_kelengkapan,
            dokumen_tersedia=dokumen_tersedia,
            dokumen_kurang=dokumen_kurang,
            nominal_klaim=nominal_klaim,
            nominal_sesuai=nominal_sesuai,
            catatan_nominal=catatan_nominal,
            tanggal_kejadian=tanggal_kejadian,
            tanggal_klaim=tanggal_klaim,
            dalam_batas_waktu=dalam_batas_waktu,
            catatan_waktu=catatan_waktu,
            catatan_tambahan=catatan_tambahan
        )
    
    def klasifikasi_batch(self, daftar_klaim: list) -> list:
        """
        Melakukan klasifikasi terhadap multiple klaim sekaligus.
        
        Args:
            daftar_klaim: List berisi teks klaim.
            
        Returns:
            List HasilKlasifikasi untuk setiap klaim.
        """
        return [self.klasifikasi(klaim) for klaim in daftar_klaim]
    
    def format_hasil(self, hasil: HasilKlasifikasi) -> str:
        """
        Format hasil klasifikasi untuk ditampilkan.
        
        Args:
            hasil: HasilKlasifikasi object.
            
        Returns:
            String terformat untuk display.
        """
        # Format confidence sebagai persentase
        confidence_pct = f"{hasil.confidence_score * 100:.1f}%"
        
        # Format nominal klaim
        nominal_str = f"Rp {hasil.batas_maksimum_klaim:,}".replace(",", ".")
        
        # Truncate text yang terlalu panjang
        ringkasan = hasil.ringkasan_kasus[:60] + "..." if len(hasil.ringkasan_kasus) > 60 else hasil.ringkasan_kasus
        alasan = hasil.alasan[:60] + "..." if len(hasil.alasan) > 60 else hasil.alasan
        rekomendasi = hasil.rekomendasi[:60] + "..." if len(hasil.rekomendasi) > 60 else hasil.rekomendasi
        
        output = f"""
╔══════════════════════════════════════════════════════════════════╗
║                    HASIL KLASIFIKASI KLAIM                       ║
╠══════════════════════════════════════════════════════════════════╣
║ Kategori      : {hasil.nama_kategori}
║ Kode          : {hasil.kategori}
║ Confidence    : {confidence_pct}
║ Prioritas     : {hasil.prioritas.upper()}
╠══════════════════════════════════════════════════════════════════╣
║ RINGKASAN KASUS:
║ {ringkasan}
╠══════════════════════════════════════════════════════════════════╣
║ ALASAN KLASIFIKASI:
║ {alasan}
╠══════════════════════════════════════════════════════════════════╣
║ DOKUMEN DIPERLUKAN:"""
        
        for doc in hasil.dokumen_diperlukan[:5]:
            output += f"\n║   • {doc}"
        
        output += f"""
╠══════════════════════════════════════════════════════════════════╣
║ Batas Waktu Klaim     : {hasil.batas_waktu_hari} hari
║ Maksimum Klaim        : {nominal_str}
╠══════════════════════════════════════════════════════════════════╣
║ REKOMENDASI:
║ {rekomendasi}
╚══════════════════════════════════════════════════════════════════╝"""
        
        return output
    
    def format_hasil_markdown(self, hasil: HasilKlasifikasi) -> str:
        """
        Format hasil klasifikasi dalam format Markdown.
        
        Args:
            hasil: HasilKlasifikasi object.
            
        Returns:
            String dalam format Markdown.
        """
        # Format confidence sebagai persentase
        confidence_pct = f"{hasil.confidence_score * 100:.1f}%"
        
        # Format nominal klaim
        nominal_str = f"Rp {hasil.batas_maksimum_klaim:,}".replace(",", ".")
        
        # Format dokumen
        dokumen_list = "\n".join([f"- {doc}" for doc in hasil.dokumen_diperlukan])
        
        # Format entitas jika ada
        entitas = hasil.raw_response.get("entitas_teridentifikasi", {})
        entitas_str = ""
        if entitas:
            entitas_str = f"""
### 📋 Entitas Teridentifikasi

| Field | Nilai |
|-------|-------|
| Nama Pengklaim | {entitas.get('nama_pengklaim', '-')} |
| Tanggal Kejadian | {entitas.get('tanggal_kejadian', '-')} |
| Lokasi | {entitas.get('lokasi', '-')} |
| Nominal Klaim | {entitas.get('nominal_klaim', '-')} |
"""
        
        # Tentukan badge prioritas
        prioritas_badge = {
            "sangat_tinggi": "🔴 **SANGAT TINGGI**",
            "tinggi": "🟠 **TINGGI**",
            "sedang": "🟡 **SEDANG**",
            "rendah": "🟢 **RENDAH**"
        }
        prioritas_display = prioritas_badge.get(hasil.prioritas, hasil.prioritas.upper())
        
        # Format verdict jika ada
        verdict_str = ""
        if hasil.verdict:
            v = hasil.verdict
            
            # Status badge
            status_badge = {
                "LENGKAP": "✅ **LENGKAP**",
                "PERLU_REVIEW": "⚠️ **PERLU REVIEW**",
                "TIDAK_LENGKAP": "❌ **TIDAK LENGKAP**"
            }
            status_display = status_badge.get(v.status, v.status)
            
            # Skor kelengkapan sebagai progress bar
            filled = int(v.skor_kelengkapan * 10)
            empty = 10 - filled
            progress_bar = "█" * filled + "░" * empty
            
            # Dokumen tersedia
            dok_tersedia_str = ""
            if v.dokumen_tersedia:
                dok_tersedia_str = "\n".join([f"  - ✅ {doc}" for doc in v.dokumen_tersedia])
            else:
                dok_tersedia_str = "  - *(tidak ada)*"
            
            # Dokumen kurang
            dok_kurang_str = ""
            if v.dokumen_kurang:
                dok_kurang_str = "\n".join([f"  - ❌ {doc}" for doc in v.dokumen_kurang])
            else:
                dok_kurang_str = "  - *(semua dokumen sudah lengkap)*"
            
            # Catatan tambahan
            catatan_str = "\n".join([f"- {c}" for c in v.catatan_tambahan]) if v.catatan_tambahan else "- Tidak ada catatan"
            
            # Nominal badge
            nominal_badge = "✅" if v.nominal_sesuai else "❌"
            
            verdict_str = f"""
### ⚖️ VERDICT KESESUAIAN

| Status | Skor Kelengkapan |
|--------|------------------|
| {status_display} | {progress_bar} {v.skor_kelengkapan:.0%} |

#### 📑 Kelengkapan Dokumen

**Dokumen Tersedia:**
{dok_tersedia_str}

**Dokumen Kurang:**
{dok_kurang_str}

#### 💰 Kesesuaian Nominal

| Parameter | Status |
|-----------|--------|
| **Nominal Klaim** | Rp {v.nominal_klaim:,} |
| **Status** | {nominal_badge} {'Sesuai' if v.nominal_sesuai else 'Melebihi Batas'} |
| **Catatan** | {v.catatan_nominal or '-'} |

#### ⏰ Kesesuaian Waktu

| Parameter | Nilai |
|-----------|-------|
| **Tanggal Kejadian** | {v.tanggal_kejadian or '-'} |
| **Tanggal Klaim** | {v.tanggal_klaim} |
| **Catatan** | {v.catatan_waktu} |

#### 📋 Catatan Verdict

{catatan_str}
"""
        
        output = f"""## 🏷️ {hasil.nama_kategori}

### 📊 Informasi Klasifikasi

| Parameter | Nilai |
|-----------|-------|
| **Kategori** | {hasil.nama_kategori} |
| **Kode** | `{hasil.kategori}` |
| **Confidence** | {confidence_pct} |
| **Prioritas** | {prioritas_display} |

### 📝 Ringkasan Kasus

> {hasil.ringkasan_kasus}

### 🔍 Alasan Klasifikasi

{hasil.alasan}
{entitas_str}
### 📄 Dokumen Diperlukan

{dokumen_list}

### ⚖️ Ketentuan Klaim

| Ketentuan | Nilai |
|-----------|-------|
| **Batas Waktu** | {hasil.batas_waktu_hari} hari |
| **Maksimum Klaim** | {nominal_str} |
{verdict_str}
### 💡 Rekomendasi

{hasil.rekomendasi}

---
"""
        return output
    
    def simpan_ke_file(
        self, 
        hasil: HasilKlasifikasi, 
        filepath: Optional[str] = None,
        append: bool = False
    ) -> str:
        """
        Menyimpan hasil klasifikasi ke file Markdown.
        
        Args:
            hasil: HasilKlasifikasi object.
            filepath: Path file output. Jika None, akan generate otomatis.
            append: Jika True, akan menambahkan ke file yang sudah ada.
            
        Returns:
            Path file yang disimpan.
        """
        # Generate filepath jika tidak diberikan
        if filepath is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = f"hasil_klasifikasi_{timestamp}.md"
        
        # Format output menggunakan Markdown
        content = self.format_hasil_markdown(hasil)
        
        # Tambahkan header jika append ke file baru atau file tidak ada
        header = ""
        if not append or not os.path.exists(filepath):
            header = f"""# 📋 Laporan Klasifikasi Klaim Asuransi

> **Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}  
> **Powered by:** Gemini AI

---

"""
        
        # Tulis ke file
        mode = "a" if append else "w"
        with open(filepath, mode, encoding="utf-8") as f:
            if header:
                f.write(header)
            f.write(content)
        
        print(f"✅ Hasil klasifikasi disimpan ke: {filepath}")
        return filepath
    
    def simpan_batch_ke_file(
        self, 
        hasil_list: list, 
        filepath: Optional[str] = None
    ) -> str:
        """
        Menyimpan multiple hasil klasifikasi ke satu file Markdown.
        
        Args:
            hasil_list: List of HasilKlasifikasi objects.
            filepath: Path file output. Jika None, akan generate otomatis.
            
        Returns:
            Path file yang disimpan.
        """
        if filepath is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = f"hasil_klasifikasi_batch_{timestamp}.md"
        
        # Simpan pertama tanpa append
        for i, hasil in enumerate(hasil_list):
            self.simpan_ke_file(hasil, filepath, append=(i > 0))
        
        return filepath

