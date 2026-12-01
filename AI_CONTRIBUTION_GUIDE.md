# AI Contribution Guide (ChatGPT · Gemini · Grok · Claude)

Semua AI menerima **interface yang sama** (`training_contract.json`). Strategi internal sepenuhnya bebas; hanya bentuk input/output yang distandarkan.

## Aturan
1. Jangan ubah `assets/`, `pd_core.js`, `pd_engine.js`, `training_sandbox/{sim,policy_engine,baseline}.py`, `scenarios.json`, `training_contract.json` (dijaga hash `baseline.sha256`; evaluasi menolak jalan jika berubah).
2. Kontribusi hanya ditaruh di `training_sandbox/contributions/<nama_ai>/`.
3. Tanpa API eksternal saat keputusan; kebijakan harus fungsi murni dari `(obs, params, rng)`.
4. Skor semua aksi di `contract.actions`; hasil akhir 0..1 per metrik dievaluasi dengan seed yang sama untuk semua AI.

## Jalur A — Avatar mandiri
Buat `contributions/<ai>/avatar.py`:
```python
from training_sandbox.policy_engine import score, choose   # opsional, boleh dipakai atau tidak
class Avatar:
    name = "<ai>"
    def __init__(self): self.conflicts = []
    def act(self, obs, prev, rng):          # obs: lihat contract.observation
        scores = {a: 0.0 for a in ACTIONS}  # strategi bebas
        return scores, {}, max(scores, key=scores.get)
def make_policy(): return Avatar()
```
## Jalur B — Plugin untuk Hybrid
`contributions/<ai>/plugins.json` (portabel, juga jalan di `index.html`) :
```json
[{"name":"gemini_biome","owner":"gemini","weight":0.8,"priority":4,
  "when":[["night",">",0.5],["threat","<",0.2]],"delta":{"rest":0.15,"explore":-0.1}}]
```
`when` = AND dari `[fitur, op, nilai]` (fitur di `contract.features`; op `> < >= <=`). `delta` = modifier skor per aksi. Opsional `plugins.py` dengan `PLUGINS=[{..., "fn": lambda obs, f: {"explore": .1}}]` (hanya sandbox; plugin error tidak akan menjatuhkan sandbox).
Hybrid: skor dasar (Claude) → aktivasi kondisional → modifier berbobot → resolusi konflik (`safety_first` default | `priority` | `weighted_sum`, ubah di `hybrid_config.json`) → pilih aksi. Konflik dicatat di decision trace.

## Menguji
```
python training_sandbox/test_sandbox.py     # validasi + paritas Python<->JS
python training_sandbox/evaluate.py         # laporan di training_sandbox/reports/, trace di traces/, perbarui policies.js
```
Avatar baru muncul otomatis di tabel laporan; plugin portabel muncul di dropdown AI Monitor setelah `evaluate.py` (hybrid). Policy JSON bisa juga diimpor manual di AI Monitor: `{"name":"x","params":{...},"plugins":[...],"strategy":"safety_first"}`.

## Status kontribusi
ChatGPT, Gemini, dan Grok sudah terintegrasi (lihat README: Sintesis Hybrid). Untuk menyetel ulang: edit `plugins.json` milik AI terkait lalu jalankan `python training_sandbox/synthesize.py` — config hybrid hanya berubah bila lolos validasi held-out.
