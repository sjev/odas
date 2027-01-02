# Handleiding

ODAS houdt alles over een **zaak** bij: gegevens, correspondentie, notities en documenten. Een zaak kan bijvoorbeeld een Woo-verzoek, bezwaarprocedure of adviesvraag zijn.

Op de zaakpagina staan de **kop**, **samenvatting**, **termijn**, het **logboek** en **Documenten**. Met **✎** kun je gegevens aanpassen. Lege velden worden als een streepje weergegeven.

In **Samenvatting** staat kort wat de indiener vraagt en wat je hebt gedaan.

Bij **Termijn** vul je een datum in en waarvoor die geldt, bijvoorbeeld `bezwaar` of `zienswijze`. In de zakenlijst zie je hoeveel dagen nog resteren.

## Een zaak aanmaken en terugvinden

Onder **Zaken** staan de zaken die je mag inzien. Met **Nieuw** maak je een zaak aan; een titel is voldoende.

Elke zaak krijgt een kenmerk, bijvoorbeeld `zk-12345`. De eerste twee letters horen bij het soort zaak.

Elk soort zaak heeft een eigen tabblad. Het getal geeft aan hoeveel zaken erin staan. Een zoekopdracht opent het eerste tabblad met een resultaat. Kies je daarna een tabblad, dan blijft dat open. **Nieuw** kiest vooraf het soort van het open tabblad.

De zaak met de laatste wijziging staat bovenaan. Elke wijziging telt: een veld, logboek-item, document of e-mail.

De kolom **Opvolgen** toont ⚑ met een datum bij een zaak met een vlag. Vanaf die datum is actie nodig en is de vlag rood. Daarvoor is de vlag grijs. Klik op de kolomkop om de vroegste datum bovenaan te zetten.

Een `IN`-bericht zet de vlag, standaard op de volgende dag. Staat er al een eerdere datum, dan blijft die staan. Klik op de zaakpagina bij **Opvolgen** op de vlag om een datum te kiezen, te wijzigen of weg te halen.

Klik op een kolomkop om te sorteren. Met **Kolommen** kies je welke kolommen je ziet. ODAS onthoudt deze keuze in je browser.

Boven de tabel staat per status hoeveel zaken er zijn. Klik op een status om die zaken te verbergen, bijvoorbeeld **Afgerond**. Klik nogmaals om ze weer te tonen. ODAS onthoudt deze keuze in je browser, ook als je zoekt of een ander tabblad opent. Een zaak zonder status blijft altijd zichtbaar.

## Zoeken

Zoek op referentie of woord. Zoeken gebeurt in de titel en alle velden. Hoofdletters maken niet uit. Meerdere zoektermen worden gecombineerd.

| Je typt                        | Je vindt                                |
| ------------------------------ | --------------------------------------- |
| `mestfabriek`                  | zaken met dat woord                     |
| `"mooi stroomdal"`             | zaken met deze woorden achter elkaar    |
| `status:nieuw`                 | zaken met deze waarde in dat veld       |
| `aangemaakt:2026-07`           | zaken uit juli 2026                     |
| `behandelaar:jan status:nieuw` | zaken die aan beide voorwaarden voldoen |

Een spatie na de dubbele punt mag ook: `status: nieuw`.

## De locatie op de kaart

Bij een veld **Locatie** kun je tekst invoeren of **Kies op kaart** gebruiken. Met `lat,lon` verschijnt **Toon op kaart**. Een dossier toont de locaties van zijn zaken samen.

## Toegang en behandelaar

Teamleden zien alle zaken.

Bij **Toegang** kun je e-mailadressen van mensen buiten het team toevoegen. Zij kunnen alleen die zaak bekijken en bewerken. Verwijderen van een adres trekt de toegang in.
LET OP: e-mail moet overeenkomen met geldig account in Pocket-ID.

**Behandelaar** geeft aan wie de zaak behandelt. Bij overdracht wijzig je de behandelaar en voeg je een `LOG` toe met de reden.

## Logboek

Met **Toevoegen** voeg je een logboek-item toe:

* `LOG` - interne notitie
* `UIT` - uitgaand
* `IN` - ontvangen

Gebruik de datum waarop iets gebeurde, ook als je het later invoert. Voeg bestanden toe aan het bijbehorende item.

Met **✎** kun je tekst, bijlagen en richting wijzigen.

### Een collega noemen

Typ `@` in de tekst van een logboek-item. Er verschijnt een lijst met het team en de personen met toegang tot de zaak. Elke volgende letter maakt de lijst korter. Met `@team` krijgt het hele team een e-mail. Personen die alleen toegang tot deze zaak hebben, vallen daar niet onder. Kies een naam met de pijltjestoetsen en **Enter**, of klik erop.

