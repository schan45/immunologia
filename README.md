# Immuno – immunológiai tanulóstúdió

Magyar nyelvű Streamlit tanulóalkalmazás, önálló Supabase-regisztrációval, e-mail/jelszó bejelentkezéssel és fiókonként elkülönített felhőmentéssel. Helyileg és Streamlit Community Cloudon is fut. A tananyaghoz bejelentkezés szükséges.

## Megőrzött tananyag és működés

- 12 fejezet: összefoglalók, kulcsfogalmak, táblázatok, sematikus válaszgörbe, kereshető eredeti diaszöveg.
- 61 eredeti diakép, 13 magyarázott kulcsábra.
- Külön **📖 Alapfogalmak, áttekintés** oldal a hozzáadott, 15 oldalas Immunológia vizsgafelkészítő PDF tananyagával: bevezetés, 15 témakör, 41 ábra/illusztráció és 7 táblázat. Az összes rész egy oldalon olvasható; keresés és témakörszűrő segíti az eligazodást. Az oldalsávból és a kezdőoldal gombjáról is megnyitható, az eredeti PDF letölthető.
- 100 kereshető tesztkérdés, eredeti azonosítókkal, forrásokkal és bizonytalansági jelzésekkel. 86 automatikusan pontozható (62 közvetlen, 24 közvetett); a 8 bizonytalan és 6 hiányos tétel csak önértékelős kártyával gyakorolható.
- 20 esszé mindkét változata (vázlat/vizsgaválasz és egyszerű magyarázat), részletes kiegészítések és kapcsolódó diák.
- Feleletválasztós kvíz, önértékelős kártyák és igaz/hamis villámkvíz. Jelenleg és korábban elrontott kérdések ismétlése.
- Esszé- és fejezetjelölés, statisztika, válasznapló, játékmódonként tárolt eredmények, magyar ékezetes CSV-export, saját haladás törlése.
- A kérdés akkor megtanult, ha a legutóbbi válasz helyes/tudtam; minden korábbi hiba megmarad. A folyamatban lévő kör a böngészős session része, nem folytatható másik eszközön; a mentett haladás és válaszok igen.

Az eredeti tananyagfájlok és a [.streamlit/config.toml](./.streamlit/config.toml) arculati beállításai változatlanok. Az új áttekintés a [data/foundations.json](./data/foundations.json) fájlból olvasható, az eredeti képek és a forrás-PDF a [data/foundations/](./data/foundations/) mappába kerültek; deploynál ezeket is töltsd fel. A futtatáshoz nem kell PDF-feldolgozó csomag, a tananyagot előre kinyert statikus fájlok tárolják. A PDF-ben szereplő tanulási útvonal nyomtatott állapotjelzői nem élő felhasználói haladásadatok; a tanulási sorrend és az időbecslések táblázatként olvashatók. A PDF egy 12 kérdéses önellenőrző tesztből csak az első kérdést tartalmazza; az új oldal ezt a kérdést mutatja, a meglévő 100 kérdéses bank és a statisztikák változtatása nélkül. A kérdések és esszék azonosítóit későbbi frissítésnél se számozd át.

## 1. Supabase-projekt és adatbázis

1. Hozz létre egy Supabase-projektet. A Free csomag elegendő a kezdéshez; a mindenkori ingyenes limitek és esetleges inaktivitási szüneteltetés a szolgáltatótól függnek.
2. Nyisd meg az **SQL Editor** felületet, és új lekérdezésbe másold be a [supabase_schema.sql](./supabase_schema.sql) **teljes tartalmát**, majd futtasd. Ne csak az RLS-részletet futtasd: a táblákra, nézetre, függvényekre, jogosultságokra és policy-kra együtt van szükség. PostgreSQL 15+ szükséges a `security_invoker` nézethez (az új Supabase-projektek ezt támogatják).
3. Az API-beállításokban a `public` séma legyen elérhető a Data API számára (szokásos alapbeállítás).
4. A Table Editorban az `attempts`, `essays`, `chapters`, `migration_imports` táblákon legyen bekapcsolva az RLS. A mellékelt SQL ezt elvégzi. A `question_progress` egy nézet, amely a hívó jogosultságával az `attempts` RLS-ét használja.

A fájl újrafuttatható, a meglévő tanulási adatokat nem törli. A táblák és függvények neveit az alkalmazás használja; azokat ne nevezd át külön az SQL-ben.

