----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcari
Numele si prenumele studentului: Socol Dennis-Stefan
Anul si grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicatiei:
Aceasta aplicatie permite gestionarea activitatii unei parcari auto. Aplicatia ofera urmatoarele functionalitati:
- Inregistrarea intrarilor si iesirilor autovehiculelor - numar de inmatriculare, numar loc alocat, data si ora
- Inregistrarea datelor proprietarului (nume si prenume, cu suport pentru pana la 3 prenume formatate automat cu cratima)
- Validarea stricta a numarului de inmatriculare (interzice numerele formate doar din zero: 0, 00, 000)
- Prevenirea inregistrarilor duplicate (nu permite adaugarea aceleiasi persoane cu acelasi numar de inmatriculare, nume, prenume si tip de vehicul)
- Ferestre de confirmare (Yes/No) la inregistrarea intrarii si la iesirea vehiculului pentru a evita actiunile accidentale
- Monitorizarea in timp real a locurilor libere si ocupate cu ajutorul unei harti a locurilor de parcare
- Calculul automat al tarifului de plata
- Evidenta si salvarea istoricului incasarilor, precum si calculul venitului total in ziua curenta.
- Actualizarea automata a sumelor pentru vehiculele active la fiecare 10 secunde
- Exportul rapoartelor in format PDF (data si ora generarii, tabelul vehiculelor active si sumarul financiar)
- Resetarea automata a incasarilor totale la 0.00 lei dupa salvarea raportului PDF, pastrand intacte vehiculele active si suma din "Parcare activa"
- Meniu integrat cu sectiune de Ajutor (Manual de utilizare) si fereastra Despre


2. Cerinte de sistem si biblioteci utilizate:

- Python versiunea 3

Biblioteci standard:

- tkinter, tkinter.ttk: construirea interfetei grafice, ferestre, tabele (Treeview), liste derulante (Combobox)
- tkinter.messagebox: afisarea mesajelor de validare, eroare si confirmare
- tkinter.filedialog: deschiderea ferestrei de dialog pentru alegerea locatiei si numelui raportului PDF
- datetime: gestionarea datei/orei si calculul duratei de stationare
- math: rotunjirea orelor de stationare pentru stabilirea tarifului
- csv: salvarea si incarcarea structurata a datelor
- os: verificarea existentei fisierelor de date la pornirea aplicatiei
- re: validarea formatului numerelor de inmatriculare prin expresii regulate (regex)

Biblioteci externe:

- matplotlib: generarea graficelor privind incasarile si gradul de ocupare
Pentru instalarea bibliotecii externe matplotlib, se executa in terminal comanda - pip install matplotlib
- reportlab: generarea si formatarea rapoartelor PDF
Pentru instalarea bibliotecii externe reportlab, se executa in terminal comanda - pip install reportlab


3. Instructiuni de rulare:
Pentru a porni aplicatia, se deschide un terminal in directorul proiectului si se executa comanda - python main.py


4. Fisierele proiectului si datele generate automat:
- main.py: fisierul care trebuie sa fie rulat pentru a porni aplicatia
- interfata.py: fisierul care contine codul pentru interfata grafica, harta interactiva, logica de tarifare si exportul PDF
- date.py: fisierul care gestioneaza validarea numerelor de inmatriculare, validarea/formatarea numelui si prenumelui si operatiile cu fisierele CSV
- parcare_activa.csv: fisierul care pastreaza vehiculele aflate in prezent in parcare si locurile alocate acestora
- istoric_incasari.csv: fisierul care pastreaza istoricul vehiculelor iesite si sumele incasate (se goleste automat la salvarea raportului PDF)


5. Setari configurabile in interfata.py:
- CAPACITATE_MAXIMA: numarul total de locuri din parcare
- TARIFE_ORARE: tariful pe ora in lei pentru fiecare tip de vehicul