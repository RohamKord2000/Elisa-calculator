# Calculator (Android)

A touch-friendly calculator written in Python with [Kivy](https://kivy.org).

- Live result preview while you type
- Scientific panel (sin, cos, tan, ln, log, √, π, ^, x²) with DEG/RAD switch
- History that is remembered between launches (tap an entry to reuse it)
- Three themes: Slate (matches the icon), Cherry, Light
- Copy result, vibration on key press, long-press DEL to clear all

## Files

| File | What it does |
| --- | --- |
| `main.py` | The screen and buttons |
| `logic.py` | The maths (safe, never uses `eval`) |
| `test_logic.py` | Tests for the maths |
| `buildozer.spec` | Settings for turning the Python app into an APK |
| `assets/icon.png` | The app icon |
| `.github/workflows/build-apk.yml` | Tells GitHub to build the APK for you |

## Try it on your computer

```
pip install kivy pytest
python main.py
python -m pytest
```

## Get the APK from GitHub

1. Push this folder to a GitHub repository (branch `main`).
2. Open the **Actions** tab. The "Build Android APK" job starts by itself.
   The first build takes 20-40 minutes; later ones are faster.
3. When it has a green tick, open the run and download **Calculator-apk**
   from the Artifacts section. Unzip it to get the `.apk`.
4. Copy the `.apk` to your phone and open it. Android will ask you to allow
   "install unknown apps" for your file manager or browser the first time.

### Making a Release (easier downloads)

```
git tag v1.0.0
git push origin v1.0.0
```

GitHub builds again and attaches the APK to a Release, so you can download it
straight from your phone's browser.

## Changing things

- App name under the icon: `title` in `buildozer.spec`
- New version number: `version` in `buildozer.spec`
- Replace the icon: overwrite `assets/icon.png` (square, 512x512 PNG works best)
- Colours: the `THEMES` section at the top of `main.py`

This builds a *debug* APK, which is fine for your own phone. Publishing on
Google Play needs a signed release build (`buildozer android release`) and
a Play developer account.
