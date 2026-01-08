"""
Contoh penggunaan sistem klasifikasi klaim dengan fitur verdict.
"""

from classifier import KlasifikasiKlaim


def main():
    """Demo klasifikasi dengan berbagai skenario verdict."""
    
    # =========================================================================
    # KASUS 1: Dokumen Lengkap - Klaim Kesehatan
    # =========================================================================
    kasus_lengkap = """
    Kepada Yth. Bagian Klaim Asuransi,
    
    Dengan ini saya, Budi Santoso (No. Polis: ASR-2024-001234), mengajukan klaim 
    untuk biaya pengobatan yang telah saya keluarkan.
    
    Kronologi kejadian:
    Pada tanggal 15-12-2024, saya mengalami nyeri dada dan sesak napas.
    Saya dibawa ke UGD Rumah Sakit Pusat Pertamina dan didiagnosa 
    Acute Coronary Syndrome, kemudian dirawat inap di ICU selama 5 hari.
    
    Total biaya: Rp 140.000.000
    
    Dokumen yang SUDAH dilampirkan:
    1. Fotokopi KTP
    2. Fotokopi Kartu Asuransi
    3. Surat Rujukan dari dokter
    4. Resume Medis dari RS
    5. Kwitansi asli pembayaran
    
    Hormat saya,
    Budi Santoso
    """
    
    # =========================================================================
    # KASUS 2: Dokumen Tidak Lengkap - Klaim Kecelakaan  
    # =========================================================================
    kasus_tidak_lengkap = """
    LAPORAN KLAIM KECELAKAAN LALU LINTAS
    
    Nama: Ahmad Wijaya
    No. Polis: MOT-2024-005678
    
    Tanggal Kejadian: 20-12-2024
    Lokasi: Jl. Sudirman KM 5, Jakarta Selatan
    
    Saya mengalami kecelakaan motor dan mengalami patah tulang lengan.
    Dirawat di RS Fatmawati selama 7 hari.
    
    Total biaya medis: Rp 45.000.000
    Perbaikan motor: Rp 8.000.000
    
    Dokumen yang saya lampirkan:
    - KTP
    - Kwitansi RS
    
    Mohon segera diproses.
    Ahmad Wijaya
    """
    
    # =========================================================================
    # KASUS 3: Nominal Melebihi Batas - Klaim Properti
    # =========================================================================
    kasus_melebihi_batas = """
    PENGAJUAN KLAIM KEBAKARAN RUMAH
    
    Data Tertanggung:
    Nama: Dewi Lestari
    No. Polis: PROP-2024-111222
    
    Tanggal Kejadian: 05-01-2025
    Lokasi: Jl. Melati No. 15, Bandung
    
    Rumah saya terbakar akibat korsleting listrik. Seluruh isi rumah habis 
    terbakar termasuk perabotan, elektronik, dan kendaraan di garasi.
    
    ESTIMASI KERUGIAN:
    - Bangunan rumah: Rp 800.000.000
    - Perabotan dan elektronik: Rp 150.000.000
    - Mobil di garasi: Rp 250.000.000
    
    TOTAL KLAIM: Rp 1.200.000.000
    
    Dokumen terlampir:
    - KTP
    - Polis Asuransi
    - Laporan Damkar (Pemadam Kebakaran)
    - Foto kerusakan
    - Estimasi kerugian dari penilai independen
    
    Mohon diproses.
    Dewi Lestari
    """
    
    # =========================================================================
    # KASUS 4: Perlu Review - Klaim Jiwa (Dokumen Sebagian)
    # =========================================================================
    kasus_perlu_review = """
    Dengan hormat,
    
    Kami keluarga dari Almarhum Hendra Kusuma (No. Polis: JIW-2023-009999) 
    mengajukan klaim santunan kematian.
    
    Almarhum meninggal dunia pada tanggal 10-12-2024 di RS Cipto Mangunkusumo
    akibat komplikasi diabetes.
    
    Ahli Waris: Siti Rahayu (Istri)
    
    Dokumen yang dilampirkan:
    - Akta Kematian
    - KTP ahli waris
    - Kartu Keluarga
    
    Nominal pertanggungan: Rp 500.000.000
    
    Hormat kami,
    Siti Rahayu
    """
    
    # Inisialisasi classifier
    print("=" * 70)
    print("SISTEM KLASIFIKASI KLAIM ASURANSI - DENGAN FITUR VERDICT")
    print("=" * 70)
    
    try:
        classifier = KlasifikasiKlaim()
        
        # Daftar kasus untuk ditest
        kasus_list = [
            ("KASUS 1: LENGKAP (Kesehatan)", kasus_lengkap),
            ("KASUS 2: TIDAK LENGKAP (Kecelakaan)", kasus_tidak_lengkap),
            ("KASUS 3: MELEBIHI BATAS (Properti)", kasus_melebihi_batas),
            ("KASUS 4: PERLU REVIEW (Jiwa)", kasus_perlu_review),
        ]
        
        # List untuk menyimpan semua hasil
        semua_hasil = []
        
        for label, teks in kasus_list:
            print(f"\n{'='*70}")
            print(f"TEST: {label}")
            print("="*70)
            
            # Klasifikasi
            hasil = classifier.klasifikasi(teks)
            semua_hasil.append(hasil)
            
            # Tampilkan hasil terformat
            print(classifier.format_hasil(hasil))
            
            # Tampilkan verdict summary
            if hasil.verdict:
                v = hasil.verdict
                print(f"\n[VERDICT SUMMARY]")
                print(f"  Status        : {v.status}")
                print(f"  Kelengkapan   : {v.skor_kelengkapan:.0%}")
                print(f"  Dok Tersedia  : {len(v.dokumen_tersedia)}/{len(v.dokumen_tersedia) + len(v.dokumen_kurang)}")
                print(f"  Dok Kurang    : {v.dokumen_kurang if v.dokumen_kurang else 'Tidak ada'}")
                print(f"  Nominal Sesuai: {'Ya' if v.nominal_sesuai else 'TIDAK'}")
        
        # Simpan semua hasil ke file Markdown
        print("\n" + "="*70)
        print("MENYIMPAN HASIL KE FILE...")
        print("="*70)
        filepath = classifier.simpan_batch_ke_file(semua_hasil, "hasil_klasifikasi.md")
        print(f"\n📄 Semua hasil telah disimpan ke: {filepath}")
            
    except ValueError as e:
        print(f"\n❌ ERROR: {e}")
        print("\nCara setup:")
        print("1. Salin file .env.example menjadi .env")
        print("2. Isi GEMINI_API_KEY dengan API key Anda")
        print("3. Dapatkan API key di: https://aistudio.google.com/app/apikey")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        raise


