import csv  # Biblioteca standard pentru citirea si scrierea fisierelor de tip tabel (.csv)
import os  # Biblioteca pentru verificarea existentei fisierelor pe disc (os.path.exists)
import re  # Biblioteca pentru expresii regulate (regex), folosita la validarea numerelor de inmatriculare
from datetime import datetime  # Pentru obtinerea datei curente in format DD-MM-YYYY

FISIER_ACTIV = "parcare_activa.csv"  # Numele fisierului care stocheaza masinile aflate acum in parcare
FISIER_ISTORIC = "istoric_incasari.csv"  # Numele fisierului care stocheaza tranzactiile finalizate (iesirile)


def valideaza_numar_inmatriculare(nr):
    # Verifica daca numarul respecta formatul: Initialele judetului + Numar + Litere
    nr_curat = nr.strip().upper()  # Elimina spatiile de la inceput/sfarsit si transforma literele in majuscule
    tipar = r"^[A-Z]{1,2}\s?\d{1,3}\s?[A-Z]{1,3}$"  # 1-2 litere, spatiu optional, 1-3 cifre, spatiu optional, 1-3 litere
    return bool(re.match(tipar, nr_curat))  # Returneaza True daca respecta tiparul, False in caz contrar


def incarca_masini_active():
    # Citeste masinile aflate in parcare din fisierul CSV (5 coloane: nr, tip, ora, data, loc)
    masini = []  # Lista in care vor fi stocate datele vehiculelor active

    if not os.path.exists(FISIER_ACTIV):  # Daca fisierul nu a fost creat inca, returneaza o lista goala
        return masini

    with open(FISIER_ACTIV, mode="r", encoding="utf-8", newline="") as file:  # Deschide fisierul in modul citire ("r")
        cititor = csv.reader(file)  # Initializeaza cititorul CSV
        for rand in cititor:  # Parcurge fiecare rand din fisier
            if len(rand) == 5:  # Se asigura ca randul are exact cele 5 coloane asteptate
                if rand[0] == "nr_inmatriculare":  # Sare peste randul cu antetul tabelului
                    continue
                masini.append(rand)  # Adauga datele masinii in lista

    return masini


def salveaza_masini_active(masini):
    # Salveaza lista completa de masini active in fisierul CSV (suprascrie fisierul cu starea curenta)
    with open(FISIER_ACTIV, mode="w", encoding="utf-8", newline="") as f:  # Deschide in modul scriere/suprascriere ("w")
        scriitor = csv.writer(f)  # Initializeaza scriitorul CSV
        scriitor.writerow(["nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare", "loc"])  # Scrie antetul
        for masina in masini:  # Scrie fiecare masina pe un rand nou
            scriitor.writerow(masina)


def adauga_in_istoric(nr_inmatriculare, tip_vehicul, ora_intrare, data_intrare, ora_iesire, data_iesire, ore_taxate, suma):
    # Adauga o tranzactie finalizata la sfarsitul fisierului istoric_incasari.csv
    fisier_exista = os.path.exists(FISIER_ISTORIC)  # Verifica daca fisierul exista deja inainte de deschidere

    with open(FISIER_ISTORIC, mode="a", encoding="utf-8", newline="") as f:  # Modul "a" (append) adauga la final fara sa stearga datele vechi
        scriitor = csv.writer(f)
        if not fisier_exista:  # Daca fisierul abia a fost creat, scrie intai randul de antet (8 coloane)
            scriitor.writerow([
                "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
                "ora_iesire", "data_iesire", "ore_taxate", "suma_lei"
            ])
        scriitor.writerow([  # Adauga tranzactia cu suma formatata la 2 zecimale (ex: 15.00)
            nr_inmatriculare, tip_vehicul, ora_intrare, data_intrare,
            ora_iesire, data_iesire, ore_taxate, f"{suma:.2f}"
        ])


def reseteaza_istoric():
    # Goleste istoricul incasarilor (reseteaza incasarile totale la 0.00 lei), pastrand antetul
    with open(FISIER_ISTORIC, mode="w", encoding="utf-8", newline="") as f:  # Modul "w" sterge vechiul continut
        scriitor = csv.writer(f)
        scriitor.writerow([  # Rescrie doar antetul tabelului
            "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
            "ora_iesire", "data_iesire", "ore_taxate", "suma_lei"
        ])


def calculeaza_incasari_azi():
    # Calculeaza totalul incasat in data de azi (DD-MM-YYYY) din istoricul salvat
    total = 0.0
    if not os.path.exists(FISIER_ISTORIC):  # Daca nu exista istoric, totalul este 0.0
        return total

    data_azi = datetime.now().strftime("%d-%m-%Y")  # Data curenta formatata identic cu cea din CSV

    with open(FISIER_ISTORIC, mode="r", encoding="utf-8", newline="") as f:
        cititor = csv.reader(f)
        for rand in cititor:
            if len(rand) == 8 and rand[0] != "nr_inmatriculare":  # Verifica validitatea randului si sare peste antet
                data_iesire = rand[5]  # Coloana 6 (index 5) este data_iesire
                if data_iesire == data_azi:  # Aduna doar sumele incasate astazi
                    try:
                        total += float(rand[7])  # Coloana 8 (index 7) este suma_lei
                    except ValueError:  # Ignora randurile unde suma nu poate fi convertita in numar
                        continue

    return total


def calculeaza_incasari_totale():
    # Calculeaza totalul incasat din toate tranzactiile aflate in istoric_incasari.csv
    total = 0.0
    if not os.path.exists(FISIER_ISTORIC):  # Daca fisierul nu exista, returneaza 0.0
        return total

    with open(FISIER_ISTORIC, mode="r", encoding="utf-8", newline="") as f:
        cititor = csv.reader(f)
        for rand in cititor:
            if len(rand) == 8 and rand[0] != "nr_inmatriculare":  # Verifica cele 8 coloane si sare peste antet
                try:
                    total += float(rand[7])  # Aduna suma fiecarui vehicul iesit
                except ValueError:  # Protejeaza programul in cazul unui rand cu date invalide
                    continue

    return total