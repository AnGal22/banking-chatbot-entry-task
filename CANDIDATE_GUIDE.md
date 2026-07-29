# Banking Chatbot — vodič za kandidata

## 1. Uvod

Ovaj repozitorij sadrži lokalno pokrenutu demonstracijsku aplikaciju bankarskog chatbota koja se koristi za praktični dio selekcijskog procesa za poziciju **Chatbot QA & Developer**.

Aplikacija demonstrira nekoliko čestih chatbot koncepata:

- semantičko prepoznavanje namjere i odabir rute;
- generiranje odgovora uz dohvat znanja (RAG);
- determinističke odgovore;
- odgovore koje generira jezični model (LLM);
- predaju razgovora ljudskom agentu;
- akcije koje koriste kontekst izvođenja, Redis ili vanjski API;
- spremanje razgovora, ocjenjivanje odgovora i Excel export za kasniju analizu.

Ovo je demonstracijsko okruženje. Nije povezano sa stvarnim bankovnim računima ili produkcijskim bankarskim sustavima te ne implementira produkcijsku autentikaciju i autorizaciju.

### Područje rada kandidata

Ako u pojedinom zadatku nije izričito navedeno drukčije, promjene je potrebno raditi **isključivo unutar direktorija `bot/`**.

Ostatak repozitorija smije se čitati kako bi se razumio rad aplikacije, ali programski kod u direktorijima `core/`, `api/` i `frontend/` smatra se dijelom već pripremljene platforme.

Područje rada kandidata sadrži:

```text
bot/
├── actions/          # Python akcije koje se izvršavaju nakon odabira rute
├── corpus/           # Markdown dokumenti koji služe kao RAG izvori znanja
├── routes.yaml       # Pozdravna poruka, rute, primjeri i fallback
└── settings.yaml     # Postavke LLM-a, embeddinga, routera i RAG-a
```

## 2. Arhitektura sustava

Lokalno okruženje sastoji se od četiriju servisa:

| Servis | Namjena | Lokalna adresa |
|---|---|---|
| Frontend | Sučelje za razgovor i pregled povijesti | `http://localhost:5173` |
| API | Sprema razgovore i pokreće chatbot engine | `http://localhost:8000` |
| Ollama | Lokalno izvršava chat i embedding modele | `http://localhost:11434` |
| Redis | Sprema kratkotrajno ili dijeljeno stanje akcija | `localhost:6379` |

SQLite podaci spremaju se u `data/app.db`. Docker volumeni čuvaju preuzete Ollama modele, Redis podatke i frontend dependencies između uobičajenih ponovnih pokretanja.

### Tok obrade poruke

```mermaid
flowchart TD
    U[Korisnik u pregledniku] -->|šalje poruku| FE[Frontend<br/>React]
    FE -->|HTTP zahtjev| API[FastAPI]
    API --> DB[(SQLite<br/>razgovori i poruke)]
    API --> CE[Chat engine]
    CE --> SR[Semantički router]
    SR -->|embedding upita| OLLAMA[Ollama]
    SR --> D{Pronađena ruta<br/>iznad thresholda?}

    D -->|ne| FB[Fallback odgovor]
    D -->|da| ACT{Ruta ima<br/>on_enter akciju?}

    ACT -->|da| ACTION[Python action proces]
    ACT -->|ne| TYPE{Tip rute}
    ACTION -->|stanje| REDIS[(Redis)]
    ACTION -->|vanjski podaci| EXT[Vanjski API]
    ACTION -->|ActionResult| TYPE

    TYPE -->|static| STATIC[Static response]
    TYPE -->|handoff| HANDOFF[Handoff response]
    TYPE -->|llm| LLM[LLM odgovor]
    TYPE -->|rag| RAG[RAG dohvat]

    RAG --> CORPUS[Markdown dokumenti<br/>bot/corpus]
    RAG -->|relevantni chunkovi| LLM
    LLM --> OLLAMA

    FB --> SAVE[Spremanje rezultata]
    STATIC --> SAVE
    HANDOFF --> SAVE
    LLM --> SAVE
    SAVE --> DB
    SAVE -->|odgovor| FE
```

Router koristi embeddinge, a ne traži samo potpuno podudaranje ključnih riječi. Primjeri na ruti zato opisuju značenje poruka koje trebaju završiti na toj ruti; oni nisu konačan popis dopuštenih rečenica.