### Adatmodell és biztonság

| Objektum | Tárolt/számított adat |
| --- | --- |
| `attempts` | Felhasználó, kérdésazonosító, játékmód, válasz, helyesség, UTC-időpont, egyedi válaszazonosító és rendezési sorszám |
| `question_progress` | Válasznaplóból számolt próbálkozások, helyes/hibás darabszám, legutóbbi eredmény és időpont |
| `essays` | Esszéazonosító, megtanult jelölés, módosítás ideje |
| `chapters` | Fejezetazonosító, megtanult jelölés, módosítás ideje |
| `migration_imports` | Kézi importok ellenőrzőösszege, a kétszeres import elkerülésére |

Minden táblában `user_id uuid references auth.users(id)` szerepel. Az RLS feltétele `auth.uid() = user_id`. Csak az `authenticated` szerepkör kap hozzáférést. A checkbox-tábláknál UPDATE esetén a régi sorra USING, az újra WITH CHECK is érvényesül. Az eseménynaplót nem kell módosítani, ezért arra nincs UPDATE-jog. SELECT/INSERT/DELETE saját sorokra engedélyezett; DELETE a saját haladás törléséhez szükséges. A két RPC-függvény `SECURITY INVOKER`, nem kerüli meg az RLS-t. Nincs külön, elavulható kérdésösszesítő tábla.

Az SQL Editort a projektgazda jogosultságával futtatod; ez **nem alkalmas önmagában** az alkalmazás RLS-jének bizonyítására. A lent mellékelt integrációs ellenőrző bejelentkezett felhasználói klienseket használ.

## 2. Authentication beállítása

1. **Authentication → Sign In / Providers → Email**: az e-mail/jelszó bejelentkezés legyen engedélyezve. A Dashboard pontos menüneve verziónként változhat.
2. **Authentication → Settings / User Signups → Allow new users to sign up**: legyen **bekapcsolva** az önálló regisztráció.
3. Az Email szolgáltató beállításainál a **Confirm email** legyen **kikapcsolva**, hogy a regisztráció azonnal munkamenetet adhasson. A felhasználók a kezdőképernyő **Regisztráció** fülén adják meg a megjelenítendő nevet, e-mail-címet és kétszer a legalább 8 karakteres jelszót. A korábban manuálisan létrehozott fiókok továbbra is használhatók.
4. Jegyezd fel a saját fiókod UUID-ját, ha régi SQLite-haladást szeretnél importálni.

A **Bejelentkezés** fül a `sign_in_with_password`, a **Regisztráció** fül a `sign_up` metódust használja. A megjelenítendő név az `options.data.display_name` mezőn keresztül az `auth.users` beépített `user_metadata` adatai közé kerül; nincs külön profiltábla. A jelszó és megerősítése minden beküldés után törlődik az űrlap állapotából, helyi ellenőrzési vagy szolgáltatói hiba esetén is. A név csak egyszerű szövegként jelenik meg az oldalsávban az e-mail-cím és a Kijelentkezés gomb mellett. Korábbi, név nélküli fióknál a megjelenített név „Tanuló”; a korábbi adatok változatlanok.

