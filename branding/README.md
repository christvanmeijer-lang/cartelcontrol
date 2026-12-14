# Branding CartelControl

Repo ini adalah RustDesk (AGPL-3.0) yang sudah diberi branding kantor dan diarahkan ke server internal.

## Isi folder ini

| File | Fungsi |
|---|---|
| `branding.json` | Nama aplikasi, nama perusahaan, alamat server, public key, ID paket Android/macOS |
| `logo.png` | Logo sumber (PNG persegi ≥ 1024×1024, latar transparan). Semua ikon dibuat dari sini |
| `apply_branding.py` | Menerapkan semua isi `branding.json` + `logo.png` ke source code |
| `make_placeholder_logo.py` | Membuat logo sementara dari nama aplikasi |

## Mengganti nama atau logo

1. Edit `branding.json` dan/atau timpa `logo.png`.
2. Kalau **nama** yang diganti, mulai dari source upstream yang bersih (lihat "Update ke versi RustDesk terbaru"), karena teks nama lama sudah tertulis di file-file source.
   Kalau hanya **logo** yang diganti, cukup jalankan `python branding/apply_branding.py`.
3. Commit, push, lalu buat tag rilis baru (lihat di bawah).

## Membuat rilis (build semua platform)

Push tag dengan format `vX.Y.Z-N`, contohnya:

```
git tag v1.5.5-2
git push origin v1.5.5-2
```

Cara lain: buka tab **Actions**, pilih **CartelControl Release Build**, klik **Run workflow**, lalu isi nama tag.
Build memakan waktu sekitar 1–2 jam. Hasilnya muncul di halaman **Releases** dengan nama file `cartelcontrol-*`.

| Platform | File |
|---|---|
| Windows | `cartelcontrol-<versi>-x86_64.exe` (installer/portable) dan `.msi` (untuk deploy massal) |
| Android | `cartelcontrol-<versi>-universal-signed.apk` atau versi per arsitektur |
| macOS | `cartelcontrol-<versi>-aarch64.dmg` (Apple Silicon) dan `-x86_64.dmg` (Intel) |
| Linux | `cartelcontrol-<versi>-x86_64.deb`, `.rpm`, `.AppImage` |

## Secret GitHub yang dibutuhkan

| Secret | Isi |
|---|---|
| `ANDROID_SIGNING_KEY` | Isi file keystore (`cartelcontrol-android.jks`) dalam bentuk base64 |
| `ANDROID_ALIAS` | `cartelcontrol` |
| `ANDROID_KEY_STORE_PASSWORD` / `ANDROID_KEY_PASSWORD` | Password keystore |

Keystore beserta password-nya disimpan **di luar repo**, di folder `secrets/` pada PC admin. Folder itu wajib di-backup: tanpa keystore yang sama, update APK tidak bisa dipasang di atas versi lama.

## Server

- Server ID/relay: mesin Tailscale `server` (`100.91.130.45`), paket `rustdesk-server` 1.1.16 sebagai service systemd (`rustdesk-hbbs`, `rustdesk-hbbr`).
- Opsi `-k _` membuat server hanya melayani klien yang memakai public key kantor.
- Port 21115–21119 hanya terbuka di interface `tailscale0` (aturan UFW), jadi setiap perangkat harus tersambung ke Tailscale.
- Cek status server: `systemctl status rustdesk-hbbs rustdesk-hbbr`
- Public key server: `/var/lib/rustdesk-server/id_ed25519.pub`. **Jangan hapus** file `id_ed25519*`, karena semua klien akan berhenti tersambung.

## Update ke versi RustDesk terbaru

```
git remote add upstream https://github.com/rustdesk/rustdesk.git   # cukup sekali
git fetch upstream --tags
# ambil source upstream versi baru ke folder sementara, salin folder branding/ ke sana,
# jalankan apply_branding.py, lalu timpa isi repo ini dengan hasilnya dan commit.
```

Kalau `apply_branding.py` berhenti dengan pesan "pola tidak ditemukan", berarti upstream mengubah file tersebut. Sesuaikan pola di skrip, lalu jalankan ulang.

## Catatan platform

- **Linux:** nama internal paket, binary, dan service tetap `rustdesk`, karena kode Linux bergantung pada nama itu. Nama di menu, ikon, dan teks di aplikasi sudah memakai nama kantor.
- **macOS:** build belum di-sign dengan sertifikat Apple. Saat pertama kali dibuka, klik kanan aplikasi → **Open**, atau jalankan `xattr -cr /Applications/CartelControl.app`.
- **Windows:** build belum di-sign dengan sertifikat code signing, jadi SmartScreen akan menampilkan peringatan. Klik **More info → Run anyway**.
