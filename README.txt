----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcări
Numele și prenumele studentului: Socol Dennis-Ștefan
Anul și grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicației

Această aplicație este destinată gestionării activității unei parcări auto și oferă o evidență clară a intrărilor și ieșirilor, calculul automat al tarifelor și monitorizarea locurilor disponibile în timp real. Principalele funcționalități sunt următoarele:

- Înregistrarea intrărilor și ieșirilor: se rețin numărul de înmatriculare, tipul vehiculului, proprietarul, locul alocat, data și ora (inclusiv secundele, pentru un calcul exact al duratei de staționare).
- Validarea și formatarea datelor proprietarului: numele poate avea 1–2 cuvinte, iar prenumele 1–3 cuvinte, alcătuite exclusiv din litere latine (inclusiv diacritice), fără cratime duble sau la capete (nici separate prin spații). Aplicația uniformizează automat majusculele, diacriticele pentru „ș” și „ț” și legăturile cu cratimă.
- Validarea și formatarea numărului de înmatriculare: se respectă formatul oficial românesc (cod de județ valid urmat de 2 cifre, sau 2–3 cifre în cazul Bucureștiului, fără ca toate cifrele să fie zero, și exact 3 litere finale, excluzând litera Q, precum și I sau O pe prima poziție). Separarea caracterelor trebuie să fie consecventă (fără separatori, doar spații sau doar cratime), iar numărul este afișat automat cu spații (de exemplu, B111POP sau B-111-POP devine B 111 POP).
- Verificarea câmpurilor obligatorii: numărul de înmatriculare, tipul vehiculului, numele și prenumele nu pot rămâne necompletate; la o eroare, cursorul este mutat automat pe câmpul care trebuie corectat. De asemenea, aplicația tratează corespunzător situația în care lista tarifelor orare (TARIFE_ORARE) este goală.
- Prevenirea înregistrărilor duplicate: verificarea se face înainte de atingerea limitei de capacitate, indiferent de tipul vehiculului, iar mesajul afișează locul deja ocupat. Dacă coincid atât numărul de înmatriculare, cât și proprietarul, sunt semnalate ambele elemente; în caz contrar, mesajul indică doar numărul de înmatriculare deja existent.
- Utilizare facilă a interfeței: tabelul permite selectarea unui singur rând odată, formularul permite înregistrarea rapidă prin tasta Enter din oricare câmp, iar apăsarea butonului de ieșire fără un vehicul selectat afișează un mesaj de atenționare. Ferestrele secundare (Harta parcării, Manual de utilizare și Despre) nu pot fi deschise în duplicat.
- Confirmări pentru operațiunile importante: utilizatorul trebuie să confirme intrarea și ieșirea vehiculelor, salvarea raportului PDF și închiderea aplicației.
- Protecția datelor și gestionarea erorilor CSV: citirea, scrierea, resetarea fișierelor și validarea sumelor sunt protejate împotriva excepțiilor, cu suport pentru fișiere CSV UTF-8 exportate din Excel (inclusiv cele cu marcaj de început de fișier). Dacă reîncărcarea datelor eșuează, tabelul rămâne neschimbat; dacă înregistrarea în istoric dă eroare, fișierul cu vehicule active este restaurat, iar în dreptul încasărilor se afișează „eroare CSV”, fără a opri aplicația.
- Salvare sigură și detectarea modificărilor externe: fișierele CSV sunt actualizate printr-un mecanism atomic (scriere într-un fișier temporar aflat în același director, sincronizare pe disc și înlocuirea fișierului vechi), reducând riscul de corupere sau pierdere a datelor. La adăugarea în istoric se completează automat separatorul de linie dacă acesta lipsește, iar un fișier istoric_incasari.csv ce conține doar spații sau marcajul de început de fișier este tratat ca gol. Totodată, aplicația păstrează o copie binară de referință a istoricului pentru a observa eventualele modificări externe apărute în timpul dialogurilor sau al generării raportului PDF.
- Verificarea integrității fișierelor și compatibilitate: la pornire și la reîncărcare sunt acceptate și datele de intrare salvate fără secunde, iar aplicația semnalează printr-un avertisment anomaliile identificate în parcare_activa.csv și istoric_incasari.csv: rânduri omise din cauza numărului greșit de coloane, numere de înmatriculare neconforme sau duplicate, nume ori prenume neconforme, tipuri de vehicule necunoscute (taxate cu tariful implicit), date de intrare invalide (excluse din suma activă) sau plasate în viitor, locuri peste capacitatea maximă, duplicate ori invalide, sume invalide, negative sau nefinite (excluse din totalul încasărilor) și eventualele erori la citirea istoricului.
- Monitorizarea în timp real pe harta parcării: fereastra cu harta include bare de derulare, suport pentru rotița mouse-ului și redesenare optimizată la redimensionare, evitând actualizările inutile succesive. Căsuțele se lărgesc automat pentru numele mai lungi, locurile cu probleme sunt evidențiate cu portocaliu — peste capacitate (P25*), duplicate (P1!) sau ambele (P25*!) — toate vehiculele de pe un loc duplicat sunt afișate pe hartă, iar un banner de avertizare listează locurile peste capacitate, duplicate și invalide.
- Calculul tarifului și evidența încasărilor: suma de plată se determină automat prin rotunjirea duratei de staționare în sus la ora întreagă, cu o taxare minimă de o oră (inclusiv pentru intrările cu dată/oră în viitor). Aplicația păstrează istoricul încasărilor, calculează totalul acestora și actualizează sumele vehiculelor active la fiecare 10 secunde, reținând temporar în memorie totalul încasărilor pentru a evita recitirea repetată de pe disc.
- Exportul rapoartelor PDF: rapoartele identifică automat un font TrueType cu suport pentru diacritice (cu trecere de rezervă la Helvetica fără diacritice dacă nu este găsit niciun font potrivit), includ numerotarea „Pagina X din Y”, afișează antetul pe paginile de continuare și adaugă avertismente în sumar atunci când datele prezintă anomalii.
- Opțiuni la salvarea raportului PDF:
  * „Da”: salvează raportul și resetează încasările la 0,00 lei. Dacă istoricul conține rânduri sau sume invalide care se vor pierde definitiv, se afișează un avertisment; dacă fișierul a suferit modificări externe în timpul dialogurilor, se solicită reconfirmare, iar dacă modificarea apare în timpul generării PDF, resetarea este oprită.
  * „Nu”: salvează un raport informativ și păstrează istoricul intact.
  * „Anulează”: oprește operațiunea de salvare.
  În toate cele trei situații, vehiculele active și suma din secțiunea „Parcare activă” rămân neatinse.