A Supabase által visszaadott munkamenettel a regisztráló azonnal belép. Ha nem érkezik munkamenet (például az e-mail-megerősítés későbbi visszakapcsolásakor), az alkalmazás tájékoztatást ad, és bejelentkezésig nem enged hozzáférést a tananyaghoz. A [Supabase dokumentációja](https://supabase.com/docs/reference/python/auth-signup) ismerteti a munkamenet és a felhasználói metaadatok kezelését.

**Ehhez a regisztrációs módosításhoz nem kell további SQL, új tábla, trigger, RLS-policy vagy API-kulcs.** A korábban telepített séma marad érvényes. Minden új fióknak saját `auth.users.id` UUID-ja van; a tanulási adatok csak az első mentéskor keletkeznek, így kezdetben üres a haladás. Sem az e-mail-cím, sem a módosítható megjelenítendő név nem jogosultsági azonosító: továbbra is `auth.uid() = user_id` az ellenőrzés alapja. Ha az Allow new users to sign up már be van kapcsolva, a Confirm email pedig ki, nincs további kötelező Supabase-beállítás. A legalább 8 karakteres minimumot a felület ellenőrzi; igény szerint az Email szolgáltató jelszóminimuma is 8-ra állítható a Dashboardon.

Nincs OAuth- vagy jelszó-visszaállítási felület; ehhez a beállításhoz nem kell OAuth callback, redirect allowlist vagy egyedi SMTP. A normál tokenlejárati beállítás maradhat: az app a lejárat előtt 60 másodperccel, illetve a következő interakciónál frissíti a tokent. Érvénytelen refresh tokennél újbóli bejelentkezést kér; átmeneti hálózati hibánál megállítja a védett műveletet.

## 3. Kulcsok és helyi konfiguráció

A Supabase **Project Settings → Data API / API** oldaláról másold ki a **Project URL** értéket. A **Project Settings → API Keys** oldaláról a **publishable key** értéket (`sb_publishable_...`). Régebbi projektben a **legacy anon / public** JWT-kulcs is használható.

**Ne másold be a `service_role`, `sb_secret_...` kulcsot vagy az adatbázis jelszavát.** Az alkalmazás ezeket nem igényli, és a konfigurációellenőrzés a titkos/adminisztratív kulcsot elutasítja.

Másold a [.streamlit/secrets.toml.example](./.streamlit/secrets.toml.example) fájlt `.streamlit/secrets.toml` néven, és töltsd ki:

```toml
SUPABASE_URL = "https://PROJECT_ID.supabase.co"
SUPABASE_KEY = "sb_publishable_..."
```

A cím tényleges URL legyen, Markdown-link és szögletes zárójel nélkül. A `.streamlit/secrets.toml` és `.env` fájlok, helyi SQLite-adatbázisok, virtuális környezetek és Python-cache a [.gitignore](./.gitignore) részei. Korábban Gitbe feltöltött titkot az ignore nem távolít el: ha történt ilyen, vond vissza/cseréld a kulcsot, és távolítsd el a Git követéséből is.

## 4. Helyi indítás

Ajánlott Python: **3.12 vagy 3.13**. A kézi importáló `tomllib` miatt legalább Python 3.11-et igényel. A projekt gyökerében:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Windows alatt az [INDITAS_WINDOWS.bat](./INDITAS_WINDOWS.bat) is használható a konfiguráció kitöltése után. A felület rendszerint `http://localhost:8501` címen érhető el. Helyi futásnál is internetkapcsolat szükséges a belépéshez és mentéshez; a normál app nem ír SQLite-ba.

## 5. Streamlit Community Cloud deploy

1. Töltsd fel a projektet egy GitHub-repositoryba. Legyen benne az összes kód, [requirements.txt](./requirements.txt), [data/](./data/) és [.streamlit/config.toml](./.streamlit/config.toml). A személyes SQLite-mentés és titkos konfiguráció ne kerüljön fel. Ellenőrzés: `git status --short` és `git ls-files`.
2. A [Streamlit Community Cloud](https://share.streamlit.io/) felületén jelentkezz be, majd **Create app / Deploy an app**.
3. Válaszd ki a repositoryt, a kívánt branch-et és a belépési fájlt: **`app.py`**.
4. **Advanced settings**: válassz **Python 3.13**-at (vagy 3.12-t), a **Secrets** mezőbe másold be a fenti két TOML-beállítást a valódi Project URL-lel és publishable kulccsal. A kulcsokat a Cloud Secrets kezeli, nem GitHub.
5. Kattints a **Deploy** gombra. A függőségek a [requirements.txt](./requirements.txt) alapján települnek. Nem kell Docker, külön adatbázisszerver, `packages.txt` vagy fizetős szolgáltatás.
6. Nyisd meg az app URL-jét: először a magyar **Bejelentkezés** és **Regisztráció** fülek jelenjenek meg, tananyag nélkül. Regisztrálj egy új tesztfiókot, ellenőrizd az automatikus belépést és az üres haladást, majd a lentiek szerint a mentést és elkülönítést. A korábbi fiókokkal is próbáld ki a bejelentkezést.

Későbbi GitHub-frissítéskor a Cloud újraindítja az alkalmazást; a haladás Supabase-ben marad. Sémaváltozást külön kell a Supabase SQL Editorban futtatni. Az alkalmazás sem sémalétrehozást, sem SQLite-importot nem indít automatikusan.

## 6. Régi SQLite-haladás kézi importálása

A korábbi [storage.py](./storage.py) változatlanul megmaradt referenciának és a kompatibilitás ellenőrzésére; az app már nem importálja. A projekt átvizsgálásakor nem volt benne `.sqlite`, `.sqlite3` vagy `.db` fájl. Ha a saját gépeden van régi `progress.sqlite3`, azt **ne töröld**. Az `IMMUNO_DB` környezeti változóval korábban választott fájl is importálható, annak pontos útját add meg.

1. Állítsd le a régi alkalmazást, és készíts másolatot az SQLite-fájlról.
2. Hozd létre a Supabase-sémát és a saját, megerősített fiókodat. Az importhoz a célfiók tanulási adatai legyenek **üresek**. Ne tanulj ugyanabban a fiókban az import közben.
3. Helyi ellenőrzés, Supabase-hívás nélkül:

```powershell
.venv\Scripts\python.exe migrate_sqlite.py --sqlite "C:\mentes\progress.sqlite3" --dry-run
```

4. Kézi import, a Dashboardon látható saját User UID-val:

```powershell
.venv\Scripts\python.exe migrate_sqlite.py --sqlite "C:\mentes\progress.sqlite3" --email "sajat@example.com" --user-id "A-SAJAT-FIOK-VALODI-UUID-JA"
```

A jelszót a terminál rejtve kéri, nem parancssori argumentum és nem naplózza. A konfigurációt helyben a `.streamlit/secrets.toml` fájlból olvassa. A belépés után ellenőrzi a fiók UUID-ját, kiírja a célfiókot, majd az `IMPORT <UUID>` begépelését kéri. Kizárólag ennek a hitelesített fióknak a saját RLS-jogosultságait használja; nincs adminisztratív kulcs.

Az importáló csak olvasásra nyitja meg az SQLite-fájlt. Ellenőrzi a válasznapló és a régi összesítés egyezését; eltérésnél leáll, nem dob el csendben adatot. A régi SQLite-időpontok UTC-ként kerülnek át, az azonos másodpercbeli válaszok sorrendje is megmarad. Az esszé- és fejezetazonosítók változatlanok. A szerveroldali import egy tranzakció: hiba esetén nincs részleges mentés. Ugyanazon tartalom újraimportálása nem készít másolatot; hálózati hiba után ugyanaz a parancs újra futtatható. Nem üres célfiókhoz nincs automatikus összeolvasztás. Nagy mentésnél a szolgáltató kérésméret/időkorlátja miatt meghiúsulhat az import; az eredeti fájl ilyenkor is megmarad.

## 7. Munkamenet és mentési hibák

Minden böngészős session külön Supabase-klienst és memóriabeli auth-tárolót kap a `st.session_state`-ben, regisztráció után is. Nincs globális/cache-elt autentikált kliens. Csak a statikus tananyag JSON betöltése cache-elt. A belépési jelszó, valamint a regisztrációs jelszó és megerősítése a beküldés után törlődik a widgetállapotból; az alkalmazás nem tárolja őket külön adatbázisban/fájlban és nem naplózza.

Minden válasz és checkbox-változás mentése automatikus. Sikeres jelzés csak visszaigazolt írás után jelenik meg. Hálózati hiba esetén a függő válasz/módosítás az aktuális sessionben megmarad, és újrapróbálható. A válasz egyedi UUID-ja megakadályozza, hogy elveszett hálózati visszaigazolás miatt kétszer számítson. A függő változás böngészőfrissítéskor vagy kijelentkezéskor elveszhet, ha még nem jutott el a szerverig; offline mentési sor nincs.

Új belépéskor és minden felületi interakciónál visszatöltjük a felhőadatokat. Másik eszközön már megnyitott oldal frissítéséhez használd az oldalsáv **Haladás frissítése** gombját. Nincs folyamatos realtime push. Böngészőfrissítéskor újra be kellhet jelentkezni. A **Kijelentkezés** törli az auth-, navigációs, játék- és checkbox-állapotot. A **Haladás törlése** csak az adott fiók mentett adatait törli, a bejelentkezést megtartja.

## 8. Ellenőrzés és tesztelés

Az alapfogalmak oldal hozzáadása után **20 automatizált teszt sikeresen lefutott** Python 3.13.2, Streamlit 1.68.0 és supabase-py 2.34.1 mellett. Az új oldal tesztje ellenőrzi mind a 16 rész, 41 kép és 7 táblázat megjelenítését, a keresést, a témakörszűrőt és a megoldáskapcsolót. Az eredeti PDF és a csomagolt példány ellenőrzőösszege megegyezik. A Python-fájlok fordítása, az importok és a `pip check` is sikeres volt. A változatlan séma korábbi ellenőrzése 33 SQL-utasítást és 4 PL/pgSQL-blokkot vizsgált PostgreSQL-parserrel; ez nem helyettesíti a valódi adatbázison történő futtatást.

Offline automatizált ellenőrzés (valódi Supabase-kulcs nélkül):

```powershell
.venv\Scripts\python.exe -m py_compile app.py auth.py database.py migrate_sqlite.py storage.py tests/live_supabase_check.py
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A [tests/test_app.py](./tests/test_app.py) a Streamlit AppTesttel ellenőrzi a két kezdőfület, a regisztrációs ellenőrzéseket (7/8 karakteres jelszóhatár, eltérő jelszavak, kötelező mezők), a jelszómezők kiürítését, a szolgáltatói hibák magyar üzeneteit, az automatikus belépést és a munkamenet nélküli regisztráció tiltott tananyagelérését. Vizsgálja az új és korábbi fiók haladásának elkülönítését, a név kizárólag szöveges megjelenítését, továbbá a belépési kaput, hibás és sikeres belépést, mind a kilenc oldalt és mindhárom játékot, checkbox-mentést és újratöltést, helyes/hibás válaszokat, külön sessionöket, kijelentkezést, tokenfrissítést és mentési hibák utáni újraküldést. A [tests/test_storage.py](./tests/test_storage.py) ellenőrzi az SQLite-importot, lapozott válasznaplót, CSV-t és a kulcs-/klienselkülönítést. A [tests/test_supabase_client.py](./tests/test_supabase_client.py) a valódi supabase-py SDK-t helyettesített HTTP-válaszokkal vizsgálja, beleértve a `sign_up` metaadatküldését, az új fiók üres haladását, a regisztrációs tokennel adott mentést és a tokenfrissítés után használt jogosultsági fejlécet. Az offline tesztek **nem bizonyítják a valódi Supabase Authentication vagy RLS működését**.

Valódi integrációs/RLS teszt: a **Regisztráció** fülön hozz létre **két külön tesztfelhasználót**, ellenőrizd az automatikus belépést, a nevet/e-mailt, majd jelentkezz ki. A haladásuk maradjon teljesen üres a szkript indításáig. Korábban a Dashboardon létrehozott üres tesztfiókok is használhatók. Ezután:

```powershell
.venv\Scripts\python.exe -m tests.live_supabase_check
```

A [tesztszkript](./tests/live_supabase_check.py) bekéri mindkét fiók e-mailjét/jelszavát; meglévő haladásnál el sem indul. Valódi publishable/anon kulccsal ellenőrzi a mentést, visszatöltést, kétszeres válasz kizárását, a másik fiók adatait, közvetlen idegen INSERT/UPDATE/DELETE kísérleteket, tulajdonos-átírást (WITH CHECK), anonim olvasás tiltását és a saját haladás törlésének elkülönítését. Végül kitakarítja a tesztadatokat. Kizárólag tesztfiókokkal használandó.

### Kézi elfogadási ellenőrzőlista

| Ellenőrzés | Lépések és elvárt eredmény |
| --- | --- |
| Belépési kapu | Kijelentkezve közvetlenül nyisd meg az app URL-jét. Csak Bejelentkezés/Regisztráció fülek, sem tananyag, sem navigáció ne jelenjen meg. |
| Regisztráció ellenőrzése | Üres név/e-mail, 7 karakteres jelszó vagy eltérő jelszavak: magyar hiba, nincs fióklétrehozási kérés; mindkét jelszómező kiürül. Már létező e-mail és hálózati hiba esetén is érthető üzenet, nincs hozzáférés. |
| Új fiók | Új e-mail, név és egyező legalább 8 karakteres jelszavak: automatikus belépés és üres haladás. A Dashboard felhasználói metaadataiban `display_name`, az oldalsávban név és e-mail jelenjen meg; külön profiltábla nem keletkezik. |
| Munkamenet nélküli regisztráció | Tesztprojektben Confirm email bekapcsolásakor a regisztráció ne nyissa meg a tananyagot munkamenet nélkül. A normál használathoz állítsd vissza kikapcsoltra. |
| Hibás/sikeres belépés | Rossz jelszó: érthető magyar hiba, nincs tartalom. Jó jelszó: teljes alkalmazás, oldalsávban név, e-mail és Kijelentkezés. Korábbi név nélküli fiókban „Tanuló” és a korábbi haladás jelenjen meg. |
| Három játék | Mindhárom módban adj helyes/tudtam és hibás/nem tudtam választ. Az Eredmények oldalon legyen mode, eredmény és időpont; CSV-ben ugyanazok az adatok. |
| Kérdésstatisztika | Egy hibás kérdés legyen jelenleg és korábban elrontott. Helyes ismétlés után legyen megtanult, jelenleg hibás listából tűnjön el, korábban hibás listában maradjon. |
| Bizonytalan tételek | A 14 bizonytalan/hiányos kérdés automatikus kvízben ne jelenjen meg; kártyaként igen. A források és jelzések legyenek változatlanok. |
| Esszé és fejezet | Pipálj ki, lépj át a másik esszénézetbe, frissíts, jelentkezz vissza. A jelölés maradjon meg, a pipa kivétele is mentődjön. |
| Kijelentkezés | Játék közben lépj ki, majd másik fiókkal be. Az előző fiók köre, eredménye és checkboxai ne látszódjanak. |
| Két fiók | A és B külön böngészőben/inkognitóban: A mentése ne változtassa meg B adatait; azonos fiók telefonon és gépen ugyanazt a mentést töltse vissza. |
| Tokenfrissítés | Fejlesztői tesztprojektben rövidítsd a JWT élettartamot, várd ki, majd kattints. A mentés tokenfrissítéssel sikerüljön. Visszavont refresh session után új bejelentkezést kérjen. |
| Kapcsolathiba | Tesztkörnyezetben a Streamlit-szerver Supabase-kapcsolatát szakítsd meg. Ne legyen sikeres mentési jelzés; helyreállítás és újrapróbálás után pontosan egy válasz szerepeljen. A telefon internetének megszakítása önmagában a Streamlit-szerver kapcsolatát nem teszteli. |
| Közvetlen RLS | Futtasd a fenti kétfiókos szkriptet: idegen SELECT üres, idegen INSERT/tulajdonos-átírás tiltott, idegen UPDATE/DELETE nem módosít sort. Anonim olvasás tiltott. |
| Mobil | 360–430 px szélességen telefonon/fejlesztői eszközzel: mindkét kezdőfül, regisztráció, belépés, oldalsáv nyitása, mindhárom játék, pipák, ábrák és CSV. Ne legyen használhatatlanul keskeny gomb vagy levágott űrlapmező. |
| Community Cloud | Friss deploy, hiányzó secrets esetén magyar konfigurációs hiba, helyes secrets esetén belépés/mentés. Reboot után a haladás maradjon meg. |
| Kézi import | Helyi másolaton dry-run, utána üres tesztfiókba import. Második azonos import ne duplázzon, rossz UUID és nem üres másik fiók legyen elutasítva. |

**A valódi Supabase-kapcsolatot, két valódi fiók RLS-ét, telefonos megjelenítést és a Community Cloud deployt helyi, kulcs nélküli ellenőrzés nem tudja igazolni.** Ezekhez a saját projekted és a fenti kézi/integrációs lépések szükségesek.

## Forrás és korlátok

A fejezetek vizsgaközpontú, saját szavas összefoglalók, nem minden dia teljes magyarázatai. Az eredeti diaszöveg automatikusan kinyert és nem tartalmaz minden képfeliratot. A kiválasztott ábrák be vannak csomagolva; az eredeti PDF-ek a futáshoz nem szükségesek. A korábbi HTML kérdésbank megoldásai és bizonytalansági jelölései változatlanok, új teljes tételes könyvi ellenőrzés nem történt. Az esszécímek alapja a Régi esszétémák_.pdf; az esszéválaszok saját szavas magyarázatok és az előadásokhoz kapcsolódó vázlatok, nem hivatalos megoldókulcsok. A válaszgörbe sematikus, nem kísérleti adat.