Bij **Opslaan** toont ODAS eerst wie een e-mail krijgt. Noem je jezelf of `@team`, dan krijg je ook een e-mail. Met **Opslaan en versturen** gaat het door; met **Annuleren** blijft alles staan. Daarna krijgt elke persoon de tekst in een eigen e-mail, met een link naar de zaak. Die e-mail draagt de naam van het noreply-adres van de organisatie; een antwoord gaat naar dat adres. Antwoord in ODAS, niet op die e-mail. Sla je een bewerkt item op, dan krijgt iedereen die erin genoemd staat opnieuw een e-mail.

Een naam die ODAS niet kent, of die bij twee personen hoort, houdt het opslaan tegen. Je tekst blijft staan. Plak je een brief met een `@`-woord, haal dat `@` dan weg. Lukt een e-mail niet, dan blijft het item bewaard en toont ODAS wie geen bericht kreeg.

## Dagelijkse herinnering

Heeft je organisatie de herinnering ingesteld, dan stuurt ODAS elke dag een e-mail met de zaken waarvan de datum bij **Opvolgen** vandaag of eerder is. De status van de zaak telt niet mee. Is er niets te melden, dan komt er geen e-mail.

Het onderwerp begint met `[ODAS]`, net als bij een e-mail over een vermelding met `@`. Daarmee kun je in je e-mailprogramma een filter maken.

| Wie | Welke zaken |
| --- | --- |
| De **behandelaar**, als je organisatie dat heeft aangezet | de eigen zaken |
| De **coördinatoren** | alle zaken, ook die zonder behandelaar |

Iedereen krijgt hooguit één e-mail per dag. Een coördinator die ook behandelaar is, krijgt alleen de lijst met alle zaken.

Een zaak blijft elke dag in de e-mail staan. Klik op de zaakpagina op de vlag en kies een nieuwe datum of haal de datum weg. Dan stopt de herinnering.

Een nieuw `IN`-item zet de vlag. De zaak staat dan in de e-mail zodra die datum er is, meestal de volgende dag.

De behandelaar moet een teamlid zijn, en de naam mag maar één keer in het team voorkomen. Anders zien alleen de coördinatoren de zaak, met de reden achter de naam.

## Documenten

Bijlagen staan bij het bijbehorende logboek-item en onder **Documenten**. Daar worden ze niet opnieuw toegevoegd.

Beide tonen naam, aantal pagina's en samenvatting. **Geen tekstlaag** betekent dat ODAS de tekst niet kan lezen. Bij leesbare documenten kun je **Samenvatten met AI** gebruiken.

## E-mail

### Vanuit ODAS

Een `UIT`-item kan als e-mail worden verstuurd. Alleen bij `UIT` staan **Aan**, **Cc** en **Verstuur e-mail** in het formulier. Vul **Aan** of **Cc** in en kies **Verstuur e-mail**. Een `LOG`-notitie gaat niet als e-mail weg: noem een collega met `@`.

ODAS toont dan eerst alle ontvangers. Een adres in rood is niet de indiener en geen teamlid. Controleer de ontvangers en kies **Versturen**. Met **Annuleren** wordt niets verstuurd.

Onder het tekstvak staat de vaste ondertekening van je organisatie. Daarin staan je naam en het zaakadres. Je kunt die tekst aanpassen voordat je verstuurt.

Met **Opslaan** wordt alleen het logboek-item opgeslagen. Gebruik dit bijvoorbeeld voor een bericht dat je al via een andere applicatie hebt verstuurd; vul dan de ontvanger in.

Een verstuurde e-mail wordt als `UIT` opgeslagen, inclusief het `.eml`-bestand. Bij een fout toont ODAS een melding met de oorzaak. Er wordt dan niets opgeslagen; je tekst blijft staan. Antwoorden komen als `IN` in het logboek. Een antwoord op een ouder `LOG`-bericht komt als `LOG` in het logboek; de indiener ziet het niet. Bijlagen bij antwoorden worden niet overgenomen.

### Zelf verstuurde of ontvangen e-mail

Een zaak kan een **Zaak-e-mail** hebben. Gebruik dit adres om e-mail aan het logboek toe te voegen:

* `UIT`: zaakadres in **Bcc**
* `IN`: bericht doorsturen naar het zaakadres, of zaakadres in **Aan**
* `LOG`: zaakadres in **Cc**

Stuurt een teamlid of het adres van de organisatie een bericht door, dan legt ODAS de oorspronkelijke afzender, datum en onderwerp vast. Een eigen opmerking boven het doorgestuurde bericht wordt als notitie opgeslagen.

Stuurt iemand anders een bericht door, bijvoorbeeld de indiener, dan blijft die persoon de afzender. **Beantwoorden** gaat dan naar die persoon, niet naar de oorspronkelijke afzender. Het doorgestuurde bericht staat volledig onder de tekst van die persoon, ook als het als bijlage is doorgestuurd.

Een bericht wordt maar één keer toegevoegd; opnieuw doorsturen door het team is dus veilig.

Is een bericht een antwoord op een bericht dat al in het logboek staat, dan wordt de geciteerde tekst weggelaten. De nieuwe tekst en ondertekening blijven behouden. In alle andere gevallen blijft de volledige tekst staan. Een doorgestuurd bericht wordt dus nooit weggelaten.