### Sažetak obrade

1. API spremi korisničku poruku.
2. Semantički router usporedi poruku s primjerima svih ruta.
3. Odabire se najsličnija ruta ako rezultat prelazi zadani prag (`threshold`).
4. Ako ruta definira `on_enter`, izvršava se pripadajuća akcija.
5. Tip rute određuje kako se priprema odgovor.
6. Odgovor, ruta, RAG izvori i rezultat akcije spremaju se u bazu.

## 3. Preduvjeti

Za pokretanje su potrebni:

- Docker Desktop s podrškom za Docker Compose;
- dovoljno slobodnog prostora za Docker imageove i lokalne Ollama modele;
- slobodni lokalni portovi `5173`, `8000`, `11434` i `6379`;
- internetska veza tijekom prvog pokretanja radi preuzimanja imageova, dependenciesa i Ollama modela;
- moderan internetski preglednik.

Pri korištenju priloženog Docker okruženja nije potrebno zasebno instalirati Python, Node.js, Redis ili Ollamu.

## 4. Pokretanje aplikacije

Sve naredbe izvršavaju se iz korijenskog direktorija repozitorija.

### Prvo pokretanje

```bash
docker compose up --build
```

Prvo pokretanje može trajati nekoliko minuta jer Docker mora izgraditi API image, a Ollama mora preuzeti:

- `llama3.2:3b` za generiranje chat odgovora;
- `nomic-embed-text` za semantički routing i RAG dohvat.

Pričekajte da API prijavi uspješan završetak pokretanja aplikacije. Zatim otvorite:

```text
http://localhost:5173
```

### Pokretanje u pozadini

```bash
docker compose up -d --build
```

Korisne dijagnostičke naredbe:

```bash
docker compose ps
docker compose logs -f api
docker compose logs -f ollama
docker compose logs -f redis
```

Zaustavljanje okruženja bez brisanja spremljenih volumena:

```bash
docker compose down
```

### Primjena promjena iz direktorija `bot/`

Lokalni direktorij `bot/` montiran je u API container. Rute, embeddings i RAG dokumenti ipak se učitavaju pri pokretanju API-ja. Nakon izmjene `routes.yaml`, `settings.yaml`, corpus dokumenata ili akcija potrebno je ponovno pokrenuti API:

```bash
docker compose restart api
```

Za promjene ograničene na `bot/` u pravilu nije potreban potpuni rebuild.

### Brza provjera

API health endpoint dostupan je na:

```text
http://localhost:8000/health
```

Očekivani odgovor:

```json
{"status":"ok"}
```

Ako se frontend otvori prije nego što je API spreman, pričekajte da završi početno učitavanje modela i osvježite stranicu.

## 5. Korištenje sučelja

Ekran **Chat** podržava dva načina pokretanja sesije:

- **Anonymous user** — razgovor ima vlastiti ID, ali nema trajni identitet korisnika;
- **Known user** — kontekst akcije dodatno dobiva `user_id` i/ili `username`.

Ta razlika važna je kada akcija sprema stanje. Stanje može pripadati samo jednom razgovoru ili poznatom korisniku kroz više različitih razgovora.

Ekran **History** prikazuje spremljene razgovore, prepoznate rute, ocjene, handoff informacije, dohvaćene RAG chunkove i rezultate akcija. Gumb **Export Excel** izvozi sve spremljene sesije i sve njihove poruke, neovisno o tome koji je razgovor trenutačno odabran na ekranu.

## 6. Konfiguracija bota

### `settings.yaml`

Datoteka definira zajedničke postavke izvođenja (iskreno nisam siguran kako bi ovo radilo vjerojatno na još nekoliko mjesta treba prilagoditi pa preporučujem da radite prema defaultnim postavkama, a u slučaju da trebate slabiji model zbog nemogućnosti pokretanja ovog modela javite mi se na ivan.doslic@rba.hr pa ćemo smisliti nešto):

```yaml
llm:
  provider: ollama
  model: llama3.2:3b
  temperature: 0.2

embeddings:
  provider: ollama
  model: nomic-embed-text

router:
  threshold: 0.55
  top_k_examples: 3

rag:
  chunk_size: 700
  chunk_overlap: 100
  top_k: 3
```