- Meniu integrat:
  * „Fișier” cuprinde opțiunile „Salvează raport”, „Actualizează” și „Ieșire”.
  * „Ajutor” include „Manual de utilizare” (cu tarifele generate dinamic din TARIFE_ORARE) și „Despre”.


2. Cerințe de sistem și biblioteci utilizate

- Python, versiunea 3

Biblioteci standard:
- tkinter și tkinter.ttk: construirea interfeței grafice, a ferestrelor, tabelelor (Treeview), listelor derulante (Combobox), suprafeței de desenare și a barelor de derulare.
- tkinter.font: măsurarea lățimii reale a textului pentru dimensionarea căsuțelor cu nume de pe hartă.
- tkinter.messagebox: afișarea mesajelor de validare, eroare, informare și confirmare.
- tkinter.filedialog: alegerea locației și a numelui fișierului pentru raportul PDF.
- winsound: redarea sunetului de avertizare la confirmarea închiderii aplicației (cu trecere de rezervă la root.bell() pe alte sisteme de operare sau în caz de eroare).
- datetime: gestionarea datei și orei și calculul duratei de staționare.
- math: rotunjirea orelor de parcare, organizarea grilei hărții și verificarea valorilor numerice finite (math.isfinite).
- csv: citirea și scrierea fișierelor CSV și tratarea erorilor de format (csv.Error).
- os: construirea căilor relative față de directorul scriptului, verificarea existenței și dimensiunii fișierelor, căutarea fonturilor din sistem și realizarea operațiilor atomice pe fișiere.
- re: validarea și formatarea numerelor de înmatriculare, a numelui și prenumelui, precum și a etichetelor de loc.
- xml.sax.saxutils: protejarea caracterelor speciale XML din celulele raportului PDF (escape).
- io: pregătirea rândurilor CSV în memorie (StringIO) și interpretarea istoricului din copia binară de control.
- shutil: copierea conținutului existent al fișierului de istoric la adăugarea atomică de noi înregistrări (copyfileobj).
- tempfile: crearea fișierelor temporare în același director pentru salvarea sigură a datelor.
- unicodedata: normalizarea caracterelor Unicode, uniformizarea sau eliminarea diacriticelor și verificarea apartenenței la alfabetul latin.

Biblioteci externe:
- reportlab (lib.colors, lib.enums.TA_CENTER, lib.pagesizes, lib.styles, pdfbase, pdfgen, platypus): generarea și formatarea rapoartelor în format PDF.
Pentru instalare, se execută în terminal comanda:
  pip install reportlab


3. Instrucțiuni de rulare

Pentru a porni aplicația, se deschide un terminal în directorul proiectului și se execută comanda:
  python main.py


4. Fișierele proiectului și datele generate automat

- main.py: punctul de pornire al aplicației.
- interfata.py: interfața grafică, harta locurilor de parcare, gestionarea ferestrelor secundare, logica de tarifare, depistarea anomaliilor CSV și exportul rapoartelor PDF.
- date.py: validarea și normalizarea numerelor de înmatriculare și a numelor/prenumelor, validarea sumelor și operațiile sigure cu fișierele CSV (încărcare, copie binară de referință și resetare).
- parcare_activa.csv: evidența vehiculelor aflate în prezent în parcare și a locurilor ocupate (salvat în directorul scriptului).
- istoric_incasari.csv: istoricul vehiculelor ieșite și al sumelor încasate (se resetează numai dacă se alege „Da” la salvarea raportului PDF și fișierul nu este modificat extern în timpul generării).
- README.txt: documentația proiectului și instrucțiunile de rulare.


5. Setări configurabile în interfata.py

- TITLU_APLICATIE: titlul afișat în ferestrele aplicației și în raportul PDF.
- CAPACITATE_MAXIMA: numărul total de locuri disponibile în parcare.
- TARIFE_ORARE: tariful orar, exprimat în lei, pentru fiecare tip de vehicul.
- ETICHETE_TIP: denumirile afișate cu diacritice corecte pentru fiecare tip de vehicul cunoscut din TARIFE_ORARE (în lipsa unei intrări dedicate, aplicația afișează denumirea cu inițială majusculă, folosind .capitalize()).
- FORMAT_ORA, FORMAT_DATA, FORMAT_COMPLET, FORMAT_COMPLET_FARA_SEC: formatele standard utilizate pentru afișarea și interpretarea orei și datei (ultimul asigură compatibilitatea cu înregistrările salvate fără secunde).