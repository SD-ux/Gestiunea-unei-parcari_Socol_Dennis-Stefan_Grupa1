----------------------------------------------------------------------------------------------------------------------------------
Proiect: Gestionarea unei parcari
Numele si prenumele studentului: Socol Dennis-Stefan
Anul si grupa: Anul 1, grupa 1
----------------------------------------------------------------------------------------------------------------------------------


1. Descrierea aplicatiei:
Aceasta aplicatie permite gestionarea activitatii unei parcari auto. Aplicatia ofera urmatoarele functionalitati:
- Inregistrarea intrarilor si iesirilor autovehiculelor - numar de inmatriculare, tipul vehiculului (autoturism, motocicleta, duba), numar loc alocat, data si ora (cu secunde, pentru calcul exact al duratei de stationare; compatibil si cu inregistrari vechi fara secunde si cu vechiul format CSV cu 5 coloane)
- Inregistrarea datelor proprietarului: nume (1 singur cuvant) si prenume (1 pana la 3 cuvinte, formatate automat cu cratima), cu suport pentru diacritice romanesti (ă, â, î, ș, ț, ş, ţ) si respingerea cifrelor, simbolurilor si cratimelor la capete sau duble
- Validarea stricta a numarului de inmatriculare (mesaj dedicat daca este gol; format 1-2 litere, 1-3 cifre nu toate zero, 1-3 litere; accepta spatii sau o singura cratima intre grupuri) si formatarea automata cu spatii (ex: B111POP sau B-111-POP devin B 111 POP)
- Validarea campurilor goale pentru nume si prenume (afiseaza mesaje de eroare dedicate daca acestea nu sunt completate)
- Prevenirea inregistrarilor duplicate dupa numarul de inmatriculare normalizat (indiferent de tipul vehiculului, spatii, cratime sau litere mari/mici; verificarea se face inainte de verificarea capacitatii si parcurge toate randurile din tabel):
  - daca coincid atat numarul de inmatriculare, cat si persoana (nume si prenume), mesajul indica explicit ca ambele au fost deja introduse (precizand si tipul inregistrat daca difera)
  - daca coincide doar numarul de inmatriculare, mesajul indica doar ca numarul de inmatriculare a fost deja introdus
  - aceeasi persoana poate parca un alt numar de inmatriculare
- Selectie unica in tabel (nu permite selectarea simultana a mai multor randuri)
- Ferestre de confirmare (Yes/No) la:
  - intrarea vehiculului (afiseaza numarul, tipul, proprietarul si locul alocat)
  - iesirea vehiculului (afiseaza numarul de inmatriculare, durata taxata si suma de plata)
  - salvarea raportului PDF (anunta resetarea incasarilor la 0.00 lei inainte de scrierea fisierului)
  - inchiderea aplicatiei (cu sunet de avertizare, atat din meniul Fisier -> Iesire, cat si din butonul X)
- Mesaj de atentionare daca se apasa butonul de iesire fara a selecta un vehicul din tabel
- Protectie prin try/except la citirea si scrierea fisierelor CSV (PermissionError, OSError, csv.Error) si citire cu utf-8-sig (compatibil si cu fisiere CSV UTF-8 salvate cu BOM din Excel): evita desincronizarea dintre tabel si fisiere la intrare/iesire (cu restaurarea fisierului activ daca scrierea in istoric esueaza), pastreaza tabelul intact la eroare de reincarcare si afiseaza "eroare CSV" la incasari in loc sa opreasca aplicatia
- Verificarea automata a fisierului parcare_activa.csv la pornire si reincarcare: semnaleaza printr-un singur avertisment locurile peste CAPACITATE_MAXIMA, locurile duplicate, locurile invalide (gol, P0, P-2, text nenumeric pastrat fara prefixul P) si numerele de inmatriculare duplicate
- Monitorizarea in timp real a locurilor libere si ocupate cu ajutorul unei harti a locurilor de parcare (numara vehiculele reale din tabel), cu redimensionarea automata a casutei cu numele pentru texte lungi (inclusiv gestionarea cratimelor izolate) si evidentierea cu portocaliu a locurilor peste capacitate (P25*) sau duplicate (P1!), cu afisarea tuturor vehiculelor de pe locul duplicat si a locurilor invalide in bannerul de avertizare
- Calculul automat al tarifului de plata (rotunjit in sus la ora intreaga, minim 1 ora)
- Evidenta si salvarea istoricului incasarilor, precum si calculul incasarilor totale cumulate
- Actualizarea automata a sumelor pentru vehiculele active la fiecare 10 secunde
- Exportul rapoartelor in format PDF (cu incadrarea textelor lungi in celule, repetarea antetelor pe pagini noi, includerea vehiculelor active si a istoricului tranzactiilor finalizate, detectarea fonturilor cu diacritice pe Windows/Linux/macOS, escaparea caracterelor XML speciale, marcarea eventualelor sume invalide si gestionarea erorilor PermissionError/OSError)
- Resetarea automata a incasarilor totale la 0.00 lei dupa salvarea confirmata a raportului PDF (fara pop-up suplimentar la final, dar cu avertisment daca istoricul nu poate fi golit), pastrand intacte vehiculele active si suma din "Parcare activa"
- Titlu uniform ("Gestionarea unei parcari") in fereastra principala, raportul PDF, manualul de utilizare si fereastra Despre
- Meniu integrat cu Fisier -> Salveaza raport, Fisier -> Actualizeaza, Fisier -> Iesire si Ajutor -> Manual de utilizare, Ajutor -> Despre


