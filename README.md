# PRIMAL DIVINITY — Prototype + Multi-AI Training Foundation

## Menjalankan
Buka `index.html` langsung di browser (tanpa server, tanpa internet/API). Python 3.8+ (stdlib) dan Node 18+ hanya untuk pengujian.
```
python training_sandbox/test_sandbox.py   # 18 tes
python training_sandbox/evaluate.py       # evaluasi semua avatar (~35 dtk)
node tests/headless_core.js && node tests/smoke_ui.js
```
## Isi
| File | Fungsi |
|---|---|
| `index.html` | Game: Canvas 2D, View/Editor Mode, God Powers, AI Monitor |
| `pd_core.js` / `pd_engine.js` | Simulasi (tanpa DOM) / mesin keputusan sesuai kontrak |
| `policies.js` | Parameter avatar + ringkasan laporan (dihasilkan `evaluate.py`) |
| `training_contract.json` | Standar bersama: observation, personality, decision, action space, trait evolution, memory, learning, belief, ideology, reward, metrik |
| `claude_training.py` | Claude Avatar ("risk-aware planner") |
| `hybrid_training.py` + `hybrid_config.json` | Host plugin: bobot, aktivasi kondisional, agregasi skor, resolusi konflik |
| `training_sandbox/` | Sim headless, baseline immutable (SHA-256), skenario + seed sama, decision trace, laporan, tes |
| `assets/` | Aset asli (tidak diubah) |

## Kontrol
Seret = geser kamera · roda/cubit = zoom · klik makhluk = detail (kebutuhan, trait, personality, memori, pengetahuan, belief, ikatan) · **Ikuti** = camera follow · Spasi = jeda · 0/1/2/3 = kecepatan ½x/1x/3x/8x (1x = 2 tick/dtk, 1 hari game = 120 dtk).
**View Mode**: panel Kekuatan Dewa (berkah, kutuk, beri benda, pendamping, petir, gunung api, hujan, badai, tinggi/rendah, sungai, danau, rawa, gersang, tumbuhkan). **Editor Mode**: kuas terrain, objek, altar/kolam/pohon keramat/kawah, rumah, spawn manusia/anak/rex/trike, penghapus, pengaturan populasi/lingkungan, **Ekspor skenario** (JSON untuk sandbox). **God Choice**: saat persembahan, timer 5 dtk; pilih Berkah/Kutuk/Abaikan (jika tidak, hasil acak sesuai `p_bless`) dan petir muncul. **AI Monitor**: ganti avatar langsung (baseline/claude/hybrid/impor JSON), statistik keputusan, metrik live, decision trace, perbandingan laporan.

## Sintesis Hybrid AI (ChatGPT + Gemini + Grok + Claude)
Kontribusi tiga AI masuk **tanpa mengubah file asli mereka** (`training_sandbox/contributions/{chatgpt,gemini,grok}/`). Gemini memakai adapter (`training_sandbox/adapters.py`) karena antarmukanya `_contextual_scores`, bukan `.act`.
Hybrid = (1) **parameter dasar campuran** Claude:ChatGPT:Gemini = 2:1:1 (`blend_params`), (2) **18 plugin** (2 Claude, 4 ChatGPT, 4 Gemini, 8 Grok) dengan aktivasi kondisional, (3) resolusi konflik `safety_first`. Grok bersifat dinamis (pengali dihitung ulang tiap keputusan) sehingga masuk ke hybrid lewat 8 plugin-nya, bukan parameter statis.
`python training_sandbox/synthesize.py` membandingkan 9 kandidat penggabungan di seed *tuning* lalu memvalidasi di seed *held-out* (101–113) dan hanya mengadopsi bila ≥ Claude-only (`reports/synthesis_report.json`).
| kandidat | tuning | held-out |
|---|---|---|
| blend_base+all (**diadopsi**) | 0.707 | 0.675 |
| claude_only | 0.695 | 0.663 |
| all_plugins_safety (Claude base + semua plugin) | 0.685 | 0.645 |
Catatan jujur: selisih ≈0.01 kecil dan belum diuji signifikansinya; menumpuk semua plugin di atas parameter Claude saja justru *lebih buruk* daripada Claude-only. Pada evaluasi penuh (5 seed) Grok mandiri (0.718) sedikit di atas hybrid (0.712); hybrid unggul di survival-konsistensi lintas skenario sulit (predator_siege 0.610 vs Grok 0.560, famine 0.718 vs 0.703) tetapi kalah di temperate/devout_world.

