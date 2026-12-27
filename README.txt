----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcari
Numele si prenumele studentului: Socol Dennis-Stefan
Anul si grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicatiei:
Aceasta aplicatie permite gestionarea activitatii unei parcari auto. Aplicatia ofera urmatoarele functionalitati:
- Inregistrarea intrarilor si iesirilor autovehiculelor: numar de inmatriculare, locul alocat, data si ora (cu secunde pentru calcul exact al duratei de stationare)
- Inregistrarea datelor proprietarului: nume si prenume si respingerea cifrelor si simbolurilor (1-2 cuvinte pentru nume, 1-3 cuvinte pentru prenume, doar litere latine inclusiv diacritice, fara cratime la capete sau duble, cu normalizare automata a majusculelor, diacriticelor s/t si unirii cu cratima)
- Validarea numarului de inmatriculare (format strict romanesc: cod oficial de judet + 2 cifre sau 2-3 cifre pentru B, nu toate zero, exact 3 litere finale fara Q si fara I sau O ca prima litera, separatori consecventi: lipit, doar spatii sau doar cratime) si formatarea automata cu spatii (ex: B111POP sau B-111-POP devine B 111 POP)
- Validarea campurilor goale pentru numar de inmatriculare, tip vehicul, nume si prenume, cu mutarea automata a focusului pe campul cu eroare (si protectie daca TARIFE_ORARE este gol)
- Prevenirea inregistrarilor duplicate (verificata inainte de capacitate, indiferent de tipul vehiculului, cu afisarea locului ocupat):
  1. daca coincid atat numarul de inmatriculare, cat si persoana, mesajul indica faptul ca ambele au fost deja introduse
  2. daca coincide doar numarul de inmatriculare, mesajul afiseaza doar ca numarul de inmatriculare a fost deja introdus
- Selectie unica in tabel (nu permite selectarea simultana a mai multor randuri)
- Ferestre de confirmare la:
  1. intrarea vehiculului
  2. iesirea vehiculului
  3. salvarea raportului PDF
  4. inchiderea aplicatiei
- Mesaj de atentionare daca se apasa butonul de iesire fara a selecta un vehicul din tabel
- Inregistrarea rapida a intrarii prin apasarea tastei Enter din oricare camp al formularului
- Prevenirea deschiderii duplicate a ferestrelor secundare (Harta parcare, Manual de utilizare, Despre)
- Protectie prin try/except la citirea si scrierea fisierelor CSV (PermissionError, OSError, csv.Error, UnicodeDecodeError, ValueError) si citire cu utf-8-sig (compatibil si cu fisierele CSV UTF-8 salvate cu BOM din Excel): evita desincronizarea dintre tabel si fisiere la intrare/iesire cu restaurarea fisierului activ daca scrierea in istoric esueaza pastrand tabelul intact la eroare de reincarcare si afiseaza "eroare CSV" la incasari in loc sa opreasca aplicatia
- Scriere atomica in fisierele CSV (fisier temporar .tmp_*.csv in acelasi director, flush, os.fsync si inlocuire cu os.replace) pentru prevenirea coruperii sau golirii datelor, cu adaugarea automata a terminatorului de linie daca lipseste si ignorarea fisierelor care contin doar BOM/spatii
- Citirea pe baza de snapshot binar a fisierului istoric_incasari.csv pentru depistarea modificarilor externe aparute in timpul dialogurilor sau generarii raportului PDF
- Compatibilitate cu fisiere CSV vechi: parcare_activa.csv in formatul cu 5 coloane (fara nume si prenume) si data/ora de intrare fara secunde (%d-%m-%Y %H:%M)
- Verificarea automata a fisierelor parcare_activa.csv si istoric_incasari.csv la pornire si reincarcare: semnaleaza printr-un avertisment randurile omise cu numar gresit de coloane din ambele fisiere, numerele de inmatriculare neconforme sau duplicate, numele/prenumele neconforme, tipurile de vehicul necunoscute (taxate cu tariful implicit), datele/orele de intrare invalide (excluse din suma activa) sau in viitor, locurile peste CAPACITATE_MAXIMA, locurile duplicate, locurile invalide, sumele invalide/negative/ne-finite excluse din totalul incasarilor si eventualele erori de citire ale istoric_incasari.csv
- Monitorizarea in timp real a locurilor libere si ocupate cu ajutorul unei harti a locurilor de parcare (cu bare de derulare, suport pentru rotita mouse-ului si redesenare cu debounce la redimensionare) cu redimensionarea automata a casutei cu numele pentru texte lungi si evidentierea cu portocaliu a locurilor peste capacitate (P25*), duplicate (P1!) sau ambele (P25*!) si cu afisarea tuturor vehiculelor de pe locul duplicat si a locurilor invalide in bannerul de avertizare
- Calculul automat al tarifului de plata (rotunjit in sus la ora intreaga, minim 1 ora; intrarile cu data/ora in viitor sunt taxate tot cu minim 1 ora)
- Evidenta si salvarea istoricului incasarilor, precum si calculul incasarilor totale
- Actualizarea automata a sumelor pentru vehiculele active la fiecare 10 secunde (folosind cache in memorie pentru totalul incasarilor, fara recitirea discului)
- Exportul rapoartelor in format PDF (detectie automata a fonturilor TrueType cu diacritice cu fallback la Helvetica fara diacritice, numerotare "Pagina X din Y" cu antet pe paginile de continuare si avertismente in sumar pentru eventualele anomalii din date)
- Optiuni la salvarea raportului PDF: "Da" (salveaza raportul si reseteaza incasarile la 0.00 lei, cu avertizare daca istoricul contine randuri/sume invalide ce vor fi sterse definitiv si oprirea resetarii daca fisierul a fost modificat extern), "Nu" (salveaza un raport informativ pastrand istoricul) sau "Anuleaza" (opreste salvarea); vehiculele active si suma din "Parcare activa" raman intacte in toate cazurile
- Meniu integrat cu Fisier -> Salveaza raport, Fisier -> Actualizeaza, Fisier -> Iesire si Ajutor -> Manual de utilizare (tarife generate dinamic din TARIFE_ORARE), Ajutor -> Despre


