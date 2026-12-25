----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcari
Numele si prenumele studentului: Socol Dennis-Stefan
Anul si grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicatiei:
Aceasta aplicatie permite gestionarea activitatii unei parcari auto. Aplicatia ofera urmatoarele functionalitati:
- Inregistrarea intrarilor si iesirilor autovehiculelor: numar de inmatriculare, locul alocat, data si ora (cu secunde pentru calcul exact al duratei de stationare)
- Inregistrarea datelor proprietarului: nume si prenume si respingerea cifrelor si simbolurilor
- Validarea numarului de inmatriculare si formatarea automata cu spatii (ex: B111POP sau B-111-POP devine B 111 POP)
- Validarea campurilor goale pentru nume si prenume
- Prevenirea inregistrarilor duplicate:
  1. daca coincid atat numarul de inmatriculare, cat si persoana, mesajul indica faptul ca ambele au fost deja introduse
  2. daca coincide doar numarul de inmatriculare, mesajul afiseaza doar ca numarul de inmatriculare a fost deja introdus
- Selectie unica in tabel (nu permite selectarea simultana a mai multor randuri)
- Ferestre de confirmare la:
  1. intrarea vehiculului
  2. iesirea vehiculului
  3. salvarea raportului PDF
  4. inchiderea aplicatiei
- Mesaj de atentionare daca se apasa butonul de iesire fara a selecta un vehicul din tabel
- Protectie prin try/except la citirea si scrierea fisierelor CSV (PermissionError, OSError, csv.Error) si citire cu utf-8-sig (compatibil si cu fisierele CSV UTF-8 salvate cu BOM din Excel): evita desincronizarea dintre tabel si fisiere la intrare/iesire cu restaurarea fisierului activ daca scrierea in istoric esueaza pastrand tabelul intact la eroare de reincarcare si afiseaza "eroare CSV" la incasari in loc sa opreasca aplicatia
- Verificarea automata a fisierului parcare_activa.csv la pornire si reincarcare: semnaleaza printr-un avertisment locurile peste CAPACITATE_MAXIMA, locurile duplicate, locurile invalide si numerele de inmatriculare duplicate
- Monitorizarea in timp real a locurilor libere si ocupate cu ajutorul unei harti a locurilor de parcare cu redimensionarea automata a casutei cu numele pentru texte lungi si evidentierea cu portocaliu a locurilor peste capacitate (P25*) sau duplicate (P1!) si cu afisarea tuturor vehiculelor de pe locul duplicat si a locurilor invalide in bannerul de avertizare
- Calculul automat al tarifului de plata (rotunjit in sus la ora intreaga)
- Evidenta si salvarea istoricului incasarilor, precum si calculul incasarilor totale
- Actualizarea automata a sumelor pentru vehiculele active la fiecare 10 secunde
- Exportul rapoartelor in format PDF
- Resetarea automata a incasarilor totale la 0.00 lei dupa salvarea confirmata a raportului PDF pastrand intacte vehiculele active si suma din "Parcare activa"
- Meniu integrat cu Fisier -> Salveaza raport, Fisier -> Actualizeaza, Fisier -> Iesire si Ajutor -> Manual de utilizare, Ajutor -> Despre


2. Cerinte de sistem si biblioteci utilizate:

- Python versiunea 3

Biblioteci standard:

- tkinter, tkinter.ttk: construirea interfetei grafice, ferestre, tabele (Treeview), liste derulante (Combobox)
- tkinter.font: masurarea reala a latimii textului pentru adaptarea dinamica a casutelor cu nume de pe harta
- tkinter.messagebox: afisarea mesajelor de validare, eroare, informare si confirmare
- tkinter.filedialog: deschiderea ferestrei de dialog pentru alegerea locatiei si numelui raportului PDF
- winsound: redarea sunetului de avertizare la confirmarea inchiderii aplicatiei (cu fallback prin root.bell() pe alte sisteme)
- datetime: gestionarea datei/orei si calculul duratei de stationare
- math: rotunjirea orelor de stationare pentru stabilirea tarifului si calculul randurilor de pe harta
- csv: salvarea si incarcarea structurata a datelor si prinderea erorilor de format (csv.Error)
- os: verificarea existentei si dimensiunii fisierelor de date, construirea cailor relative la folderul proiectului si cautarea fonturilor sistem pentru diacritice
- re: validarea formatului numerelor de inmatriculare, normalizarea/formatarea acestora, curatarea etichetelor de loc si validarea/formatarea numelui/prenumelui prin expresii regulate (regex)
- xml.sax.saxutils: protejarea textului din celulele PDF (escape) fata de caractere speciale XML

Biblioteci externe:

- reportlab (inclusiv reportlab.lib.enums.TA_CENTER): generarea si formatarea rapoartelor PDF
Pentru instalarea bibliotecii externe reportlab, se executa in terminal comanda - pip install reportlab


3. Instructiuni de rulare:
Pentru a porni aplicatia, se deschide un terminal in directorul proiectului si se executa comanda - python main.py


4. Fisierele proiectului si datele generate automat:
- main.py: fisierul care trebuie sa fie rulat pentru a porni aplicatia
- interfata.py: fisierul care contine codul pentru interfata grafica, harta interactiva, logica de tarifare si exportul PDF
- date.py: fisierul care gestioneaza validarea/normalizarea numerelor de inmatriculare, validarea/formatarea numelui si prenumelui si operatiile cu fisierele CSV (inclusiv incarcarea istoricului incasarilor)
- parcare_activa.csv: fisierul care pastreaza vehiculele aflate in prezent in parcare si locurile alocate acestora (salvat in directorul proiectului)
- istoric_incasari.csv: fisierul care pastreaza istoricul vehiculelor iesite si sumele incasate (se goleste automat la salvarea confirmata a raportului PDF)
- README.txt: documentatia scurta a proiectului si instructiunile de rulare


5. Setari configurabile in interfata.py:
- TITLU_APLICATIE: titlul afisat in ferestre si in raportul PDF
- CAPACITATE_MAXIMA: numarul total de locuri din parcare
- TARIFE_ORARE: tariful pe ora in lei pentru fiecare tip de vehicul