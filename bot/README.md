# Zadatak 1

## Koje ste teme odabrali?

Dodao sam rute za lokacije poslovnica i bankomata (`locations`), investicijske proizvode (`investment_products`) i tečajnu listu (`currency_exchange`). Lokacije i investicijski proizvodi koriste izmišljene podatke za demonstraciju, a tečajevi se dohvaćaju iz Frankfurter API-ja.

## Zašto ste odabrali pojedini tip rute?

Za lokacije i investicije odabrao sam `rag` jer odgovori trebaju biti utemeljeni na pripadajućim Markdown dokumentima. Za tečajeve koristim `llm` rutu s akcijom koja dohvaća podatke iz API-ja. Model oblikuje odgovor iz rezultata akcije, a pri pogrešci dohvata akcija vraća zadanu poruku preko `assistant_message_override`.

## Kako ste birali primjere korisničkih poruka?

Primjere sam pisao na engleskom, s različitim formulacijama iste namjere. Za lokacije uključio sam pitanja o adresama, radnom vremenu i uslugama, za investicije pitanja o proizvodima i rizicima, a za tečajeve prikaz liste i odnos valuta prema euru. Cilj je da router prepozna značenje upita i kad korisnik koristi drukčije riječi.

## Jeste li tijekom provjere uočili dvojbene ili pogrešno klasificirane upite?

Razlikovao sam prikaz tečajne liste od konverzije konkretnog iznosa, koju sam izdvojio na eksperimentalnu granu. U provjeri investicija model je ponavljao dio uputa, pa sam doradio corpus i `response_style`. Kod tečajeva sam uočio da nakon API pogreške model dodaje nepotkrijepljene tečajeve, što sam riješio povratnom porukom iz akcije preko `assistant_message_override`.

# Zadatak 2

## Kako ste modelirali stanje nagradne igre?

Za svaku igru koristim Redis hash. Ključ sadrži prefiks i oznaku igre, primjerice `nagradna_igra:igra_1`. Unutar hasha uz korisnički ID ili korisničko ime spremam redni broj prijave. Prema tom broju određuje se osvojena nagrada iz popisa `PRIZES`.

## Kako sprječavate dvostruku prijavu i dvostruku dodjelu nagrade?

Prije dodjele provjeravam postoji li korisnikov zapis. Ako postoji, vraćam prethodni rezultat bez nove dodjele. Identitet korisnika nije vezan uz razgovor, pa provjera vrijedi i pri prijavi iz novog razgovora.

Zajednički Redis lock štiti provjeru, određivanje rednog broja i zapisivanje. Dok jedna prijava drži lock, druge prijave za istu igru čekaju. Nakon dodjele svih šest nagrada nove se nagrade ne dodjeljuju.

## Zašto ste odabrali korištene Redis strukture ili naredbe?

Hash omogućuje povezivanje korisnika s rednim brojem. Koristim `HGET` za provjeru postojeće prijave, `HLEN` za broj dobitnika i `HSET` za zapis nove prijave. Tako nije potreban zaseban brojač.

Dobitnike nakon završetka mogu dohvatiti naredbom `HGETALL` i poredati prema spremljenim rednim brojevima. Rezultati akcija dostupni su i u Historyju.

## Kako biste resetirali ili pokrenuli novu instancu nagradne igre?

Novu igru pokrenuo bih promjenom `game_id` u `routes.yaml` i ponovnim pokretanjem API-ja naredbom `docker compose restart api`. Nova igra koristila bi novi Redis ključ, a rezultati prethodne ostali bi sačuvani.

# Eksperimentalna konverzija valuta

Ruta `currency_conversion` koristi Ollamu za izdvajanje iznosa i valuta. Python dohvaća tečaj, računa rezultat pomoću `Decimal` i vraća gotovu poruku preko `assistant_message_override`.

Prije provjere može se zasebno učitati model sljedećom PowerShell naredbom, izvan vremenskog ograničenja akcije:

```powershell
Invoke-RestMethod -Uri 'http://localhost:11434/api/generate' -Method Post -ContentType 'application/json' -Body '{"model":"llama3.2:3b","stream":false,"keep_alive":"30m"}' -TimeoutSec 120
```

Pričekati završetak zahtjeva, zatim poslati primjerice `Convert 20 EUR to AUD`. Akcija zadržava model u memoriji pomoću `keep_alive: "30m"`. Poziv za izdvajanje podataka ima timeout 20 sekundi, a cijela akcija 30 sekundi. Zagrijavanje smanjuje trošak početnog učitavanja; ne jamči da će samo generiranje uvijek završiti unutar tih ograničenja.
