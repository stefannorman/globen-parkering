# Parkering Globen

En prenumererbar kalender som varnar när det är svårt att parkera i Globenområdet
(Johanneshov, Stockholm) på grund av evenemang i Avicii Arena, 3Arena, Hovet och Annexet.

**Kalender-URL:**

```
https://stefannorman.github.io/globen-parkering/globen.ics
```

## Vad kalendern innehåller

Varje evenemangsdag blir en post som börjar 2 timmar före start och slutar 4 timmar efter
start. Har en dag flera föreställningar eller matcher täcker posten från första start
minus 2 h till sista start plus 4 h.

| Arena | Nivå | Rubrik |
|---|---|---|
| Avicii Arena | 🔴 | Svårt att parkera |
| 3Arena | 🔴 | Svårt att parkera |
| Hovet | 🟠 | Trångt att parkera |
| Annexet | 🟡 | Lite trångt att parkera |

- Saknas starttid antas 19:00, och det står "Starttid ej publicerad (antar 19:00)" i posten.
- Finns bara insläppstid används den som start.
- Hockeymatcher som Hovet-sajten listar men som spelas i Avicii Arena får Avicii Arenas nivå,
  och samma match som står på två sajter visas bara en gång.
- Säsonger som bara anges som datumintervall, utan enskilda matcher, hoppas över.
- Posterna är markerade som "ledig" (TRANSP:TRANSPARENT) så att de inte blockerar din tid.
- Poster som slutade för mer än ett dygn sedan tas bort.

Kalendern byggs om varje natt kl. 04:15 UTC av GitHub Actions. Tider och marginaler ändras i
[`globen/config.py`](globen/config.py).

Data hämtas från arenornas evenemangssidor (Stockholm Live):
[aviciiarena.se](https://aviciiarena.se/en/events/), [3arena.se](https://3arena.se/en/events/),
[hovetarena.se](https://hovetarena.se/en/events/) och [annexet.se](https://annexet.se/en/events/).

## Prenumerera

### iPhone (Kalender-appen)

1. Öppna **Inställningar** → **Appar** → **Kalender** → **Kalenderkonton** → **Lägg till konto**
   (i äldre iOS: **Inställningar** → **Kalender** → **Konton** → **Lägg till konto**).
2. Välj **Annat** → **Lägg till prenumererad kalender**.
3. Klistra in `https://stefannorman.github.io/globen-parkering/globen.ics` och tryck **Nästa**.
4. Tryck **Spara**.

Tips: Du kan också öppna länken i Safari på telefonen och välja **Prenumerera**.
iOS hämtar kalendern med jämna mellanrum (oftast flera gånger per dygn).

### Google Kalender

Det går bara att lägga till en kalender via URL på datorn:

1. Öppna [calendar.google.com](https://calendar.google.com).
2. I vänstermenyn, klicka på **+** bredvid **Andra kalendrar** → **Från webbadress**.
3. Klistra in `https://stefannorman.github.io/globen-parkering/globen.ics`.
4. Klicka **Lägg till kalender**.

Kalendern synkas sedan till Google Kalender på telefonen. Google uppdaterar prenumererade
kalendrar ungefär en gång per dygn (ibland mer sällan), oavsett vad kalenderfilen ber om.

## Setup (en gång)

### 1. GitHub Pages

> **Obs:** GitHub Pages för ett *privat* repo kräver GitHub Pro/Team. På gratiskontot måste
> repot vara publikt (**Settings** → **General** → längst ner under **Danger Zone** →
> **Change visibility** → **Make public**).

1. Gå till repot på GitHub → **Settings** → **Pages** (i vänstermenyn under *Code and automation*).
2. Under **Build and deployment**:
   - **Source**: välj **Deploy from a branch**.
   - **Branch**: välj **main** och mappen **/docs**, klicka **Save**.
3. Vänta någon minut. Sidan visar sedan "Your site is live at
   https://stefannorman.github.io/globen-parkering/".
4. Kontrollera att https://stefannorman.github.io/globen-parkering/globen.ics laddas ner.

### 2. GitHub Actions

1. **Settings** → **Actions** → **General**:
   - **Actions permissions**: **Allow all actions and reusable workflows** (standard).
   - **Workflow permissions**: standardvärdet räcker, eftersom workflowet själv begär
     `contents: write`. Om pushen ändå nekas: välj **Read and write permissions** och **Save**.
2. Kör en första uppdatering: fliken **Actions** → **Uppdatera kalender** → **Run workflow**.

Schemalagda workflows stängs av automatiskt om repot inte haft någon aktivitet på 60 dagar.
Får du ett mejl om det, gå till **Actions** → **Uppdatera kalender** → **Enable workflow**.

## Köra lokalt

Kräver Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest
python build.py --verbose
```

`build.py` skriver `docs/globen.ics`. Om ingen arena ger några evenemang avslutas den med
felkod 1 och den befintliga kalendern lämnas orörd. Om en enskild arena inte svarar loggas en
varning och de andra används ändå. Filen skrivs bara om när innehållet faktiskt ändrats.

## Struktur

- `build.py` – startpunkt, bygger kalendern.
- `globen/config.py` – arenor, nivåer, tider och nätverksinställningar.
- `globen/parse.py` – läser listsidor och evenemangssidor ("Dates & times").
- `globen/scrape.py` – hämtar sidorna (högst 4 parallella anrop, timeouts, omförsök).
- `globen/ics.py` – skapar kalenderposter och .ics.
- `tests/` – pytest-tester mot sparade sidor i `tests/fixtures/`.
