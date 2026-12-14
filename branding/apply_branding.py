#!/usr/bin/env python3
"""Terapkan branding kantor ke source RustDesk.

Pemakaian (dari root repo):
    python branding/apply_branding.py

Membaca branding/branding.json dan branding/logo.png. Skrip ini aman dijalankan
ulang: perubahan yang sudah diterapkan akan dilewati. Kalau sebuah pola tidak
ditemukan (misalnya karena upstream RustDesk berubah), skrip berhenti dengan
pesan error yang menyebut file dan pola yang hilang, jadi tidak ada perubahan
setengah jadi yang diam-diam lolos.

Catatan Linux: di Linux nama internal (paket .deb, binary, service systemd)
tetap "rustdesk", karena kode Linux memakai nama itu untuk mencari proses,
service, dan file .desktop. Semua yang dilihat pengguna tetap memakai nama
kantor.
"""

import base64
import io
import json
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Butuh Pillow: pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "branding"
CFG = json.loads((BRAND_DIR / "branding.json").read_text(encoding="utf-8"))

NAME = CFG["app_name"]
COMPANY = CFG["company"]
SERVER = CFG["rendezvous_server"]
KEY = CFG["public_key"]
ANDROID_ID = CFG["android_application_id"]
MAC_BUNDLE = CFG["macos_bundle_id"]
ANDROID_BG = CFG.get("android_icon_background", "#ffffff")

if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{1,30}", NAME):
    sys.exit(f"app_name '{NAME}' harus satu kata huruf/angka tanpa spasi atau tanda baca.")
if "RustDesk" in NAME:
    sys.exit("app_name tidak boleh mengandung kata 'RustDesk'.")

errors = []
changed = 0


def read(path):
    """Baca teks dengan newline dinormalisasi ke \\n; kembalikan juga gaya newline aslinya."""
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), eol


def write(path, text, eol):
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))


def sub(rel, old, new, count=None, regex=False, done=None):
    """Ganti `old` -> `new` di file `rel`.

    Kalau pola tidak ada tapi `done` (atau `new` untuk non-regex) sudah ada,
    perubahan dianggap sudah diterapkan. Selain itu dicatat sebagai error.
    """
    global changed
    path = ROOT / rel
    text, eol = read(path)
    n = len(re.findall(old, text)) if regex else text.count(old)
    if n == 0:
        marker = done if done is not None else (None if regex else new)
        if not marker or marker not in text:
            errors.append(f"{rel}: pola tidak ditemukan: {old[:90]!r}")
        return
    if count is not None and n != count:
        errors.append(f"{rel}: pola {old[:60]!r} muncul {n}x, diharapkan {count}x")
        return
    text = re.sub(old, new, text) if regex else text.replace(old, new)
    write(path, text, eol)
    changed += 1


