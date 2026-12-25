import csv  # Biblioteca standard pentru citirea si scrierea fisierelor tabelare (.csv)
import os  # Biblioteca pentru verificarea existentei fisierelor si lucrul cu caile pe disc
import re  # Biblioteca pentru expresii regulate, folosita la validarea textului

# Caile sunt legate de folderul proiectului ca fisierele sa se salveze aici mereu
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FISIER_ACTIV = os.path.join(BASE_DIR, "parcare_activa.csv")  # Fisierul care retine vehiculele aflate in prezent in parcare
FISIER_ISTORIC = os.path.join(BASE_DIR, "istoric_incasari.csv")  # Fisierul care retine tranzactiile finalizate


def normalizeaza_numar_inmatriculare(nr):
    # Scoate toate spatiile si cratimele pentru compararea corecta a numerelor
    return re.sub(r"[\s\-]+", "", str(nr).strip().upper())


def valideaza_numar_inmatriculare(nr):
    # Verifica daca numarul respecta formatul: initialele judetului, cifre si litere
    nr_curat = nr.strip().upper()  # Elimina spatiile de la capete si transforma literele in majuscule
    tipar = r"^[A-Z]{1,2}(?:\s*-\s*|\s+)?(\d{1,3})(?:\s*-\s*|\s+)?[A-Z]{1,3}$"
    potrivire = re.match(tipar, nr_curat)
    if not potrivire:
        return False
    # Nu permite ca numarul din mijloc sa fie format doar din zero (0, 00, 000)
    cifre = potrivire.group(1)
    if int(cifre) == 0:
        return False
    return True


def formateaza_nume(nume):
    # Returneaza textul curatat cu prima litera mare
    return nume.strip().capitalize()


def formateaza_prenume(prenume):
    # Imparte textul dupa spatii sau cratime si formateaza fiecare cuvant
    parti = [p.capitalize() for p in re.split(r"[\s\-]+", prenume.strip()) if p]
    if len(parti) == 0 or len(parti) > 3:  # Accepta cel mult trei cuvinte
        return None
    return "-".join(parti)  # Le uneste prin cratima daca sunt doua sau trei


def valideaza_nume_sau_prenume(text, max_cuvinte=2):
    # Verifica sa contina doar litere, spatii sau cratime si sa respecte limita de cuvinte
    text_curat = text.strip()
    if not text_curat:
        return False
    if not re.match(r"^[A-Za-zĂăÂâÎîȘșȚțŞşŢţ\s\-]+$", text_curat):
        return False
    parti = [p for p in re.split(r"[\s\-]+", text_curat) if p]
    return 1 <= len(parti) <= max_cuvinte


def incarca_masini_active():
    # Citeste inregistrarile active din fisierul CSV
    masini = []

    if not os.path.exists(FISIER_ACTIV):  # Daca fisierul nu exista inca, intoarce o lista goala
        return masini

    with open(FISIER_ACTIV, mode="r", encoding="utf-8", newline="") as file:  # Deschide fisierul pentru citire
        cititor = csv.reader(file)
        for rand in cititor:
            if len(rand) == 7:
                if rand[0] == "nr_inmatriculare":  # Sare peste randul cu antetul tabelului
                    continue
                masini.append(rand)
            elif len(rand) == 5 and rand[0] != "nr_inmatriculare":  # Pastreaza compatibilitatea cu fisierele vechi
                masini.append([rand[0], rand[1], "", "", rand[2], rand[3], rand[4]])

    return masini


def salveaza_masini_active(masini):
    # Rescrie fisierul CSV cu lista actuala de vehicule din tabel
    with open(FISIER_ACTIV, mode="w", encoding="utf-8", newline="") as f:  # Deschide fisierul pentru scriere
        scriitor = csv.writer(f)
        scriitor.writerow([
            "nr_inmatriculare", "tip_vehicul", "nume", "prenume",
            "ora_intrare", "data_intrare", "loc"
        ])
        for masina in masini:
            scriitor.writerow(masina)


def adauga_in_istoric(nr_inmatriculare, tip_vehicul, ora_intrare, data_intrare, ora_iesire, data_iesire, ore_taxate, suma):
    # Adauga o tranzactie finalizata la sfarsitul fisierului de istoric
    # Verifica si daca fisierul are continut ca sa scrie antetul cand este gol
    fisier_exista_si_nu_e_gol = (
        os.path.exists(FISIER_ISTORIC) and os.path.getsize(FISIER_ISTORIC) > 0
    )

    with open(FISIER_ISTORIC, mode="a", encoding="utf-8", newline="") as f:  # Modul append adauga la final
        scriitor = csv.writer(f)
        if not fisier_exista_si_nu_e_gol:  # Daca fisierul abia a fost creat sau este gol, scrie antetul
            scriitor.writerow([
                "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
                "ora_iesire", "data_iesire", "ore_taxate", "suma_lei"
            ])
        scriitor.writerow([
            nr_inmatriculare, tip_vehicul, ora_intrare, data_intrare,
            ora_iesire, data_iesire, ore_taxate, f"{suma:.2f}"
        ])


def incarca_istoric_incasari():
    # Citeste toate tranzactiile finalizate din fisierul de istoric
    tranzactii = []
    if not os.path.exists(FISIER_ISTORIC):
        return tranzactii

    with open(FISIER_ISTORIC, mode="r", encoding="utf-8", newline="") as f:
        cititor = csv.reader(f)
        for rand in cititor:
            if len(rand) == 8 and rand[0] != "nr_inmatriculare":
                tranzactii.append(rand)

    return tranzactii


def reseteaza_istoric():
    # Goleste istoricul incasarilor si pastreaza doar antetul tabelului
    with open(FISIER_ISTORIC, mode="w", encoding="utf-8", newline="") as f:
        scriitor = csv.writer(f)
        scriitor.writerow([
            "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
            "ora_iesire", "data_iesire", "ore_taxate", "suma_lei"
        ])


def calculeaza_incasari_totale():
    # Aduna toate sumele inregistrate in fisierul de istoric
    total = 0.0
    for rand in incarca_istoric_incasari():
        try:
            total += float(rand[7])
        except ValueError:  # Ignora randurile cu valori invalide
            continue

    return total