- `temperature` utječe na raznolikost odgovora koje generira LLM.
- `threshold` je minimalna semantička sličnost potrebna za odabir rute. Poruka ispod tog praga koristi fallback.
- `top_k_examples` određuje koliko se najsličnijih primjera čuva za debugging.
- `chunk_size` i `chunk_overlap` određuju kako se corpus dokumenti dijele.
- `top_k` određuje koliko se RAG chunkova dohvaća za jedan odgovor.

Niži routing threshold prihvatit će više poruka, ali povećava vjerojatnost pogrešno odabrane rute. Viši threshold proizvodi više fallback odgovora.

### `routes.yaml`

Datoteka sadrži:

- početnu pozdravnu poruku;
- popis ruta;
- fallback odgovor.

Svaka ruta mora imati:

```yaml
- id: unique_machine_readable_id
  name: Human Readable Name
  description: Precise description of the route intent.
  type: rag
  examples:
    - Example user message
```

`id` mora biti jedinstven. Primjeri trebaju biti realistični, semantički raznoliki i dovoljno precizni da odvoje rutu od susjednih namjera.

Nije potrebno dodavati velik broj gotovo jednakih primjera. Bolje je koristiti manji skup koji pokriva različite prirodne načine izražavanja iste namjere.

## 7. Tipovi ruta

### 7.1 RAG ruta

`type: rag` koristi se kada odgovor mora biti utemeljen na jednom ili više održavanih dokumenata znanja.

Postojeći primjer:

```yaml
- id: card_blocking
  name: Card Blocking
  description: User wants to block, freeze, or report a lost or stolen card.
  type: rag
  corpus:
    - corpus/card_blocking.md
  examples:
    - I lost my card
    - My card was stolen
    - Freeze my credit card
  response_style: >
    Be calm, concise, and action-oriented. Tell the user what to do immediately.
```

Framework čita navedene Markdown datoteke, dijeli ih na chunkove, izrađuje embeddinge, dohvaća najrelevantnije dijelove i prosljeđuje ih LLM-u kao kontekst.

RAG je prikladan kada:

- informacije dolaze iz pravilnika, opisa proizvoda, procedura ili često postavljanih pitanja;
- sadržaj treba biti moguće održavati bez izmjene Python koda;
- asistent ne smije izmišljati činjenice koje nisu u izvoru.

Postojeća ruta `loan_info` pokazuje isti tip uz dokument `corpus/loans.md`.

Dobar corpus dokument jasan je, činjeničan i strukturiran Markdown naslovima. U dokument ne treba stavljati upute ili činjenice koje nisu povezane s pripadajućom rutom.

### 7.2 Statička ruta

`type: static` koristi se kada odgovor mora biti determinističan i nije potrebno LLM generiranje.

Postojeći primjer:

```yaml
- id: account_balance
  name: Account Balance
  description: User asks about their balance, transactions, or personal account data.
  type: static
  examples:
    - What is my account balance?
    - Show my latest transactions
    - Did my salary arrive?
  static_response: >
    I cannot access real account data in this demo.
```

Statička ruta prikladna je za fiksne obavijesti, pravni tekst, nepodržane mogućnosti i druge odgovore čiji sadržaj ne smije varirati.

### 7.3 LLM ruta

`type: llm` koristi se kada odgovor smije biti razgovorno generiran i nije mu potreban corpus.

Postojeći primjer:

```yaml
- id: small_talk
  name: Small Talk
  description: Greeting, thanks, goodbye, or general casual conversation.
  type: llm
  examples:
    - Hello
    - Thanks
    - Who are you?
  response_style: >
    Be friendly and brief. Explain that you are a demo banking assistant.
```

LLM ruta može prije generiranja odgovora izvršiti akciju. Akcija tada dostavlja činjenice iz trenutnog izvođenja, a LLM ih pretvara u prirodan odgovor. Redis counter i vremenska prognoza koriste taj obrazac.

### 7.4 Handoff ruta

`type: handoff` koristi se kada razgovor treba označiti za preuzimanje od strane ljudske podrške.

Postojeći primjer:

```yaml
- id: agent_handoff
  name: Agent Handoff
  description: User explicitly wants to speak to a human agent.
  type: handoff
  examples:
    - I want to talk to a human
    - Connect me to customer support
    - This chatbot is not helping
  handoff_message: >
    I understand. I will mark this conversation for handoff to a human agent.
```

Ruta vraća konfiguriranu poruku i razgovor označava statusom `handoff_requested`. U produkcijskom sustavu drugi bi servis takav razgovor dodijelio agentu.

### 7.5 Fallback

Fallback se koristi kada nijedna ruta ne dosegne postavljeni prag semantičke sličnosti:

```yaml
fallback:
  id: fallback
  response: >
    I am not sure which banking topic this belongs to. Could you rephrase your question?
```

Fallback nije obična ruta i nisu mu potrebni primjeri.

## 8. Akcije ruta

Akcija izvršava deterministički posao koji ne treba prepustiti LLM-u, primjerice:

- čitanje ili izmjenu stanja;
- validaciju poslovnih pravila;
- pozivanje API-ja;
- izvođenje izračuna;
- odluku je li operacija uspjela;
- zahtjev za handoff;
- vraćanje potpuno definiranog odgovora.

Akcija se konfigurira pomoću `on_enter`:

```yaml
on_enter:
  script: actions/example.py
  timeout_seconds: 5
  config:
    example_option: example_value
```

Nakon odabira rute framework pokreće skriptu kao zaseban Python proces. Framework joj šalje JSON kroz standardni ulaz, a akcija mora vratiti točno jedan JSON rezultat kroz standardni izlaz.

Zaseban proces daje jasno sučelje i vremensko ograničenje. Detalji implementacije akcije pritom nisu izravno povezani s chatbot engineom.

### Ulaz akcije

Akcije koriste priloženi SDK:

```python
from core.actions_sdk import ActionInput, ActionResult, run_action
```

Objekt `ActionInput` sadrži:

```text
event                       trenutačno "route_entry"
user.user_id                ID poznatog korisnika, ako postoji
user.username               korisničko ime, ako postoji
user.is_anonymous           je li sesija bez poznatog identiteta
conversation.conversation_id
message.text                izvorna korisnička poruka
route.id
route.name
route.description
config                      vrijednosti iz routes.yaml
```

### Rezultat akcije

Akcija mora vratiti `ActionResult`:

```python
return ActionResult(
    ok=True,
    variables={"result": 42},
    llm_context="The calculated result is 42.",
)
```

Dostupna polja:

| Polje | Namjena |
|---|---|
| `ok` | Označava je li operacija uspjela |
| `variables` | Strukturirane vrijednosti spremljene uz poruku i vidljive u Historyju/exportu |
| `llm_context` | Autoritativne runtime činjenice proslijeđene LLM-u |
| `assistant_message_override` | Preskače generiranje i koristi ovaj točno zadani odgovor |
| `handoff_requested` | Iz akcije traži predaju razgovora agentu |
| `error` | Dijagnostički opis pogreške |

`variables` treba ostati strojno čitljiv, dok se u `llm_context` stavljaju samo činjenice potrebne za oblikovanje odgovora.

Svaka izvršiva akcija završava s:

```python
if __name__ == "__main__":
    run_action(handle)
```

Nije dopušteno ispisivati debugging tekst na standardni izlaz jer framework ondje očekuje valjan JSON.

## 9. Primjer Redis countera

Ruta `redis_counter` jest `llm` ruta s `on_enter` akcijom:

```yaml
on_enter:
  script: actions/redis_counter_demo.py
  timeout_seconds: 5
  config:
    counter_prefix: demo_counter
```

Akcija dohvaća konfigurirani Redis client:

```python
redis_client = get_redis_client()
```

Unutar Dockera SDK čita `REDIS_URL=redis://redis:6379/0`. Akcija zato ne sadrži hardkodirane detalje Docker mreže.

Akcija izrađuje ključ s namespaceom:

```text
demo_counter:anonymous:<conversation_id>
```

ili za poznatog korisnika:

```text
demo_counter:user:<user_id-or-username>
```

Zatim izvršava:

```python
current_value = redis_client.incr(redis_key)
```

