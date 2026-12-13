# Immuno – immunológiai tanulóstúdió

Magyar nyelvű Streamlit tanulóalkalmazás, Supabase e-mail/jelszó bejelentkezéssel és fiókonként elkülönített felhőmentéssel. Helyileg és Streamlit Community Cloudon is fut. A tananyaghoz bejelentkezés szükséges.

## Megőrzött tananyag és működés

- 12 fejezet: összefoglalók, kulcsfogalmak, táblázatok, sematikus válaszgörbe, kereshető eredeti diaszöveg.
- 61 eredeti diakép, 13 magyarázott kulcsábra.
- 100 kereshető tesztkérdés, eredeti azonosítókkal, forrásokkal és bizonytalansági jelzésekkel. 86 automatikusan pontozható (62 közvetlen, 24 közvetett); a 8 bizonytalan és 6 hiányos tétel csak önértékelős kártyával gyakorolható.
- 20 esszé mindkét változata (vázlat/vizsgaválasz és egyszerű magyarázat), részletes kiegészítések és kapcsolódó diák.
- Feleletválasztós kvíz, önértékelős kártyák és igaz/hamis villámkvíz. Jelenleg és korábban elrontott kérdések ismétlése.
- Esszé- és fejezetjelölés, statisztika, válasznapló, játékmódonként tárolt eredmények, magyar ékezetes CSV-export, saját haladás törlése.
- A kérdés akkor megtanult, ha a legutóbbi válasz helyes/tudtam; minden korábbi hiba megmarad. A folyamatban lévő kör a böngészős session része, nem folytatható másik eszközön; a mentett haladás és válaszok igen.

A [data/](./data/) tartalma és a [.streamlit/config.toml](./.streamlit/config.toml) arculati beállításai változatlanok. A kérdések és esszék azonosítóit későbbi frissítésnél se számozd át.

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
2. **Authentication → Settings / User Signups → Allow new users to sign up**: kapcsold **ki** a nyilvános regisztrációt.
3. **Authentication → Users → Add user → Create user**: hozz létre minden felhasználót kézzel, e-mail-címmel és erős jelszóval. Jelöld be az **Auto Confirm User** lehetőséget, hogy ne kelljen megerősítő e-mail. Meghívó helyett közvetlen fióklétrehozást használj.
4. Jegyezd fel a saját fiókod UUID-ját, ha régi SQLite-haladást szeretnél importálni.

Az alkalmazás kizárólag `sign_in_with_password`-öt használ. Nincs regisztrációs, OAuth-, jelszó-visszaállítási vagy e-mailküldési felület. Ehhez a belépési módhoz nincs szükség OAuth callbackre, redirect allowlistre vagy egyedi SMTP-re. A normál tokenlejárati beállítás maradhat: az app a lejárat előtt 60 másodperccel, illetve a következő interakciónál frissíti a tokent. Érvénytelen refresh tokennél újbóli bejelentkezést kér; átmeneti hálózati hibánál megállítja a védett műveletet.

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
6. Nyisd meg az app URL-jét: először kizárólag a magyar belépési oldal jelenjen meg. Próbáld ki a manuálisan létrehozott fiókot, majd a lentiek szerint a mentést és elkülönítést.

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

Minden böngészős session külön Supabase-klienst és memóriabeli auth-tárolót kap a `st.session_state`-ben. Nincs globális/cache-elt autentikált kliens. Csak a statikus tananyag JSON betöltése cache-elt. A jelszó a belépési kérés után törlődik a widgetállapotból; az alkalmazás nem tárolja adatbázisban/fájlban és nem naplózza.

Minden válasz és checkbox-változás mentése automatikus. Sikeres jelzés csak visszaigazolt írás után jelenik meg. Hálózati hiba esetén a függő válasz/módosítás az aktuális sessionben megmarad, és újrapróbálható. A válasz egyedi UUID-ja megakadályozza, hogy elveszett hálózati visszaigazolás miatt kétszer számítson. A függő változás böngészőfrissítéskor vagy kijelentkezéskor elveszhet, ha még nem jutott el a szerverig; offline mentési sor nincs.

Új belépéskor és minden felületi interakciónál visszatöltjük a felhőadatokat. Másik eszközön már megnyitott oldal frissítéséhez használd az oldalsáv **Haladás frissítése** gombját. Nincs folyamatos realtime push. Böngészőfrissítéskor újra be kellhet jelentkezni. A **Kijelentkezés** törli az auth-, navigációs, játék- és checkbox-állapotot. A **Haladás törlése** csak az adott fiók mentett adatait törli, a bejelentkezést megtartja.

## 8. Ellenőrzés és tesztelés

A módosítás helyi ellenőrzésekor **14 automatizált teszt sikeresen lefutott** Python 3.13.2, Streamlit 1.68.0 és supabase-py 2.34.1 mellett. A Python-fájlok fordítása, az importok és a `pip check` is sikeres volt. A séma 33 SQL-utasítása és 4 PL/pgSQL-blokkja PostgreSQL-parserrel szintaktikailag ellenőrzött; ez nem helyettesíti a valódi adatbázison történő futtatást.

Offline automatizált ellenőrzés (valódi Supabase-kulcs nélkül):