def interactive_mode():
    """Mode interaktif untuk input klaim manual."""
    print("\n" + "=" * 70)
    print("MODE INTERAKTIF - KLASIFIKASI KLAIM")
    print("=" * 70)
    print("Ketik 'exit' untuk keluar")
    print("Ketik 'contoh' untuk melihat contoh format klaim")
    print("-" * 70)
    
    try:
        classifier = KlasifikasiKlaim()
        
        while True:
            print("\nMasukkan teks klaim (akhiri dengan baris kosong):")
            lines = []
            while True:
                line = input()
                if line.lower() == 'exit':
                    print("Terima kasih telah menggunakan sistem klasifikasi klaim.")
                    return
                if line.lower() == 'contoh':
                    print("\nContoh format klaim:")
                    print("-" * 40)
                    print("Saya ingin mengajukan klaim untuk biaya pengobatan di RS XYZ.")
                    print("Saya dirawat inap selama 3 hari karena demam berdarah.")
                    print("Total biaya: Rp 15.000.000")
                    print("Dokumen: KTP, Kartu Asuransi, Kwitansi")
                    print("-" * 40)
                    break
                if not line:
                    break
                lines.append(line)
            
            if lines:
                teks_klaim = "\n".join(lines)
                print("\nMemproses klasifikasi...")
                hasil = classifier.klasifikasi(teks_klaim)
                print(classifier.format_hasil(hasil))
                
                # Tampilkan verdict
                if hasil.verdict:
                    v = hasil.verdict
                    print(f"\n[VERDICT]")
                    print(f"  Status: {v.status}")
                    print(f"  Kelengkapan: {v.skor_kelengkapan:.0%}")
                    if v.dokumen_kurang:
                        print(f"  Dokumen yang kurang: {', '.join(v.dokumen_kurang)}")
                
    except ValueError as e:
        print(f"ERROR: {e}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        interactive_mode()
    else:
        main()