`INCR` je atomska operacija: čak i ako više zahtjeva stigne gotovo istodobno, Redis povećava vrijednost kao jednu nedjeljivu operaciju. Vraćena vrijednost sprema se u `variables` i opisuje u `llm_context`. LLM je zadužen samo za formuliranje odgovora; ne smije izračunati ili izmisliti vrijednost countera.

### Zašto su identitet i dizajn ključa važni?

Anonimni razgovor ne smije slučajno dijeliti stanje sa svim ostalim anonimnim razgovorima. Poznatom korisniku može biti potrebno stanje koje se prenosi kroz više njegovih razgovora. Redis ključ zato treba uključivati odgovarajući scope vlasnika.

Ključeve uvijek treba smjestiti u namespace kako različite funkcionalnosti ne bi prebrisale jedna drugu:

```text
<feature>:<entity-type>:<entity-id>
```

Primjeri:

```text
rate_limit:user:u123
survey_completed:conversation:abc-123
preferences:user:u123
```

### Korisne Redis operacije

Python client pruža standardne Redis operacije. Česti obrasci su:

| Potreba | Python primjer | Napomena |
|---|---|---|
| Čitanje vrijednosti | `client.get(key)` | Vraća `None` ako ključ ne postoji |
| Spremanje vrijednosti | `client.set(key, value)` | Prepisuje postojeću vrijednost |
| Privremeno spremanje | `client.set(key, value, ex=3600)` | Istječe nakon 3.600 sekundi |
| Povećavanje broja | `client.incr(key)` | Atomski counter |
| Provjera postojanja | `client.exists(key)` | Korisno prije opcionalnog čitanja |
| Dodavanje roka trajanja | `client.expire(key, 3600)` | Sprječava trajno čuvanje privremenog stanja |
| Provjera roka | `client.ttl(key)` | Vraća preostalo vrijeme života |
| Spremanje polja objekta | `client.hset(key, mapping={...})` | Redis hash |
| Čitanje polja objekta | `client.hgetall(key)` | Vraća cijeli hash |
| Dodavanje jedinstvenih članova | `client.sadd(key, value)` | Redis set ignorira duplikate |
| Provjera članstva | `client.sismember(key, value)` | Korisno za jednokratno sudjelovanje |
| Brisanje ključa | `client.delete(key)` | Koristiti samo unutar predviđenog namespacea |

Redis je prikladan za malo i brzo operativno stanje, ali nije zamjena za svaki bazni sustav. Potrebno je razmotriti rok trajanja, imenovanje ključeva, konkurentno izvođenje i potrebnu trajnost podataka.

U Redis ključeve ili rezultate akcija ne treba spremati tajne ili nepotrebne osobne podatke.

## 10. Primjer vremenske prognoze

Ruta `weather_lookup` demonstrira akciju koja poziva vanjski HTTP API.

Konfiguracija rute sadrži vrijednosti koje je moguće promijeniti bez izmjene Python koda:

```yaml
config:
  location_name: Zagreb
  latitude: 45.8150
  longitude: 15.9819
```

Akcija:

1. čita lokaciju iz `action_input.config`;
2. pomoću `requests.get` poziva javni Open-Meteo API;
3. postavlja HTTP timeout;
4. prijavljuje neuspješne HTTP statuse;
5. izdvaja temperaturu, weather code i brzinu vjetra;
6. vraća sirove vrijednosti u `variables`, a činjenice potrebne za odgovor u `llm_context`.

Ovakva podjela ima namjenu:

- API pruža aktualne i autoritativne podatke;
- Python validira i normalizira odgovor;
- LLM samo prirodno objašnjava rezultat;
- konfiguracija ostaje u `routes.yaml` umjesto da se duplicira u kodu;
- timeout akcije sprječava da spori vanjski servis blokira sustav unedogled.

Ako akcija izazove exception, SDK vraća strukturirani neuspješan rezultat. Chatbot tada treba objasniti da operaciju nije moguće izvršiti, umjesto da izmisli aktualne podatke.

Pri implementaciji akcije koja koristi vanjski API potrebno je razmotriti:

- timeout zahtjeva;
- HTTP odgovore koji nisu uspješni;
- polja koja nedostaju ili imaju neočekivani oblik;
- mjerne jedinice i tipove podataka;
- potrebu za API ključem;
- podatke koje je sigurno prikazati u pogrešci;
- treba li rezultat privremeno spremiti u Redis.