# ---------------------------------------------------------------- Rust core
CONFIG_RS = "libs/hbb_common/src/config.rs"
sub(CONFIG_RS, 'pub const RENDEZVOUS_SERVERS: &[&str] = &["rs-ny.rustdesk.com"];',
    f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{SERVER}"];', count=1)
sub(CONFIG_RS, 'pub const RS_PUB_KEY: &str = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=";',
    f'pub const RS_PUB_KEY: &str = "{KEY}";', count=1)
# Linux tetap "RustDesk" secara internal (lihat catatan di atas).
sub(CONFIG_RS, 'pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
    'pub static ref APP_NAME: RwLock<String> = RwLock::new(if cfg!(target_os = "linux") '
    f'{{ "RustDesk" }} else {{ "{NAME}" }}.to_owned());', count=1)

COMMON_RS = "src/common.rs"
sub(COMMON_RS,
    'pub fn is_rustdesk() -> bool {\n    hbb_common::config::APP_NAME.read().unwrap().eq("RustDesk")\n}',
    'pub fn is_rustdesk() -> bool {\n    false\n}\n\n'
    '/// Nama yang ditampilkan ke pengguna (sama di semua platform, termasuk Linux).\n'
    '#[inline]\npub fn get_display_app_name() -> String {\n'
    f'    "{NAME}".to_owned()\n}}', count=1)
sub(COMMON_RS, 'pub fn is_custom_client() -> bool {\n    get_app_name() != "RustDesk"\n}',
    'pub fn is_custom_client() -> bool {\n    true\n}', count=1)
# Login/address book: default ke server kantor (port 21114), bukan akun resmi RustDesk.
sub(COMMON_RS, '    "https://admin.rustdesk.com".to_owned()\n}',
    f'    "http://{SERVER}:21114".to_owned()\n}}', count=1)

sub("src/lang.rs", "let app_name = crate::get_app_name();",
    "let app_name = crate::common::get_display_app_name();", count=1)

FFI_RS = "src/flutter_ffi.rs"
sub(FFI_RS, "pub fn main_get_app_name() -> String {\n    get_app_name()\n}",
    "pub fn main_get_app_name() -> String {\n    crate::common::get_display_app_name()\n}", count=1)
sub(FFI_RS, "pub fn main_get_app_name_sync() -> SyncReturn<String> {\n    SyncReturn(get_app_name())\n}",
    "pub fn main_get_app_name_sync() -> SyncReturn<String> {\n"
    "    SyncReturn(crate::common::get_display_app_name())\n}", count=1)

# ---------------------------------------------------------------- Flutter UI
sub("flutter/lib/desktop/widgets/tabbar_widget.dart",
    r'"RustDesk",(\s*style: TextStyle\(fontSize: 13\))', f'"{NAME}",\\1', regex=True,
    done=f'"{NAME}",')

# ---------------------------------------------------------------- Windows
RC = "flutter/windows/runner/Runner.rc"
sub(RC, 'VALUE "CompanyName", "Purslane Tech Pte. Ltd." "\\0"', f'VALUE "CompanyName", "{COMPANY}" "\\0"')
sub(RC, 'VALUE "FileDescription", "RustDesk Remote Desktop" "\\0"', f'VALUE "FileDescription", "{NAME} Remote Desktop" "\\0"')
sub(RC, r'VALUE "LegalCopyright", "Copyright © \d+ Purslane Tech Pte\. Ltd\. All rights reserved\." "\\0"',
    f'VALUE "LegalCopyright", "{COMPANY}. Based on RustDesk (AGPL-3.0)." "\\\\0"', regex=True,
    done=f'VALUE "LegalCopyright", "{COMPANY}.')
sub(RC, 'VALUE "ProductName", "RustDesk" "\\0"', f'VALUE "ProductName", "{NAME}" "\\0"')
sub("flutter/windows/runner/main.cpp", 'std::wstring app_name = L"RustDesk";', f'std::wstring app_name = L"{NAME}";')
# Properti file untuk librustdesk.dll dan installer .exe (portable packer).
for rel in ["Cargo.toml", "libs/portable/Cargo.toml"]:
    sub(rel, r'LegalCopyright = "Copyright © \d+ Purslane Tech Pte\. Ltd\. All rights reserved\."',
        f'LegalCopyright = "{COMPANY}. Based on RustDesk (AGPL-3.0)."\nCompanyName = "{COMPANY}"',
        regex=True, count=1, done=f'CompanyName = "{COMPANY}"')
    sub(rel, 'ProductName = "RustDesk"', f'ProductName = "{NAME}"', count=1)
    sub(rel, 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{NAME} Remote Desktop"', count=1)

# ---------------------------------------------------------------- Android
sub("flutter/android/app/build.gradle", 'applicationId "com.carriez.flutter_hbb"', f'applicationId "{ANDROID_ID}"', count=1)
MANIFEST = "flutter/android/app/src/main/AndroidManifest.xml"
sub(MANIFEST, 'android:label="RustDesk"', f'android:label="{NAME}"')
sub(MANIFEST, 'android:label="RustDesk Input"', f'android:label="{NAME} Input"')
for strings in sorted((ROOT / "flutter/android/app/src/main/res").glob("values*/strings.xml")):
    rel = strings.relative_to(ROOT).as_posix()
    if "RustDesk" in strings.read_text(encoding="utf-8"):
        sub(rel, "RustDesk", NAME)
sub("flutter/android/app/src/main/res/values/ic_launcher_background.xml",
    r'<color name="ic_launcher_background">#[0-9a-fA-F]{6}</color>',
    f'<color name="ic_launcher_background">{ANDROID_BG}</color>', regex=True,
    done=f'<color name="ic_launcher_background">{ANDROID_BG}</color>')

# ---------------------------------------------------------------- macOS
XCCONFIG = "flutter/macos/Runner/Configs/AppInfo.xcconfig"
sub(XCCONFIG, "PRODUCT_NAME = RustDesk", f"PRODUCT_NAME = {NAME}")
sub(XCCONFIG, "PRODUCT_BUNDLE_IDENTIFIER = com.carriez.flutterHbb", f"PRODUCT_BUNDLE_IDENTIFIER = {MAC_BUNDLE}")
sub(XCCONFIG, r"PRODUCT_COPYRIGHT = .*Purslane.*", f"PRODUCT_COPYRIGHT = {COMPANY}. Based on RustDesk (AGPL-3.0).",
    regex=True, done=f"PRODUCT_COPYRIGHT = {COMPANY}.")
for rel in ["flutter/macos/Runner.xcodeproj/project.pbxproj",
            "flutter/macos/Runner.xcodeproj/xcshareddata/xcschemes/Runner.xcscheme",
            "build.py", "res/osx-dist.sh"]:
    sub(rel, "RustDesk.app", f"{NAME}.app")
# Nama modul Swift mengikuti PRODUCT_NAME, jadi xib harus ikut diganti.
sub("flutter/macos/Runner/Base.lproj/MainMenu.xib", 'customModule="RustDesk"', f'customModule="{NAME}"')
sub("build.py", "RustDesk Installer", f"{NAME} Installer")

# ---------------------------------------------------------------- Linux (tampilan saja)
for rel in ["res/rustdesk.desktop", "res/rustdesk-link.desktop"]:
    sub(rel, "Name=RustDesk", f"Name={NAME}", count=1)
sub("flutter/linux/my_application.cc", 'gtk_header_bar_set_title(header_bar, "rustdesk");',
    f'gtk_header_bar_set_title(header_bar, "{NAME}");')
sub("flutter/linux/my_application.cc", 'gtk_window_set_title(window, "rustdesk");',
    f'gtk_window_set_title(window, "{NAME}");')

# ---------------------------------------------------------------- GitHub Actions
WF = ".github/workflows/flutter-build.yml"
# Tanpa server signing milik RustDesk: lewati semua langkah signing Windows.
sub(WF, 'SIGN_BASE_URL: "${{ secrets.SIGN_BASE_URL }}"', "SIGN_BASE_URL: \"${{ secrets.SIGN_BASE_URL || '-2' }}\"")
# macOS: bundle .app memakai nama baru.
sub(WF, "RustDesk.app", f"{NAME}.app")
sub(WF, f"{NAME}.app/Contents/MacOS/RustDesk --version", f"{NAME}.app/Contents/MacOS/{NAME} --version")
# MSI: preprocess.py mencari <app-name>.exe, jadi build dari salinan dist dengan exe yang diganti nama.
sub(WF,
    "          pushd ./res/msi\n          python preprocess.py --arp -d ../../rustdesk\n",
    "          Remove-Item -Recurse -Force ./rustdesk-msi -ErrorAction SilentlyContinue\n"
    "          cp -r ./rustdesk ./rustdesk-msi\n"
    f"          mv ./rustdesk-msi/rustdesk.exe ./rustdesk-msi/{NAME}.exe\n"
    "          pushd ./res/msi\n"
    f"          python preprocess.py --arp -d ../../rustdesk-msi --app-name \"{NAME}\" --manufacturer \"{COMPANY}\"\n",
    count=1)
# Template MSI hanya untuk generator klien RustDesk Server Pro: tidak dipakai.
sub(WF,
    "        if: env.UPLOAD_ARTIFACT == 'true'\n        run: |\n          git checkout -- res/msi\n          cp -r ./rustdesk ./rustdesk-msi-template",
    "        if: false\n        run: |\n          git checkout -- res/msi\n          cp -r ./rustdesk ./rustdesk-msi-template",
    count=1)


def disable_job(job):
    """Tambahkan `if: false` ke sebuah job di flutter-build.yml."""
    global changed
    path = ROOT / WF
    text, eol = read(path)
    lines = text.split("\n")
    try:
        start = lines.index(f"  {job}:")
    except ValueError:
        errors.append(f"{WF}: job '{job}' tidak ditemukan")
        return
    end = start + 1
    while end < len(lines) and not re.match(r"    (steps|uses):", lines[end]) \
            and not re.match(r"  \S", lines[end]):
        end += 1
    header = lines[start + 1:end]
    if "    if: false" in header:
        return
    header = [l for l in header if not re.match(r"    if: ", l)]
    lines[start + 1:end] = ["    if: false"] + header
    write(path, "\n".join(lines), eol)
    changed += 1


# Job yang tidak dibutuhkan kantor (iOS, Windows 7/sciter, riscv, flatpak, web, metadata update resmi).
for job in ["build-for-windows-sciter", "build-rustdesk-ios", "publish-signed-update-metadata",
            "publish_unsigned", "build-rustdesk-linux-riscv64", "build-rustdesk-linux-sciter",
            "build-flatpak", "build-rustdesk-web"]:
    disable_job(job)

# Workflow upstream yang tidak dipakai di repo kantor (CI per-push, nightly terjadwal, F-Droid, dsb.).
for wf in ["ci.yml", "flutter-ci.yml", "flutter-nightly.yml", "fdroid.yml", "update-webpki-roots.yml",
           "pr-evidence-check.yml", "clear-cache.yml"]:
    p = ROOT / ".github/workflows" / wf
    if p.exists():
        p.unlink()
        changed += 1

# Pemicu rilis kantor: push tag vX.Y.Z-N (contoh v1.5.5-1) atau jalankan manual dari tab Actions.
LOWER = NAME.lower()
TAG_WF = f"""name: {NAME} Release Build

on:
  workflow_dispatch:
    inputs:
      tag:
        description: "Nama tag rilis (contoh v1.5.5-1)"
        required: true
  push:
    tags:
      - 'v[0-9]+.[0-9]+.[0-9]+'
      - 'v[0-9]+.[0-9]+.[0-9]+-[0-9]+'

permissions:
  contents: write

jobs:
  run-flutter-tag-build:
    uses: ./.github/workflows/flutter-build.yml
    secrets: inherit
    with:
      upload-artifact: true
      upload-tag: ${{{{ inputs.tag || github.ref_name }}}}
      publish-update-metadata: false

  # File rilis dari build bernama rustdesk-*; ganti menjadi {LOWER}-* agar tim tidak bingung.
  rename-release-assets:
    needs: run-flutter-tag-build
    if: ${{{{ always() }}}}
    runs-on: ubuntu-latest
    steps:
      - name: Rename release assets
        env:
          GH_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
          REPO: ${{{{ github.repository }}}}
          TAG: ${{{{ inputs.tag || github.ref_name }}}}
        run: |
          set -euo pipefail
          release_id=$(gh api "repos/$REPO/releases/tags/$TAG" --jq .id)
          gh api --paginate "repos/$REPO/releases/$release_id/assets" --jq '.[] | "\\(.id) \\(.name)"' |
          while read -r id name; do
            case "$name" in
              rustdesk*) new="{LOWER}${{name#rustdesk}}"
                         echo "$name -> $new"
                         gh api -X PATCH "repos/$REPO/releases/assets/$id" -f name="$new" > /dev/null ;;
            esac
          done
          gh release edit "$TAG" --repo "$REPO" --title "{NAME} $TAG" --prerelease=false
"""
tag_path = ROOT / ".github/workflows/flutter-tag.yml"
if tag_path.read_text(encoding="utf-8") != TAG_WF:
    tag_path.write_bytes(TAG_WF.encode("utf-8"))
    changed += 1

# ---------------------------------------------------------------- Ikon & logo
LOGO_PATH = BRAND_DIR / "logo.png"
if not LOGO_PATH.exists():
    errors.append("branding/logo.png tidak ada (jalankan branding/make_placeholder_logo.py atau taruh logo kantor)")

FONT_CANDIDATES = [
    "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def load_font(size):
    for f in FONT_CANDIDATES:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size=size)


def fit(logo, size, scale=1.0):
    """Logo di tengah kanvas transparan `size` x `size`, menempati `scale` dari kanvas."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = max(1, round(size * scale))
    img = logo.copy()
    img.thumbnail((inner, inner), Image.LANCZOS)
    canvas.alpha_composite(img, ((size - img.width) // 2, (size - img.height) // 2))
    return canvas


def silhouette(img, rgb):
    """Siluet satu warna dari kanal alpha (untuk ikon tray macOS dan notifikasi Android)."""
    alpha = img.getchannel("A")
    out = Image.new("RGBA", img.size, rgb + (0,))
    out.putalpha(alpha)
    return out


def write_png(rel, img):
    global changed
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)
    changed += 1


def write_ico(rel, logo):
    global changed
    sizes = [16, 24, 32, 48, 64, 128, 256]
    fit(logo, 256).save(ROOT / rel, format="ICO", sizes=[(s, s) for s in sizes])
    changed += 1


def write_svg(rel, logo):
    global changed
    buf = io.BytesIO()
    fit(logo, 256).save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode()
    (ROOT / rel).write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="256" height="256" viewBox="0 0 256 256">'
        f'<image width="256" height="256" xlink:href="data:image/png;base64,{b64}"/></svg>\n',
        encoding="utf-8")
    changed += 1


def banner(logo, text_rgb):
    """Logo + nama aplikasi untuk header aplikasi (ditampilkan maks. 300x60)."""
    h = 120
    font = load_font(72)
    icon = fit(logo, h, 0.9)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = tmp.textbbox((0, 0), NAME, font=font)
    w = h + 24 + (r - l) + 8
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.alpha_composite(icon, (0, 0))
    ImageDraw.Draw(img).text((h + 24 - l, (h - (b - t)) // 2 - t), NAME, font=font, fill=text_rgb + (255,))
    return img


if LOGO_PATH.exists():
    logo = Image.open(LOGO_PATH).convert("RGBA")
    bbox = logo.getchannel("A").getbbox()
    if bbox:
        logo = logo.crop(bbox)

    def same_size(rel, scale=1.0):
        size = Image.open(ROOT / rel).size[0]
        write_png(rel, fit(logo, size, scale))

    for rel in ["res/icon.png", "res/32x32.png", "res/64x64.png", "res/128x128.png", "res/128x128@2x.png"]:
        same_size(rel)
    same_size("res/mac-icon.png", 0.8)  # ikon macOS memakai margin transparan
    for rel, rgb in [("res/mac-tray-dark-x2.png", (0, 0, 0)), ("res/mac-tray-light-x2.png", (255, 255, 255))]:
        size = Image.open(ROOT / rel).size
        write_png(rel, silhouette(fit(logo, max(size)), rgb).resize(size, Image.LANCZOS))
    write_ico("res/icon.ico", logo)
    write_ico("res/tray-icon.ico", logo)
    write_ico("flutter/windows/runner/resources/app_icon.ico", logo)
    write_svg("res/scalable.svg", logo)
    write_svg("flutter/assets/icon.svg", logo)

    # Aset Flutter: dipakai untuk ikon di aplikasi, tray, shortcut Windows, dan logo header.
    write_png("flutter/assets/icon.png", fit(logo, 256))
    write_ico("flutter/assets/icon.ico", logo)
    write_png("flutter/assets/logo_light.png", banner(logo, (30, 30, 30)))
    write_png("flutter/assets/logo_dark.png", banner(logo, (240, 240, 240)))
    write_png("flutter/assets/logo.png", banner(logo, (30, 30, 30)))

    # macOS .icns
    fit(logo, 1024, 0.8).save(ROOT / "flutter/macos/Runner/AppIcon.icns", format="ICNS")
    changed += 1

    # Android
    for d in sorted((ROOT / "flutter/android/app/src/main/res").glob("mipmap-*dpi")):
        rel = d.relative_to(ROOT).as_posix()
        for fname, kind in [("ic_launcher.png", "full"), ("ic_launcher_round.png", "round"),
                            ("ic_launcher_foreground.png", "fg"), ("ic_stat_logo.png", "stat")]:
            if not (d / fname).exists():
                continue
            size = Image.open(d / fname).size[0]
            if kind == "full":
                img = fit(logo, size, 0.9)
            elif kind == "round":
                bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                ImageDraw.Draw(bg).ellipse((0, 0, size - 1, size - 1), fill=ANDROID_BG)
                bg.alpha_composite(fit(logo, size, 0.62))
                img = bg
            elif kind == "fg":
                img = fit(logo, size, 0.55)  # zona aman ikon adaptif (66%)
            else:
                img = silhouette(fit(logo, size, 0.9), (255, 255, 255))
            write_png(f"{rel}/{fname}", img)

# ---------------------------------------------------------------- Selesai
if errors:
    print("GAGAL - pola berikut tidak cocok (mungkin upstream berubah):")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print(f"Branding '{NAME}' diterapkan ({changed} perubahan). Server: {SERVER}")