2. Cerinte de sistem si biblioteci utilizate:

- Python versiunea 3

Biblioteci standard:

- tkinter, tkinter.ttk: construirea interfetei grafice, ferestre, tabele (Treeview), liste derulante (Combobox)
- tkinter.font: masurarea reala a latimii textului pentru adaptarea dinamica a casutelor cu nume de pe harta
- tkinter.messagebox: afisarea mesajelor de validare, eroare, informare si confirmare
- tkinter.filedialog: deschiderea ferestrei de dialog pentru alegerea locatiei si numelui raportului PDF
- winsound: redarea sunetului de avertizare la confirmarea inchiderii aplicatiei (cu fallback prin root.bell() pe alte sisteme)
- datetime: gestionarea datei/orei si calculul duratei de stationare
- math: rotunjirea orelor de stationare pentru stabilirea tarifului, calculul randurilor de pe harta si verificarea valorilor numerice finite (math.isfinite)
- csv: salvarea si incarcarea structurata a datelor si prinderea erorilor de format (csv.Error)
- os: verificarea existentei si dimensiunii fisierelor de date, construirea cailor relative la folderul proiectului, cautarea fonturilor sistem pentru diacritice, scrierea atomica (os.fsync, os.replace, os.makedirs, os.remove) si verificarea ultimului octet (os.SEEK_END)
- re: validarea formatului numerelor de inmatriculare, normalizarea/formatarea acestora, curatarea etichetelor de loc si validarea/formatarea numelui/prenumelui prin expresii regulate (regex)
- xml.sax.saxutils: protejarea textului din celulele PDF (escape) fata de caractere speciale XML
- io: serializarea randurilor CSV in memorie (StringIO) inainte de scriere si parsarea istoricului direct din snapshot-ul binar
- shutil: copierea continutului existent al fisierului istoric in fisierul temporar (copyfileobj) la adaugarea atomica
- tempfile: crearea fisierelor temporare (.tmp_*.csv) in acelasi director pentru scrierea atomica
- unicodedata: normalizarea NFC/NFD, uniformizarea/eliminarea diacriticelor si verificarea alfabetului latin

Biblioteci externe:

- reportlab (lib.colors, lib.enums.TA_CENTER, lib.pagesizes, lib.styles, pdfbase, pdfgen, platypus): generarea si formatarea rapoartelor PDF
Pentru instalarea bibliotecii externe reportlab, se executa in terminal comanda - pip install reportlab


3. Instructiuni de rulare:
Pentru a porni aplicatia, se deschide un terminal in directorul proiectului si se executa comanda - python main.py


4. Fisierele proiectului si datele generate automat:
- main.py: fisierul care trebuie sa fie rulat pentru a porni aplicatia
- interfata.py: fisierul care contine codul pentru interfata grafica, harta interactiva, prevenirea deschiderii duplicate a ferestrelor secundare, logica de tarifare, detectarea anomaliilor CSV si exportul PDF
- date.py: fisierul care gestioneaza validarea/normalizarea numerelor de inmatriculare, validarea/formatarea numelui si prenumelui, validarea sumelor si operatiile atomice cu fisierele CSV (inclusiv incarcarea istoricului incasarilor, snapshot binar si resetarea istoricului)
- parcare_activa.csv: fisierul care pastreaza vehiculele aflate in prezent in parcare si locurile alocate acestora (salvat in directorul proiectului)
- istoric_incasari.csv: fisierul care pastreaza istoricul vehiculelor iesite si sumele incasate (se reseteaza doar daca se alege optiunea "Da" la salvarea raportului PDF si fisierul nu a fost modificat extern intre timp)
- README.txt: documentatia scurta a proiectului si instructiunile de rulare


5. Setari configurabile in interfata.py:
- TITLU_APLICATIE: titlul afisat in ferestre si in raportul PDF
- CAPACITATE_MAXIMA: numarul total de locuri din parcare
- TARIFE_ORARE: tariful pe ora in lei pentru fiecare tip de vehicul
- ETICHETE_TIP: denumirile afisate cu diacritice corecte pentru fiecare tip cunoscut din TARIFE_ORARE (in lipsa unei intrari, se aplica .capitalize())
- FORMAT_ORA, FORMAT_DATA, FORMAT_COMPLET, FORMAT_COMPLET_FARA_SEC: formatele standard pentru afisarea si parsarea orei si datei (ultimul pastrat pentru compatibilitate cu fisiere CSV vechi)