2. Cerinte de sistem si biblioteci utilizate:

- Python versiunea 3

Biblioteci standard:

- tkinter, tkinter.ttk: construirea interfetei grafice, ferestre, tabele (Treeview), liste derulante (Combobox) (pe unele distributii Linux poate fi necesara instalarea pachetului python3-tk)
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
Pentru instalarea bibliotecii externe reportlab, se executa in terminal comanda - pip install reportlab (sau pip3 install reportlab pe Linux/macOS)


3. Instructiuni de rulare:
1. La prima utilizare, se instaleaza biblioteca externa reportlab: pip install reportlab (sau pip3 install reportlab).
2. Se deschide un terminal in directorul proiectului si se executa comanda: python main.py
   (alternativ, in functie de sistem: py main.py pe Windows sau python3 main.py pe Linux/macOS).


4. Fisierele proiectului si datele generate automat:
Fisiere sursa / documentatie:
- main.py: fisierul care trebuie sa fie rulat pentru a porni aplicatia
- interfata.py: fisierul care contine codul pentru interfata grafica, harta interactiva, logica de tarifare si exportul PDF
- date.py: fisierul care gestioneaza validarea/normalizarea numerelor de inmatriculare, validarea/formatarea numelui si prenumelui si operatiile cu fisierele CSV (inclusiv incarcarea istoricului incasarilor)
- README.txt: documentatia scurta a proiectului si instructiunile de rulare

Date generate / actualizate automat:
- parcare_activa.csv: fisierul care pastreaza vehiculele aflate in prezent in parcare si locurile alocate acestora (salvat in directorul proiectului)
- istoric_incasari.csv: fisierul care pastreaza istoricul vehiculelor iesite si sumele incasate (se goleste automat la salvarea confirmata a raportului PDF)
- rapoartele PDF exportate: se salveaza in locatia si sub numele alese de utilizator in fereastra de dialog


5. Setari configurabile in interfata.py:
- TITLU_APLICATIE: titlul afisat in ferestre si in raportul PDF (implicit "Gestionarea unei parcari")
- CAPACITATE_MAXIMA: numarul total de locuri din parcare (implicit 20)
- TARIFE_ORARE: tariful pe ora in lei pentru fiecare tip de vehicul (implicit autoturism: 5.0, motocicleta: 3.0, duba: 8.0)

Nota: dupa modificarea acestor setari, este necesara repornirea aplicatiei pentru ca schimbarile sa se aplice.


6. Depanare rapida:
- Daca biblioteca reportlab nu este instalata, se ruleaza in terminal pip install reportlab (sau pip3 install reportlab).
- Daca apar erori de scriere sau citire (PermissionError / "eroare CSV"), se verifica sa nu fie deschise fisierele parcare_activa.csv, istoric_incasari.csv sau raportul PDF in alt program (ex: Excel, viewer PDF) si sa respecte codificarea UTF-8.
- Sunetul de avertizare la inchidere foloseste winsound pe Windows; pe Linux/macOS se foloseste automat semnalul sistem (root.bell()).