## Android & CI
`android/` = proyek Gradle (Kotlin, WebView, `sensorLandscape`, fullscreen) yang menyalin game web apa adanya ke `assets/www` lewat task `syncWeb`. Build lokal: `scripts/build_android.sh` (JDK 17, Android SDK, Gradle 8.9+). 
`.github/workflows/android.yml`: job **test** (tes Python/JS, evaluasi cepat, synthesize) → job **build-apk** (debug APK; release bertanda tangan bila secrets `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` ada) → unggah artifact; tag `v*` melampirkan APK ke GitHub Release.

## Hasil pengujian (dijalankan di lingkungan build)
- `test_sandbox.py`: 18/18 lulus (termasuk integrasi 3 kontribusi AI dan paritas Python↔JS untuk hybrid penuh; kontrak, hash baseline + deteksi tamper, determinisme, dunia identik antar-AI, plugin tidak mengubah core, validasi plugin, resolusi konflik, aktivasi kondisional, plugin rusak tidak crash, **paritas skor Python↔JS 300 kasus, selisih <1e-9**).
- `headless_core.js` (11 cek) dan `smoke_ui.js` (DOM/canvas ter-stub: render, seleksi, 15 god tools, palet editor, ekspor skenario, God Choice) lulus.
- Evaluasi sandbox (5 seed × 4 skenario, komposit 0–1): baseline **0.499**, chatgpt **0.611**, claude **0.637**, gemini **0.677**, hybrid **0.712**, grok **0.718**. Detail: `training_sandbox/reports/evaluation_report.md`.

## Keterbatasan (jujur)
- **Belum diuji di browser sungguhan** (tidak ada browser di lingkungan build); render diuji dengan stub dan peta terrain diperiksa lewat render PIL. Tampilan, performa mobile, dan tata letak panel perlu dicek manual.
- Sandbox Python adalah dunia headless yang disederhanakan (36×36, 13 aksi sama, satu altar); `pd_core.js` lebih kaya (pathfinding BFS, banyak shrine, cuaca, kelahiran, doktrin). Yang identik terjaga hanya kontrak + mesin skor; skor sandbox tidak otomatis sama dengan hasil di game.
- Hipotesis peran tiap AI (PRD 10.3–10.5) hanya teruji sebagai skor komposit di dunia sandbox sederhana; belum ada uji ablasi per-plugin.
- **APK belum pernah dibangun** di lingkungan ini (tidak ada Gradle/Android SDK/jaringan); XML dan workflow hanya divalidasi sintaksnya. Run CI pertama gagal di langkah setup-android (sudah diganti penerimaan lisensi SDK bawaan runner); langkah Gradle belum pernah berjalan. Tidak ada Gradle wrapper (jar biner); CI memakai Gradle 8.9 terpasang.
- Penjinakan, pembangunan rumah, dan pengorbanan diri terimplementasi tetapi jarang/tidak terpicu secara organik dalam run uji (`tamed`/`homes` = 0 pada beberapa seed); jalur penjinakan lewat God Power "Pendamping" teruji.
- Belum ada: audio aset (hanya bunyi WebAudio sederhana), air dangkal tidak bisa dilewati, transisi tepi terrain (autotile) tidak dipakai, sprite karakter khusus (Storm-Touched dst.) belum dimunculkan, simpan/muat dunia, kontrol sentuh hanya geser + cubit zoom, mutasi/evolusi trait sederhana.
- Seluruh aset yang dibutuhkan tersedia; tidak ada aset baru yang dibuat.
