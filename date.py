import csv  # Biblioteca standard pentru citirea si scrierea fisierelor tabelare (.csv)
import math  # Biblioteca pentru verificarea numerelor finite la calculul incasarilor
import os  # Biblioteca pentru verificarea existentei fisierelor si lucrul cu caile pe disc
import re  # Biblioteca pentru expresii regulate, folosita la validarea textului

# Caile sunt legate de folderul proiectului ca fisierele sa se salveze aici mereu
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FISIER_ACTIV = os.path.join(BASE_DIR, "parcare_activa.csv")  # Fisierul care retine vehiculele aflate in prezent in parcare
FISIER_ISTORIC = os.path.join(BASE_DIR, "istoric_incasari.csv")  # Fisierul care retine tranzactiile finalizate

# Antetele tabelelor CSV sunt pastrate intr-un singur loc pentru consistenta
ANTET_ACTIV = [
    "nr_inmatriculare", "tip_vehicul", "nume", "prenume",
    "ora_intrare", "data_intrare", "loc"
]
ANTET_ISTORIC = [
    "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
    "ora_iesire", "data_iesire", "ore_taxate", "suma_lei"
]

# Expresie pentru literele permise in nume si prenume (inclusiv diacritice romanesti, ambele standarde)
_LITERE_NUME = r"[A-Za-zĂăÂâÎîȘșȚțŞşŢţ]+"


def _scrie_csv_atomic(cale_fisier, antet, randuri):
    # Scrie intr-un fisier temporar si il inlocuieste atomic, ca sa nu se corupa datele la eroare
    director = os.path.dirname(os.path.abspath(cale_fisier))
    os.makedirs(director, exist_ok=True)
    cale_temp = cale_fisier + ".tmp"
    try:
        with open(cale_temp, mode="w", encoding="utf-8", newline="") as f:
            scriitor = csv.writer(f)
            scriitor.writerow(antet)
            for rand in randuri:
                scriitor.writerow(rand)
            f.flush()
            os.fsync(f.fileno())
        os.replace(cale_temp, cale_fisier)
    except Exception:
        # Sterge fisierul temporar daca scrierea a esuat, pastrand fisierul original intact
        if os.path.exists(cale_temp):
            try:
                os.remove(cale_temp)
            except OSError:
                pass
        raise


def _formateaza_text_compus(text, max_cuvinte):
    # Imparte textul dupa spatii, tab-uri sau una ori mai multe cratime si le uneste cu o singura cratima
    if text is None:
        return None
    text_curat = str(text).strip()
    if not text_curat:
        return None
    parti = [p.capitalize() for p in re.split(r"[ \t\-]+", text_curat) if p]
    if len(parti) == 0 or len(parti) > max_cuvinte:
        return None
    return "-".join(parti)


def normalizeaza_numar_inmatriculare(nr):
    # Scoate toate spatiile si cratimele pentru compararea corecta a numerelor
    if nr is None:
        return ""
    return re.sub(r"[\s\-]+", "", str(nr).strip().upper())


def normalizeaza_text_comparare(text):
    # Transforma spatiile si cratimele repetate intr-o singura cratima si trece textul la litere mici
    if text is None:
        return ""
    text_curat = str(text).strip().lower()
    text_curat = re.sub(r"[ \t\-]+", "-", text_curat)
    return text_curat.strip("-")


def valideaza_numar_inmatriculare(nr):
    # Verifica daca numarul respecta formatul: initialele judetului, cifre si litere
    if nr is None:
        return False
    nr_curat = str(nr).strip().upper()  # Elimina spatiile de la capete si transforma literele in majuscule
    # Foloseste fullmatch si [ \t] ca sa nu accepte caractere newline ascunse in interior
    tipar = r"^[A-Z]{1,2}(?:[ \t]*-[ \t]*|[ \t]+)?(\d{1,3})(?:[ \t]*-[ \t]*|[ \t]+)?[A-Z]{1,3}$"
    potrivire = re.fullmatch(tipar, nr_curat)
    if not potrivire:
        return False
    # Nu permite ca numarul din mijloc sa fie format doar din zero (0, 00, 000)
    cifre = potrivire.group(1)
    if int(cifre) == 0:
        return False
    return True


def formateaza_nume(nume):
    # Accepta cel mult doua cuvinte si le uneste printr-o singura cratima (ex. Popescu --- Ionescu -> Popescu-Ionescu)
    return _formateaza_text_compus(nume, max_cuvinte=2)


def formateaza_prenume(prenume):
    # Accepta cel mult trei cuvinte si le uneste printr-o singura cratima
    return _formateaza_text_compus(prenume, max_cuvinte=3)


def valideaza_nume_sau_prenume(text, max_cuvinte=2):
    # Verifica sa contina doar litere, cu spatii sau cratime (inclusiv multiple) intre cuvinte, fara cratime la capete
    if text is None or max_cuvinte < 1:
        return False
    text_curat = str(text).strip()
    if not text_curat:
        return False
    # Respinge cratimele la inceput/sfarsit, cifrele, simbolurile si newline-urile interne;
    # permite spatii si/sau una ori mai multe cratime intre cuvinte (ex. "Popescu --- Ionescu")
    tipar = rf"^{_LITERE_NUME}(?:[ \t\-]+{_LITERE_NUME})*$"
    if not re.fullmatch(tipar, text_curat):
        return False
    parti = [p for p in re.split(r"[ \t\-]+", text_curat) if p]
    return 1 <= len(parti) <= max_cuvinte


