----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcari
Numele si prenumele studentului: Socol Dennis-Stefan
Anul si grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicatiei:
Aceasta aplicatie permite gestionarea activitatii unei parcari auto. Aplicatia ofera urmatoarele functionalitati:
- Inregistrarea intrarilor si iesirilor autovehiculelor - numar de inmatriculare, numar loc alocat, data si ora (cu secunde, pentru calcul exact al duratei de stationare; compatibil si cu inregistrari vechi fara secunde)
- Inregistrarea datelor proprietarului (nume si prenume, cu suport pentru pana la 3 prenume formatate automat cu cratima)
- Validarea stricta a numarului de inmatriculare (interzice numerele formate doar din zero: 0, 00, 000)
- Validarea campurilor goale pentru nume si prenume (afiseaza mesaje de eroare dedicate daca acestea nu sunt completate)
- Prevenirea inregistrarilor duplicate (nu permite adaugarea a doua vehicule active cu acelasi numar de inmatriculare, indiferent de spatii sau litere mari/mici)
- Ferestre de confirmare (Yes/No) la inregistrarea intrarii, la iesirea vehiculului si la inchiderea aplicatiei (cu sunet de avertizare, atat din meniul Fisier -> Iesire, cat si din butonul X)
- Mesaj de atentionare daca se apasa butonul de iesire fara a selecta un vehicul din tabel
- Monitorizarea in timp real a locurilor libere si ocupate cu ajutorul unei harti a locurilor de parcare
- Calculul automat al tarifului de plata
- Evidenta si salvarea istoricului incasarilor, precum si calculul incasarilor totale cumulate
- Actualizarea automata a sumelor pentru vehiculele active la fiecare 10 secunde
- Exportul rapoartelor in format PDF
- Resetarea automata a incasarilor totale la 0.00 lei dupa salvarea raportului PDF, pastrand intacte vehiculele active si suma din "Parcare activa"
- Meniu integrat cu sectiune de Ajutor (Manual de utilizare) si fereastra Despre


2. Cerinte de sistem si biblioteci utilizate:

- Python versiunea 3

Biblioteci standard:

- tkinter, tkinter.ttk: construirea interfetei grafice, ferestre, tabele (Treeview), liste derulante (Combobox)
- tkinter.messagebox: afisarea mesajelor de validare, eroare, informare si confirmare
- tkinter.filedialog: deschiderea ferestrei de dialog pentru alegerea locatiei si numelui raportului PDF
- winsound: redarea sunetului de avertizare la confirmarea inchiderii aplicatiei
- datetime: gestionarea datei/orei si calculul duratei de stationare
- math: rotunjirea orelor de stationare pentru stabilirea tarifului
- csv: salvarea si incarcarea structurata a datelor
- os: verificarea existentei si dimensiunii fisierelor de date, construirea cailor relative la folderul proiectului si cautarea fonturilor sistem pentru diacritice
- re: validarea formatului numerelor de inmatriculare, normalizarea acestora si formatarea numelui/prenumelui prin expresii regulate (regex)

Biblioteci externe:

- reportlab: generarea si formatarea rapoartelor PDF
Pentru instalarea bibliotecii externe reportlab, se executa in terminal comanda - pip install reportlab


3. Instructiuni de rulare:
Pentru a porni aplicatia, se deschide un terminal in directorul proiectului si se executa comanda - python main.py


4. Fisierele proiectului si datele generate automat:
- main.py: fisierul care trebuie sa fie rulat pentru a porni aplicatia
- interfata.py: fisierul care contine codul pentru interfata grafica, harta interactiva, logica de tarifare si exportul PDF
- date.py: fisierul care gestioneaza validarea/normalizarea numerelor de inmatriculare, validarea/formatarea numelui si prenumelui si operatiile cu fisierele CSV
- parcare_activa.csv: fisierul care pastreaza vehiculele aflate in prezent in parcare si locurile alocate acestora (salvat in directorul proiectului)
- istoric_incasari.csv: fisierul care pastreaza istoricul vehiculelor iesite si sumele incasate (se goleste automat la salvarea raportului PDF)


5. Setari configurabile in interfata.py:
- CAPACITATE_MAXIMA: numarul total de locuri din parcare
- TARIFE_ORARE: tariful pe ora in lei pentru fiecare tip de vehicul