```powershell
.venv\Scripts\python.exe -m py_compile app.py auth.py database.py migrate_sqlite.py storage.py tests/live_supabase_check.py
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A [tests/test_app.py](./tests/test_app.py) a Streamlit AppTesttel ellenőrzi a belépési kaput, hibás és sikeres belépést, mind a nyolc oldalt és mindhárom játékot, checkbox-mentést és újratöltést, helyes/hibás válaszokat, külön sessionöket, kijelentkezést, tokenfrissítést és mentési hibák utáni újraküldést. A [tests/test_storage.py](./tests/test_storage.py) ellenőrzi az SQLite-importot, lapozott válasznaplót, CSV-t és a kulcs-/klienselkülönítést. A [tests/test_supabase_client.py](./tests/test_supabase_client.py) a valódi supabase-py SDK-t helyettesített HTTP-válaszokkal vizsgálja, beleértve a tokenfrissítés után használt jogosultsági fejlécet. Az offline tesztek **nem bizonyítják a valódi Supabase Authentication vagy RLS működését**.

Valódi integrációs/RLS teszt: hozz létre **két külön, üres tesztfelhasználót** a Dashboardon, majd:

```powershell
.venv\Scripts\python.exe -m tests.live_supabase_check
```

A [tesztszkript](./tests/live_supabase_check.py) bekéri mindkét fiók e-mailjét/jelszavát; meglévő haladásnál el sem indul. Valódi publishable/anon kulccsal ellenőrzi a mentést, visszatöltést, kétszeres válasz kizárását, a másik fiók adatait, közvetlen idegen INSERT/UPDATE/DELETE kísérleteket, tulajdonos-átírást (WITH CHECK), anonim olvasás tiltását és a saját haladás törlésének elkülönítését. Végül kitakarítja a tesztadatokat. Kizárólag tesztfiókokkal használandó.

### Kézi elfogadási ellenőrzőlista

| Ellenőrzés | Lépések és elvárt eredmény |
| --- | --- |
| Belépési kapu | Kijelentkezve közvetlenül nyisd meg az app URL-jét. Csak belépési mezők, sem tananyag, sem navigáció ne jelenjen meg. |
| Hibás/sikeres belépés | Rossz jelszó: érthető magyar hiba, nincs tartalom. Jó jelszó: teljes alkalmazás, oldalsávban e-mail és Kijelentkezés. |
| Három játék | Mindhárom módban adj helyes/tudtam és hibás/nem tudtam választ. Az Eredmények oldalon legyen mode, eredmény és időpont; CSV-ben ugyanazok az adatok. |
| Kérdésstatisztika | Egy hibás kérdés legyen jelenleg és korábban elrontott. Helyes ismétlés után legyen megtanult, jelenleg hibás listából tűnjön el, korábban hibás listában maradjon. |
| Bizonytalan tételek | A 14 bizonytalan/hiányos kérdés automatikus kvízben ne jelenjen meg; kártyaként igen. A források és jelzések legyenek változatlanok. |
| Esszé és fejezet | Pipálj ki, lépj át a másik esszénézetbe, frissíts, jelentkezz vissza. A jelölés maradjon meg, a pipa kivétele is mentődjön. |
| Kijelentkezés | Játék közben lépj ki, majd másik fiókkal be. Az előző fiók köre, eredménye és checkboxai ne látszódjanak. |
| Két fiók | A és B külön böngészőben/inkognitóban: A mentése ne változtassa meg B adatait; azonos fiók telefonon és gépen ugyanazt a mentést töltse vissza. |
| Tokenfrissítés | Fejlesztői tesztprojektben rövidítsd a JWT élettartamot, várd ki, majd kattints. A mentés tokenfrissítéssel sikerüljön. Visszavont refresh session után új bejelentkezést kérjen. |
| Kapcsolathiba | Tesztkörnyezetben a Streamlit-szerver Supabase-kapcsolatát szakítsd meg. Ne legyen sikeres mentési jelzés; helyreállítás és újrapróbálás után pontosan egy válasz szerepeljen. A telefon internetének megszakítása önmagában a Streamlit-szerver kapcsolatát nem teszteli. |
| Közvetlen RLS | Futtasd a fenti kétfiókos szkriptet: idegen SELECT üres, idegen INSERT/tulajdonos-átírás tiltott, idegen UPDATE/DELETE nem módosít sort. Anonim olvasás tiltott. |
| Mobil | 360–430 px szélességen telefonon/fejlesztői eszközzel: belépés, oldalsáv nyitása, mindhárom játék, pipák, ábrák és CSV. Ne legyen használhatatlanul keskeny gomb vagy levágott bejelentkezési mező. |
| Community Cloud | Friss deploy, hiányzó secrets esetén magyar konfigurációs hiba, helyes secrets esetén belépés/mentés. Reboot után a haladás maradjon meg. |
| Kézi import | Helyi másolaton dry-run, utána üres tesztfiókba import. Második azonos import ne duplázzon, rossz UUID és nem üres másik fiók legyen elutasítva. |

**A valódi Supabase-kapcsolatot, két valódi fiók RLS-ét, telefonos megjelenítést és a Community Cloud deployt helyi, kulcs nélküli ellenőrzés nem tudja igazolni.** Ezekhez a saját projekted és a fenti kézi/integrációs lépések szükségesek.

## Forrás és korlátok

A fejezetek vizsgaközpontú, saját szavas összefoglalók, nem minden dia teljes magyarázatai. Az eredeti diaszöveg automatikusan kinyert és nem tartalmaz minden képfeliratot. A kiválasztott ábrák be vannak csomagolva; az eredeti PDF-ek a futáshoz nem szükségesek. A korábbi HTML kérdésbank megoldásai és bizonytalansági jelölései változatlanok, új teljes tételes könyvi ellenőrzés nem történt. Az esszécímek alapja a Régi esszétémák_.pdf; az esszéválaszok saját szavas magyarázatok és az előadásokhoz kapcsolódó vázlatok, nem hivatalos megoldókulcsok. A válaszgörbe sematikus, nem kísérleti adat.
