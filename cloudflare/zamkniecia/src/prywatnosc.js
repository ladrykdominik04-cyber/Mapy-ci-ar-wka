// Polityka prywatności Skrzydlata Navi — strona pod /prywatnosc (link do Google Play)
export const PRYWATNOSC = `<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skrzydlata Navi — polityka prywatności</title>
<style>body{font:16px/1.6 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:24px 18px;color:#1b2333}h1{font-size:26px}h2{font-size:19px;margin-top:28px}li{margin:4px 0}.en{border-top:1px solid #ccd;margin-top:40px;padding-top:10px}small{color:#667}</style></head><body>
<h1>Polityka prywatności — Skrzydlata Navi</h1>
<p><small>Obowiązuje od 22 grudnia 2026 r.</small></p>
<p>Skrzydlata Navi to nawigacja dla samochodów ciężarowych. Aplikacja nie wymaga zakładania konta, nie wyświetla reklam i nie sprzedaje żadnych danych.</p>
<h2>Jakie dane są przetwarzane</h2>
<ul>
<li><b>Lokalizacja (GPS)</b> — używana na telefonie do pokazywania pozycji, prowadzenia i ostrzeżeń. Gdy wyznaczasz trasę lub sprawdzasz korki, pogodę albo szukasz miejsca, na nasz serwer wysyłane są współrzędne startu, celu i przystanków oraz bieżąca pozycja.</li>
<li><b>Parametry pojazdu</b> — masa, wysokość, szerokość, długość, nacisk na oś, ADR. Wysyłane razem z zapytaniem o trasę, żeby trasa uwzględniała ograniczenia.</li>
<li><b>Wpisywane wyszukiwania</b> — tekst wyszukiwania adresu lub miejsca.</li>
<li><b>Losowy identyfikator instalacji</b> — tworzony na telefonie, nie jest powiązany z Twoją osobą. Służy do ograniczania liczby zapytań (ochrona przed nadużyciami) oraz do anonimowych statystyk zużycia.</li>
<li><b>Zgłoszenia kierowców</b> — gdy sam dotkniesz przycisku zgłoszenia (fotoradar, policja, kontrola, wypadek, przeszkoda), na serwer wysyłany jest rodzaj zgłoszenia, współrzędne miejsca, kierunek jazdy, czas oraz skrócony losowy identyfikator instalacji. Zgłoszenie jest pokazywane innym kierowcom dopiero po potwierdzeniu przez drugie urządzenie. Nie zapisujemy tras ani historii zgłoszeń powiązanej z osobą. Zgłoszenia o stałych fotoradarach przechowujemy do 6 miesięcy, o mobilnych i zdarzeniach drogowych od 2 do 3 godzin.</li>
<li><b>Subskrypcja</b> — płatności obsługuje wyłącznie Google Play; nie widzimy ani nie zapisujemy danych karty. Aplikacja wysyła na nasz serwer token zakupu z Google Play, a serwer sprawdza go u Google i wydaje krótką sesję (do 48 godzin) związaną z losowym identyfikatorem instalacji. Nie zapisujemy tokenu zakupu.</li>
<li><b>Notatki do OpenStreetMap</b> — gdy co najmniej dwa różne urządzenia zgłoszą nowy fotoradar albo to, że fotoradar z mapy nie istnieje, serwer wysyła do OpenStreetMap anonimową notatkę (współrzędne i opis, bez żadnych danych o Tobie). Notatki są publiczne.</li>
<li><b>Dzienne liczniki zużycia</b> — raz na kilka godzin aplikacja wysyła na serwer same liczby: ile razy danego dnia wyznaczała trasę, sprawdzała korki, wyszukiwała i pobierała pogodę oraz ile minut trwała nawigacja, razem ze skróconym losowym identyfikatorem instalacji. Bez pozycji, tras, adresów i treści wyszukiwań. Służą do planowania kosztów i wykrywania nadużyć.</li>
</ul>
<p>Nie zbieramy imienia, numeru telefonu, kontaktów, zdjęć ani historii przejazdów na serwerze.</p>
<h2>Komu przekazujemy dane</h2>
<ul>
<li><b>Google Play</b> (Google) — płatności i sprawdzenie ważności subskrypcji.</li>
<li><b>OpenStreetMap Foundation</b> — publiczne notatki o fotoradarach (bez danych osobowych).</li>
<li><b>TomTom</b> (TomTom International B.V.) — wyznaczanie tras, korki i wyszukiwanie. Otrzymuje współrzędne, parametry pojazdu i tekst wyszukiwania.</li>
<li><b>MET Norway (Norweski Instytut Meteorologiczny)</b> — prognoza pogody dla punktów na trasie (tylko współrzędne).</li>
<li><b>Cloudflare</b> — dostawca serwera, przez który przechodzą zapytania.</li>
<li><b>Usługi OpenStreetMap</b> (Nominatim, Photon/Komoot, Overpass) — wyszukiwanie adresów i sprawdzanie ograniczeń wzdłuż trasy. Zapytania przechodzą przez nasz serwer (Cloudflare), który przekazuje je dalej wraz ze współrzędnymi lub tekstem wyszukiwania; nie zapisujemy ich, a odpowiedzi mogą być przez krótki czas przechowywane w pamięci podręcznej. W razie niedostępności naszego serwera telefon może połączyć się z tymi usługami bezpośrednio.</li>
<li><b>OpenFreeMap</b> — podkład mapy (kafelki). Telefon łączy się z nim bezpośrednio, a serwer widzi adres IP i obszar mapy.</li>
<li><b>GitHub</b> i <b>jsDelivr</b> (sieć CDN) — pobieranie map krajów i aktualizacji danych. Te serwisy widzą adres IP telefonu, nie otrzymują żadnych danych o Tobie.</li>
</ul>
<h2>Jak długo przechowujemy dane</h2>
<p>Serwer nie zapisuje tras ani pozycji (poza miejscem zgłoszenia, które sam wysłałeś). Zgłoszenia kierowców wygasają automatycznie: policja i kontrole po 2 godzinach, wypadki i przeszkody po 3 godzinach, fotoradary po 30 dniach bez potwierdzenia. Licznik zapytań dla identyfikatora instalacji jest kasowany po 2 dniach, dzienne liczniki zużycia po 90 dniach (zbiorcze raporty bez identyfikatorów mogą być przechowywane dłużej), a prognozy pogody są przechowywane w pamięci podręcznej do 1 godziny. Ulubione miejsca, ostatnie cele, ustawienia, pobrane mapy i dziennik działania są zapisane wyłącznie na Twoim telefonie i znikają po odinstalowaniu aplikacji lub wyczyszczeniu jej danych.</p>
<h2>Udostępnianie przez Ciebie</h2>
<p>Funkcje „wyślij czas przyjazdu” i „kopiuj raport” przekazują dane tylko wtedy, gdy sam je wyślesz — przez SMS, komunikator lub schowek telefonu.</p>
<h2>Bezpieczeństwo</h2>
<p>Połączenia z serwerem są szyfrowane (HTTPS).</p>
<h2>Dzieci</h2>
<p>Aplikacja jest przeznaczona dla zawodowych kierowców i nie jest kierowana do dzieci.</p>
<h2>Twoje prawa</h2>
<p>Masz prawo do informacji, dostępu, sprostowania i usunięcia danych oraz skargi do Prezesa Urzędu Ochrony Danych Osobowych. Ponieważ nie przechowujemy danych powiązanych z Twoją osobą, większość danych usuniesz sam, czyszcząc dane aplikacji.</p>
<h2>Kontakt</h2>
<p>Administrator: Dominik Ladryk. Kontakt: <a href="mailto:ladryk.dominik04@gmail.com">ladryk.dominik04@gmail.com</a> (ten sam adres jest podany na stronie aplikacji w Google Play).</p>
<div class="en"><h1>Privacy policy — Skrzydlata Navi (English)</h1>
<p>Skrzydlata Navi is a truck navigation app. No account, no ads, no sale of data.</p>
<p><b>Data processed:</b> GPS location (on the device; coordinates of start, destination, stops and current position are sent to our server when you calculate a route, check traffic, weather or search), vehicle parameters (weight, height, width, length, axle load, ADR), search text, and a random installation ID used only for rate limiting.</p>
<p><b>Recipients:</b> TomTom (routing, traffic, search), MET Norway (weather, coordinates only), Cloudflare (server provider), OpenStreetMap services (Nominatim, Photon, Overpass), GitHub and jsDelivr (map packs) and OpenFreeMap (address search, map tiles, restriction checks — coordinates or search text sent directly from the phone), GitHub (map downloads).</p>
<p><b>Subscriptions:</b> payments are handled by Google Play only; we never see card data. The server checks the purchase token with Google and issues a short session tied to the random installation ID; the token is not stored. <b>OpenStreetMap notes:</b> when two different devices report a new or non-existent speed camera, an anonymous public note (coordinates only) is posted to OpenStreetMap.</p>
<p><b>Retention:</b> the server does not store routes or positions; the request counter expires after 2 days, weather cache after 1 hour. Favourites, settings, maps and logs stay on your phone only.</p>
<p><b>Contact:</b> Dominik Ladryk, <a href="mailto:ladryk.dominik04@gmail.com">ladryk.dominik04@gmail.com</a> (same address as on the Google Play listing).</p></div>
</body></html>`;
