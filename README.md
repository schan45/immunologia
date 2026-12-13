# Immuno – vizsgafelkészítő

Helyben futó, magyar nyelvű Streamlit alkalmazás, Falus András 12 feltöltött 2026-os diasora és az ellenőrzött régi vizsgakérdésbank alapján.

## Windows (legegyszerűbb)
1. Bontsd ki a ZIP-et egy tetszőleges mappába.
2. Telepíts Python 3.10–3.13-at (ajánlott: 3.12), ha még nincs. Az első indításhoz internet kell a csomagok telepítéséhez.
3. Kattints duplán az `INDITAS_WINDOWS.bat` fájlra. A program helyi böngészőben nyílik meg, rendszerint http://localhost:8501 címen. Ha nem, nyisd meg a terminálban kiírt Local URL-t.
4. A terminált ne zárd be, amíg tanulsz. Kilépés: Ctrl+C a terminálban. Következő alkalommal ugyaninnen indítsd.

## Parancssorból (Windows / macOS / Linux)
A kibontott mappában:
```
python -m venv .venv
```
Windows: `.venv\Scripts\activate` ; macOS/Linux: `source .venv/bin/activate`
```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Funkciók
- 12 magyar nyelvű, egyszerűsített fejezet, saját vázlatok, táblázatok, sematikus görbe, eredeti diaszöveg keresése; 61 kiválasztott eredeti dia képe.
- 13 kulcsábra külön magyarázattal.
- 100 teszttétel: 94 opciós, 6 hiányos; az eredeti forrás és a 2026-os diahivatkozás megőrizve. 86 automatikusan pontozható (62 közvetlen és 24 közvetett), 14 önértékelős kártyával gyakorolható. A vitatható tételeket nem pontozzuk automatikusan.
- 20 esszé: forrás szerinti cím, rövid kulcsszóvázlat és egyszerű magyarázat, bővebb válasz és kapcsolódó dia.
- 3 játék: feleletválasztós, megfordítható önértékelős kártyák bal/jobb gombbal (nem tényleges húzással), igaz/hamis válaszfelismerés. Minden válasz mentve. A körön belüli kérdéslista a böngészőmenethez kötődik, az új kör a mentett haladásból újraépül.
- Esszé- és fejezeti pipák, statisztika, hibajegyzék, CSV-export.

## Adatbázis
Nem kell szerver vagy külön adatbáziskezelő: a Python beépített SQLite modulja létrehozza a `progress.sqlite3` fájlt az app mappájában. A legutóbbi válasz alapján lesz egy kérdés megtanult vagy ismétlendő; a régebbi hibák is megmaradnak a naplóban. Biztonsági másolat: állítsd le az appot, és másold ki a DB-fájlt. Ugyanazon fájl visszamásolása visszaállítja a haladást. A CSV csak a próbálkozásnapló. Ez egyfelhasználós helyi app, nincs fiók vagy eszközök közti felhőszinkron; nyilvános szerveren nem megfelelő többfelhasználós használatra külön hitelesítés/adatbázis nélkül.

## Forrás és korlátok
A fejezetek vizsgaközpontú, saját szavas összefoglalók, nem minden dia teljes magyarázata. Az eredeti diaszöveg automatikusan kinyert és nem tartalmaz minden képfeliratot. A kiválasztott eredeti ábrák be vannak csomagolva. Az eredeti PDF-eket nem kell mellé másolni a futtatáshoz. A korábbi HTML kérdésbank megoldásai és bizonytalansági jelölései változatlanul átvéve; nem történt új teljes tételes könyvi ellenőrzés. A címek alapja a Régi esszétémák_.pdf; az esszéválaszok saját szavas magyarázatok és az előadásokhoz kapcsolódó vázlatok, nem hivatalos megoldókulcsok. A grafikon sematikus, nem kísérleti adat.