## 11. Odabir odgovarajuće implementacije

| Zahtjev | Preporučeni pristup |
|---|---|
| Odgovor iz održavanih dokumenata | RAG ruta + Markdown corpus |
| Uvijek vratiti potpuno isti tekst | Statička ruta |
| Općeniti razgovorni odgovor | LLM ruta |
| Predaja ljudskoj podršci | Handoff ruta |
| Čitanje/promjena stanja ili poslovna pravila | Akcija rute |
| Dohvat aktualnih vanjskih podataka | Akcija koja poziva API |
| Čuvanje manjeg stanja između poruka | Akcija koja koristi Redis |
| Fiksni runtime rezultat bez generiranja | Akcija s `assistant_message_override` |

Jedna ruta može kombinirati više pristupa. Primjerice, RAG ruta može dohvatiti opću politiku, dok akcija pruža rezultat operacije specifičan za korisnika. Runtime činjenice iz akcije uvijek su autoritativne.

## 12. Smjernice za rad i provjeru

Za svaku promjenu potrebno je:

1. zadržati implementaciju unutar `bot/`, osim ako zadatak kaže drukčije;
2. koristiti jedinstven ID rute;
3. dodati raznolike primjere poruka;
4. održavano znanje spremiti u `bot/corpus/`;
5. determinističku poslovnu logiku smjestiti u akciju;
6. ponovno pokrenuti API;
7. testirati uspješne, neuspješne i dvosmislene poruke;
8. u Historyju provjeriti prepoznatu rutu i rezultat akcije;
9. provjeriti anonimnog i poznatog korisnika kada je identitet važan;
10. potvrditi da fallback i nepovezane rute i dalje ispravno rade.

Korisna QA pitanja:

- Dolazi li očekivana poruka na novu rutu?
- Dolaze li parafraze na istu rutu?
- Hvata li ruta pogrešno poruke susjednih namjera?
- Je li odgovor utemeljen na očekivanom corpus dokumentu?
- Vraća li akcija strukturirane vrijednosti koje je moguće analizirati?
- Što se događa kada Redis ili vanjski API nije dostupan?
- Je li stanje vezano uz ispravan razgovor ili korisnika?
- Ponaša li se ponovljeno izvođenje ispravno?
- Je li spremljena povijest korisna za naknadnu analizu?

## 13. Praktični zadaci

Ako pojedini zadatak izričito ne proširi opseg, cijela implementacija zadatka mora ostati unutar direktorija `bot/`.

### Zadatak 1 — Proširenje bankarskih tema

Postojeći chatbot pokriva samo manji broj bankarskih tema. Potrebno ga je proširiti novim rutama koje pokrivaju bankarske teme koje trenutačno nisu podržane.

#### Zahtjevi

1. Osmislite i implementirajte **najmanje tri nove rute**.
2. Teme novih ruta birate samostalno, bilo bi lijepo da su povezane s bankarstvom.
3. Najmanje jedna nova ruta mora biti tipa `rag`.
4. Za svaku novu rutu definirajte:
   - jedinstveni `id`;
   - jasan naziv i opis namjere;
   - odgovarajući tip rute;
   - dovoljno raznolike primjere korisničkih poruka za semantički routing;
   - sva dodatna polja obavezna za odabrani tip rute.
5. Za svaku novu RAG rutu dodajte najmanje jedan odgovarajući Markdown dokument u `bot/corpus/` i povežite ga s rutom.
6. Sadržaj odgovora i RAG dokumenata treba biti smislen, jasan i primjeren demonstracijskom bankarskom chatbotu.
7. Postojeće rute moraju nastaviti ispravno raditi.
8. Sve implementacijske promjene moraju ostati unutar direktorija `bot/`.

#### Što je potrebno provjeriti

Za svaku dodanu rutu ručno provjerite najmanje:

- prepoznaje li nekoliko različito formuliranih poruka iste namjere;
- završava li očito nepovezana poruka na drugoj odgovarajućoj ruti ili fallbacku;
- koristi li RAG ruta očekivani corpus dokument;
- odgovara li sadržaj odgovora odabranom tipu i namjeni rute;
- utječu li novi primjeri negativno na prepoznavanje postojećih ruta.

Rezultate je moguće provjeriti na ekranu **History**, gdje su vidljivi prepoznata ruta i dohvaćeni RAG dokumenti.