def incarca_masini_active():
    # Citeste inregistrarile active din fisierul CSV (utf-8-sig elimina automat BOM-ul din Excel)
    masini = []

    if not os.path.exists(FISIER_ACTIV):  # Daca fisierul nu exista inca, intoarce o lista goala
        return masini

    with open(FISIER_ACTIV, mode="r", encoding="utf-8-sig", newline="") as file:  # Deschide fisierul pentru citire
        cititor = csv.reader(file)
        for rand in cititor:
            if not rand or all(str(celula).strip() == "" for celula in rand):  # Sare peste randurile goale
                continue
            primul = str(rand[0]).strip()
            if primul.lower() == "nr_inmatriculare":  # Sare peste randul cu antetul tabelului
                continue
            if len(rand) == 7:
                masini.append([str(c).strip() for c in rand])
            elif len(rand) == 5:  # Pastreaza compatibilitatea cu fisierele vechi
                r = [str(c).strip() for c in rand]
                masini.append([r[0], r[1], "", "", r[2], r[3], r[4]])

    return masini


def salveaza_masini_active(masini):
    # Rescrie atomic fisierul CSV cu lista actuala de vehicule din tabel
    _scrie_csv_atomic(FISIER_ACTIV, ANTET_ACTIV, masini)


def adauga_in_istoric(nr_inmatriculare, tip_vehicul, ora_intrare, data_intrare, ora_iesire, data_iesire, ore_taxate, suma):
    # Adauga o tranzactie finalizata la sfarsitul fisierului de istoric
    suma_val = float(suma)
    if not math.isfinite(suma_val) or suma_val < 0:
        raise ValueError("Suma tranzactiei trebuie sa fie un numar finit pozitiv sau zero.")
    ore_val = int(ore_taxate)
    if ore_val < 1:
        raise ValueError("Numarul de ore taxate trebuie sa fie cel putin 1.")

    # Verifica daca fisierul are continut si daca se termina cu linie noua
    fisier_exista_si_nu_e_gol = (
        os.path.exists(FISIER_ISTORIC) and os.path.getsize(FISIER_ISTORIC) > 0
    )
    are_newline_final = True
    if fisier_exista_si_nu_e_gol:
        with open(FISIER_ISTORIC, mode="rb") as f_check:
            f_check.seek(-1, os.SEEK_END)
            ultimul_byte = f_check.read(1)
            are_newline_final = ultimul_byte in (b"\n", b"\r")

    with open(FISIER_ISTORIC, mode="a", encoding="utf-8", newline="") as f:  # Modul append adauga la final
        if fisier_exista_si_nu_e_gol and not are_newline_final:
            f.write("\n")  # Evita lipirea noului rand de ultimul rand daca fisierul a fost editat manual
        scriitor = csv.writer(f)
        if not fisier_exista_si_nu_e_gol:  # Daca fisierul abia a fost creat sau este gol, scrie antetul
            scriitor.writerow(ANTET_ISTORIC)
        scriitor.writerow([
            str(nr_inmatriculare).strip(),
            str(tip_vehicul).strip(),
            str(ora_intrare).strip(),
            str(data_intrare).strip(),
            str(ora_iesire).strip(),
            str(data_iesire).strip(),
            ore_val,
            f"{suma_val:.2f}"
        ])
        f.flush()
        os.fsync(f.fileno())


def incarca_istoric_incasari():
    # Citeste toate tranzactiile finalizate din fisierul de istoric (utf-8-sig elimina automat BOM-ul din Excel)
    tranzactii = []
    if not os.path.exists(FISIER_ISTORIC):
        return tranzactii

    with open(FISIER_ISTORIC, mode="r", encoding="utf-8-sig", newline="") as f:
        cititor = csv.reader(f)
        for rand in cititor:
            if not rand or all(str(celula).strip() == "" for celula in rand):
                continue
            if len(rand) == 8 and str(rand[0]).strip().lower() != "nr_inmatriculare":
                tranzactii.append([str(c).strip() for c in rand])

    return tranzactii


def reseteaza_istoric():
    # Goleste atomic istoricul incasarilor si pastreaza doar antetul tabelului
    _scrie_csv_atomic(FISIER_ISTORIC, ANTET_ISTORIC, [])


def parseaza_suma_valida(valoare):
    # Converteste o suma text in float finit si >= 0; intoarce None daca valoarea nu este valida
    try:
        suma = float(str(valoare).strip())
    except (ValueError, TypeError):
        return None
    if not math.isfinite(suma) or suma < 0:
        return None
    return suma


def calculeaza_incasari_totale():
    # Aduna toate sumele valide inregistrate in fisierul de istoric
    total = 0.0
    for rand in incarca_istoric_incasari():
        suma = parseaza_suma_valida(rand[7])
        if suma is not None:
            total += suma
    return total