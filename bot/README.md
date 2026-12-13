# Zadatak 1

## Koje ste teme odabrali?

Dodao sam rute za lokacije poslovnica i bankomata (`locations`), investicijske proizvode (`investment_products`), plaćanja i transfere (`payments_info`), štedne račune (`savings_accounts`), tečajnu listu (`currency_exchange`) i konverziju iznosa (`currency_conversion`). Plaćanja, trajne naloge i štednju za dijete odabrao sam na temelju nepodržanih upita pronađenih u analizi razgovora. Bankarski proizvodi, uvjeti i naknade u dokumentima su izmišljeni demo podaci, a tečajevi se dohvaćaju iz Frankfurter API-ja.

## Zašto ste odabrali pojedini tip rute?

Za lokacije, investicije, plaćanja i štednju odabrao sam `rag` jer odgovori trebaju biti utemeljeni na pripadajućim Markdown dokumentima. Za tečajeve koristim `llm` rutu s akcijom koja dohvaća podatke iz API-ja. Model oblikuje odgovor iz rezultata akcije, a pri pogrešci dohvata akcija vraća zadanu poruku preko `assistant_message_override`. Konverzija je `static` ruta s akcijom jer Python računa iznos i vraća gotov odgovor. Informativne rute za plaćanja i štednju ne izvršavaju transakcije niti otvaraju račune.

Za konverziju sam prvotno planirao LLM-om izdvojiti iznos i valute iz slobodno formuliranog upita u JSON, a zatim dohvatiti tečaj i izračunati rezultat u Pythonu. Na laptopu s CPU izvođenjem pojavljivali su se timeouti: poziv modelu imao je limit od 20 sekundi, a cijela akcija 30 sekundi. Zato sada koristim jednostavan format poput `20 EUR to USD`, a za drukčije formulacije asistent traži taj format. Python dohvaća tečaj i računa iznos bez pozivanja razgovornog LLM-a.

## Kako ste birali primjere korisničkih poruka?

Primjere sam pisao na engleskom, s različitim formulacijama iste namjere. Za lokacije uključio sam pitanja o adresama, radnom vremenu i uslugama, za investicije pitanja o proizvodima i rizicima, za plaćanja SEPA transfere, naknade i trajne naloge, a za štednju otvaranje računa i dokumentaciju za dijete. Tečajnu listu razlikujem od konverzije konkretnog iznosa. Cilj je da router prepozna značenje upita i kad korisnik koristi drukčije riječi.

## Jeste li tijekom provjere uočili dvojbene ili pogrešno klasificirane upite?

Razlikovao sam prikaz tečajne liste od konverzije konkretnog iznosa. U provjeri investicija model je ponavljao dio uputa pa sam doradio corpus i `response_style`. Kod tečajeva sam uočio da nakon API pogreške model dodaje nepotkrijepljene tečajeve, što sam riješio povratnom porukom iz akcije preko `assistant_message_override`.

Kod novih ruta upit o promjeni iznosa automatskog mjesečnog plaćanja prvo je završio na štednji. Zbog toga sam primjere plaćanja proširio formulacijama za automatske i ponavljajuće transfere.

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

# Napomena o lokalnom okruženju

Pri rješavanju problema s lokalnim pokretanjem promijenio sam baznu sliku u `Dockerfile` iz `python:3.12-slim` u `python:3.14-slim`. Projekt u `pyproject.toml` zahtijeva Python `>=3.13`. To je jedina izmjena Dockerfilea i odnosi se na pripremu okruženja.