#### Kratko obrazloženje — neobavezno

Po želji možete priložiti kratko obrazloženje:

- koje ste teme odabrali;
- zašto ste odabrali pojedini tip rute;
- kako ste birali primjere korisničkih poruka;
- jeste li tijekom provjere uočili dvojbene ili pogrešno klasificirane upite.

Obrazloženje nije obavezno i ne mora biti opširno. Važniji su kvaliteta implementacije i ponašanje chatbota.

### Zadatak 2 — Nagradna igra „Najbrži prst”

Demo banka želi putem chatbota provesti nagradnu igru po načelu „najbrži prst”. Potrebno je dodati rutu i pripadajuću funkcionalnost koja korisnicima omogućuje prijavu u nagradnu igru te odmah vraća rezultat prijave.

Nagradni fond sastoji se od ukupno šest nagrada koje se dodjeljuju redoslijedom valjanih prijava:

1. osobni automobil;
2. prijenosno računalo;
3. mobilni telefon;
4. privjesak za ključeve;
5. privjesak za ključeve;
6. privjesak za ključeve.

Prvi valjano prijavljeni korisnik osvaja prvu nagradu, drugi korisnik drugu nagradu i tako redom do iscrpljenja nagradnog fonda.

#### Zahtjevi

1. Dodajte novu rutu za prijavu u nagradnu igru.
2. Implementirajte akciju koja evidentira prijavu i određuje njezin rezultat.
3. U nagradnoj igri mogu sudjelovati samo prijavljeni, odnosno poznati korisnici. Anonimnom korisniku nije dopušteno sudjelovanje i mora dobiti jasnu obavijest o razlogu.
4. Svaki poznati korisnik može valjano sudjelovati samo jednom i osvojiti najviše jednu nagradu, neovisno o tome iz koliko razgovora pokuša pristupiti igri.
5. Sustav mora dodjeljivati nagrade točnim redoslijedom i ne smije istu pojedinačnu nagradu dodijeliti dvama korisnicima.
6. Nakon dodjele svih šest nagrada svaki sljedeći korisnik mora dobiti informaciju da je nagradni fond iscrpljen.
7. Rezultat akcije mora sadržavati strukturirane podatke dovoljne za naknadnu provjeru i analizu ishoda prijave.
8. Potrebno je ispravno obraditi tehničku pogrešku bez obećavanja nagrade koju sustav nije pouzdano evidentirao.
9. Sve implementacijske promjene moraju ostati unutar direktorija `bot/`.

#### Tehnička napomena

Više korisnika može pokušati sudjelovati gotovo istodobno. Implementacija zato mora voditi računa o dijeljenom stanju i konkurentnim zahtjevima. Redis servis već je dostupan u projektu i namijenjen je upravo ovakvim scenarijima.

Način modeliranja podataka, izbor Redis struktura i naredbi te oblik rezultata akcije prepušteni su vama.

U direktoriju `bot/corpus/` nalazi se i simulirani dokument `pravila_nagradne_igre_najbrzi_prst.md` s dodatnim informacijama o igri.

#### Što je potrebno provjeriti

Provjerite najmanje sljedeće scenarije:

- anonimni korisnik pokušava sudjelovati;
- prvi poznati korisnik uspješno osvaja prvu nagradu;
- isti korisnik pokušava sudjelovati ponovno u istom razgovoru;
- isti korisnik pokušava sudjelovati iz novog razgovora;
- različiti korisnici redom osvajaju preostale nagrade;
- sedmi valjani korisnik pokušava sudjelovati nakon što je fond iscrpljen;
- sadržaj `ActionResult` objekta odgovara stvarnom ishodu prijave;
- postojeće, nepovezane rute i dalje ispravno rade.

Pri osmišljavanju rješenja razmotrite i što bi se dogodilo kada bi dvije prijave stigle u gotovo istom trenutku. Također, razmislite kako bismo došli do tih prijava kad igra završi?

#### Kratko obrazloženje — neobavezno

Po želji možete ukratko opisati:

- kako ste modelirali stanje nagradne igre;
- kako sprječavate dvostruku prijavu i dvostruku dodjelu nagrade;
- zašto ste odabrali korištene Redis strukture ili naredbe;
- kako biste resetirali ili pokrenuli novu instancu nagradne igre.