Het zaakadres is niet geheim als het voor inkomende berichten is opengesteld. Deel het alleen met betrokkenen.

Met **.eml** kun je een ontvangen of verstuurd bericht inclusief kopregels bekijken en opslaan.

## Formulier en inzienlink

Een openbaar formulier maakt automatisch een zaak aan. Het formulier staat op de startpagina van de site en op `/indienen`. De zakenlijst staat op `/zaken`. Bijlagen komen als één logboek-item binnen. De indiener krijgt een bevestiging met een **inzienlink**.

Is de bevestiging niet verstuurd, dan toont het scherm na indienen een algemene melding. De indiener ziet daar ook het kenmerk en de inzienlink. De oorzaak staat in het logboek-item **indiening** en in het **Audit log** van de zaak.

Het logboek-item **indiening** toont of de bevestiging is verstuurd, en zo niet, waarom. Je kunt de link dan zelf versturen.

De indiener kan via de inzienlink de zaak bekijken, reageren en bestanden toevoegen. Reacties komen als `IN` in het logboek. ODAS stuurt hiervoor geen aparte melding; de kolom **Opvolgen** toont ⚑ en de zaak komt in de dagelijkse herinnering.

De indiener ziet alleen de daarvoor bedoelde velden. **Documenten** is voor de indiener verborgen.

## Zaken bundelen

Als een zaak een veld **Zaken** heeft, kun je andere zaken koppelen. De gekoppelde zaken blijven ongewijzigd en afzonderlijk toegankelijk.

## Zaak exporteren

Met **Download zaak** haal je de hele zaak op als zip-bestand, met alle bijlagen.

**Zaak als tekst** maakt één tekstbestand met de gegevens, de samenvatting en alle logboek-items. Bovenaan staat een korte uitleg voor het AI-hulpmiddel: wat `IN`, `UIT` en `LOG` betekenen. Van een bijlage staan alleen de naam en, als die er is, de AI-samenvatting in de tekst. Gekoppelde zaken staan er niet in. Met de downloadknop sla je het bestand op. Met de kopieerknop zet je de tekst op het klembord.

Plak de tekst in een AI-hulpmiddel om vragen over de zaak te stellen. De tekst bevat ook persoonsgegevens. Controleer eerst of je deze met dat hulpmiddel mag delen.

## Admin

Teamleden hebben toegang tot **Admin**.

**Testmail** verstuurt een sjabloon met voorbeeldwaarden naar een opgegeven adres. Heeft de organisatie een noreply-adres, dan kies je ook of de e-mail als systeembericht gaat, met de naam en het antwoordadres van dat noreply-adres.

**audit.log** toont de wijzigingen in alle zaken. **app.log**, **mail.log** en **security.log** tonen de logs van de applicatie, de mail en de beveiliging. Klik op de naam om een log te openen.

**security.log** toont het tijdstip, het IP-adres en het account bij inloggen, uitloggen, mislukte pogingen en geweigerde toegang. Ook het downloaden en verwijderen van een back-up staat erin. Een regel met `unproven_sender` is een e-mail waarvan de afzender niet is bewezen. De e-mail staat wel in het logboek van de zaak. Vaak is zo'n e-mail echt: niet elke provider ondertekent e-mail goed. Een mislukte passkey staat alleen in het logboek van pocket-id. ODAS bewaart deze regels 90 dagen.

Met **Maak back-up** maak je één met wachtwoord beveiligd zip-bestand met de zaken, prullenbak, wetten en instellingen. Het wachtwoord staat naast de back-up. Met **Download** haal je het bestand op.

Een back-up bevat geen eerdere back-ups. Met **Verwijder** verwijder je een back-up.

### Herinneringen

Bij **Herinneringen** kies je de coördinatoren. Typ `@` en kies een teamlid; met `@team` kies je het hele team. Zij krijgen de dagelijkse herinnering over alle zaken. Zet het vinkje aan om ook elke behandelaar een herinnering over de eigen zaken te sturen. Het vinkje staat standaard uit.

ODAS weigert een naam die niet bij precies één teamlid hoort. Verlaat een coördinator later het team, dan krijgt die persoon geen e-mail meer en toont deze pagina een waarschuwing.

De namen en het vinkje staan in `.app/digest.md`.

### Automatisch antwoord

Staat **Automatisch antwoord** aan, dan krijgt elke inkomende e-mail op een zaak dit antwoord. Een afzender krijgt het hooguit één keer per zaak per dag. Kopieën die het team via **Bcc** of **Cc** stuurt, krijgen geen antwoord. Een reactie op het automatisch antwoord komt op de zaak terecht.

Een indiener via het formulier krijgt de tekst in de bevestiging. Zonder bevestigingssjabloon krijgt die indiener niets.

De instelling en de tekst staan in `.app/autoreply.md`.