Obrazloženje nije obavezno. Ponašanje implementacije i mogućnost provjere rezultata važniji su od opširne dokumentacije.

### Zadatak 3 — Analiza povijesti razgovora

U priloženoj bazi nalazi se 100 sintetičkih razgovora različitih korisnika s chatbotom. Razgovori sadrže kombinaciju uspješnih i problematičnih interakcija, korisničkih ocjena, prepoznatih ruta, fallback odgovora, handoffova, RAG rezultata i rezultata akcija.

Vaš je zadatak analizirati povijest razgovora i pripremiti izvještaj koji timu pomaže razumjeti:

- kako se chatbot trenutačno ponaša;
- koje su njegove glavne prednosti i slabosti;
- gdje korisnici nailaze na poteškoće;
- kako korisnici doživljavaju njegove odgovore;
- koje bi dijelove trebalo prioritetno poboljšavati u sljedećim iteracijama.

Nemojte se ograničiti samo na navedena pitanja. Uključite i druge nalaze za koje smatrate da bi bili korisni timu koji odlučuje o daljnjem razvoju chatbota.

#### Pristup podacima

Na ekranu **History** moguće je preuzeti Excel datoteku koja sadrži sve razgovore i poruke. Export nije povezan s trenutačno odabranim razgovorom, nego uvijek obuhvaća cijelu povijest.

Excel datoteka sadrži dvije kartice:

- `Conversations` — jedan red po sesiji razgovora;
- `Messages` — jedan red po poruci, uključujući rutu, ocjenu, handoff, RAG izvore i rezultat akcije.

Podatke možete analizirati alatom po vlastitom izboru. Nije potrebno mijenjati aplikaciju ili bazu.

#### Očekivani sadržaj analize

Izvještaj treba sadržavati najmanje:

1. kratak opis pristupa i podataka koje ste analizirali;
2. pregled najvažnijih metrika i raspodjela koje smatrate relevantnima;
3. analizu prepoznatih ruta, fallbackova i handoffova;
4. analizu korisničkih ocjena i drugih signala zadovoljstva ili nezadovoljstva;
5. kvalitativni pregled odabranih razgovora ili poruka;
6. uočene probleme, rubne slučajeve i ograničenja chatbota;
7. jasno izdvojene zaključke;
8. prioritizirane preporuke za sljedeće korake razvoja.

Uključite **najmanje dvije smislene vizualizacije** koje podupiru zaključke. Vizualizacija treba pomoći razumijevanju nalaza, a ne služiti samo kao dekoracija.

Možete istražiti i teme poput:

- udjela i raspodjele ruta;
- tema koje često završavaju fallbackom;
- razlika u ocjenama među rutama;
- ponašanja anonimnih i poznatih korisnika;
- uspješnosti handoff iskustva;
- korisnosti dohvaćenih RAG dokumenata;
- podudarnosti odgovora s rezultatom akcije;
- problema u višekoračnim razgovorima;
- nedostajućih tema ili funkcionalnosti;
- kvalitete samog dataseta i ograničenja zaključaka koji se iz njega mogu izvesti.

Ovaj popis nije checklist svih analiza koje morate napraviti. Odaberite metode i dubinu koje najbolje podupiru vaše zaključke.

#### Važna napomena o interpretaciji

Dataset ne sadrži potpunu ručno označenu ground-truth klasifikaciju svake korisničke namjere. Zbog toga prepoznatu rutu nije ispravno automatski smatrati točnom rutom.

Jasno odvojite:

- činjenice iz podataka;
- metrike koje ste izračunali;
- vlastitu interpretaciju;
- pretpostavke i ograničenja analize.

Korisnička ocjena također nije sama po sebi potpuna mjera kvalitete. Dio poruka nema ocjenu, a negativna ocjena može biti posljedica routinga, sadržaja odgovora, ograničenja funkcionalnosti ili korisničkog očekivanja.

#### Format predaje

Sav materijal za ovaj zadatak spremite u direktorij `analysis/`.

Glavni rezultat može biti:

- Markdown izvještaj (`.md`); ili
- Jupyter bilježnica (`.ipynb`) koja kombinira kod, statistike, grafove i komentare.
