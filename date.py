import csv  # Pentru citirea si scrierea fisierelor CSV
import io  # Pentru serializarea in memorie a randurilor CSV inainte de scriere
import math  # Pentru verificarea valorilor numerice finite (excludem NaN si inf)
import os  # Pentru cai relative, fsync si redenumire atomica
import re  # Pentru validarea si formatarea numerelor de inmatriculare si a numelor
import shutil  # Pentru copierea sigura pe disc a fisierului istoric la adaugare atomica
import tempfile  # Pentru crearea fisierelor temporare in acelasi director (scriere atomica)
import unicodedata  # Pentru normalizarea NFC/NFD si verificarea alfabetului latin

# Cai absolute catre fisierele CSV din acelasi director cu scriptul
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FISIER_ACTIV = os.path.join(BASE_DIR, "parcare_activa.csv")
FISIER_ISTORIC = os.path.join(BASE_DIR, "istoric_incasari.csv")

# Structura coloanelor (capetele de tabel) pentru cele doua fisiere CSV
ANTET_ACTIV = [
    "nr_inmatriculare", "tip_vehicul", "nume", "prenume",
    "ora_intrare", "data_intrare", "loc"
]
ANTET_ISTORIC = [
    "nr_inmatriculare", "tip_vehicul", "ora_intrare", "data_intrare",
    "ora_iesire", "data_iesire", "ore_taxate", "suma"
]

# Cele 41 de coduri de judet + Municipiul Bucuresti (B)
CODURI_JUDETE_RO = frozenset({
    "AB", "AG", "AR", "B", "BC", "BH", "BN", "BR", "BT", "BV", "BZ",
    "CJ", "CL", "CS", "CT", "CV", "DB", "DJ", "GJ", "GL", "GR", "HD",
    "HR", "IF", "IL", "IS", "MH", "MM", "MS", "NT", "OT", "PH", "SB",
    "SJ", "SM", "SV", "TL", "TM", "TR", "VL", "VN", "VS"
})


def elimina_diacritice(text):
    # Transforma diacriticele in litere ASCII pentru comparatii uniforme
    descompus = unicodedata.normalize("NFD", str(text))
    # Categoria Unicode "Mn" reprezinta semnele diacritice separate dupa descompunere
    return "".join(ch for ch in descompus if unicodedata.category(ch) != "Mn")


def normalizeaza_diacritice(text):
    # Normalizeaza mai intai secventele NFD (ex. s + virgula combinata) in NFC,
    # apoi inlocuieste sedilele vechi (ş, ţ) cu virgulele standard romanesti (ș, ț)
    compus = unicodedata.normalize("NFC", str(text))
    return (
        compus
        .replace("\u015f", "\u0219")
        .replace("\u015e", "\u0218")
        .replace("\u0163", "\u021b")
        .replace("\u0162", "\u021a")
    )


def _este_litera_latina(ch):
    # Accepta doar litere din alfabetul latin (inclusiv diacritice romanesti si europene)
    return ch.isalpha() and unicodedata.name(ch, "").startswith("LATIN ")


def _curata_celula_antet(text):
    # Elimina eventualul BOM UTF-8, diacriticele si uniformizeaza spatiile si majusculele
    fara_bom = str(text).lstrip("\ufeff").strip()
    fara_diac = elimina_diacritice(fara_bom)
    return re.sub(r"\s+", " ", fara_diac).lower()


def _este_antet_activ(rand):
    # Verifica daca randul este cap de tabel (accepta mai multe variante de scriere)
    if not rand:
        return False
    prima = _curata_celula_antet(rand[0])
    return prima in (
        "nr_inmatriculare", "nr. inmatriculare", "nr inmatriculare",
        "numar_inmatriculare", "numar inmatriculare", "numar. inmatriculare"
    )


def _este_antet_istoric(rand):
    # Refoloseste aceeasi verificare, ambele fisiere incepand cu coloana de inmatriculare
    return _este_antet_activ(rand)


def _scrie_csv_atomic(cale_fisier, antet, randuri):
    # Scrie intr-un fisier temporar din acelasi folder, apoi il inlocuieste atomic cu os.replace
    director = os.path.dirname(os.path.abspath(cale_fisier))
    os.makedirs(director, exist_ok=True)
    cale_tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=director,
            prefix=".tmp_",
            suffix=".csv",
            delete=False
        ) as f:
            cale_tmp = f.name
            writer = csv.writer(f)
            writer.writerow(antet)
            writer.writerows(randuri)
            f.flush()
            # Forteaza scrierea pe disc inainte de redenumire
            os.fsync(f.fileno())
        os.replace(cale_tmp, cale_fisier)
        # Evita stergerea in blocul finally dupa mutarea reusita
        cale_tmp = None
    finally:
        # Sterge fisierul temporar daca apare o eroare inainte de inlocuire
        if cale_tmp and os.path.exists(cale_tmp):
            try:
                os.remove(cale_tmp)
            except OSError:
                pass


def parseaza_suma_valida(valoare):
    # Valideaza ca suma este un numar finit >= 0 si normalizeaza -0.0 la 0.0
    # Respinge valorile booleene si caracterele de subliniere din siruri
    # Verificat separat deoarece in Python bool este subclasa de int (float(True) == 1.0)
    if isinstance(valoare, bool):
        raise ValueError("Sumă invalidă")
    if isinstance(valoare, str):
        text_suma = valoare.strip()
        if not text_suma or "_" in text_suma:
            raise ValueError("Sumă invalidă")
        valoare_parsare = text_suma
    elif isinstance(valoare, (bytes, bytearray)):
        if b"_" in valoare:
            raise ValueError("Sumă invalidă")
        valoare_parsare = valoare
    else:
        valoare_parsare = valoare
    try:
        suma_val = float(valoare_parsare)
    except (TypeError, ValueError) as exc:
        raise ValueError("Sumă invalidă") from exc
    if not math.isfinite(suma_val) or suma_val < 0:
        raise ValueError("Sumă negativă sau ne-finită")
    return 0.0 if suma_val == 0.0 else suma_val


def normalizeaza_numar_inmatriculare(nr):
    # Elimina spatiile si cratimele pentru comparatii uniforme (ex. duplicate)
    return re.sub(r"[\s\-]+", "", str(nr).strip().upper())


def verifica_numar_inmatriculare(nr):
    # Verifica strict formatul romanesc: cod judet valid, separatori consecventi, cifre si 3 litere
    nr_curat = str(nr).strip().upper()
    if not nr_curat:
        return False, "Introduceți numărul de înmatriculare!"

    # Permite exclusiv: lipit (B123ABC), cu spatii (B 123 ABC) sau cu cratime (B-123-ABC)
    tipar_lipit = r"^([A-Z]{1,2})([0-9]+)([A-Z]+)$"
    tipar_spatii = r"^([A-Z]{1,2}) +([0-9]+) +([A-Z]+)$"
    tipar_cratime = r"^([A-Z]{1,2})-([0-9]+)-([A-Z]+)$"

    potrivire = (
        re.fullmatch(tipar_lipit, nr_curat)
        or re.fullmatch(tipar_spatii, nr_curat)
        or re.fullmatch(tipar_cratime, nr_curat)
    )
    if not potrivire:
        if " " in nr_curat and "-" in nr_curat:
            return False, (
                "Nu combinați spații cu cratime în numărul de înmatriculare!\n"
                "Folosiți formatul B123ABC, B 123 ABC sau B-123-ABC."
            )
        return False, (
            "Format invalid! Folosiți modelul românesc: județ + cifre + 3 litere\n"
            "(ex: B 123 ABC, B-123-ABC, CJ 01 XYZ sau IF01ABC)."
        )

    judet, cifre, litere = potrivire.groups()
    if judet not in CODURI_JUDETE_RO:
        return False, f"Codul de județ „{judet}” nu este un cod valid din România."

    if judet == "B":
        if len(cifre) not in (2, 3):
            return False, "Pentru București (B), numărul trebuie să conțină 2 sau 3 cifre (ex: B 01 ABC, B 123 ABC)."
    else:
        if len(cifre) != 2:
            return False, f"Pentru județul {judet}, numărul trebuie să conțină exact 2 cifre (ex: {judet} 01 ABC)."

    if int(cifre) == 0:
        return False, "Grupul de cifre nu poate fi format doar din zerouri."

    if len(litere) != 3:
        return False, "Combinația finală trebuie să conțină exact 3 litere (ex: ABC)."

    if "Q" in litere:
        return False, "Litera „Q” nu este permisă în numerele de înmatriculare din România."

    if litere[0] in ("I", "O"):
        return False, (
            f"Combinația finală nu poate începe cu litera „{litere[0]}” "
            "(regulă oficială pentru evitarea confuziei cu cifrele 1 și 0)."
        )

    return True, ""


def valideaza_numar_inmatriculare(nr):
    # Pastreaza interfata simpla booleana pentru apeluri directe
    valid, _mesaj = verifica_numar_inmatriculare(nr)
    return valid


def formateaza_nume(nume):
    # Normalizeaza diacriticele, pune initiala mare si leaga cuvintele cu cratima
    text = normalizeaza_diacritice(nume).strip()
    parti = [p.capitalize() for p in re.split(r"[\s\-]+", text) if p]
    return "-".join(parti)


def formateaza_prenume(prenume):
    # Formateaza prenumele (1-3 cuvinte) sau returneaza None daca nu respecta limita
    text = normalizeaza_diacritice(prenume).strip()
    parti = [p.capitalize() for p in re.split(r"[\s\-]+", text) if p]
    if len(parti) == 0 or len(parti) > 3:
        return None
    return "-".join(parti)


def valideaza_nume_sau_prenume(text, max_cuvinte=2):
    # Verifica regulile numelui: fara cratime la capete/duble, doar litere latine si numar permis de cuvinte
    text_curat = normalizeaza_diacritice(text).strip()
    if (
        not text_curat
        or text_curat.startswith("-")
        or text_curat.endswith("-")
        or re.search(r"-\s*-", text_curat)
    ):
        return False
    # Accepta doar litere din alfabetul latin (inclusiv diacritice), spatii si cratime
    if not all(_este_litera_latina(ch) or ch in (" ", "-") for ch in text_curat):
        return False
    parti = [p for p in re.split(r"[\s\-]+", text_curat) if p]
    return 1 <= len(parti) <= max_cuvinte


def incarca_masini_active(returneaza_anomalii=False):
    # Citeste vehiculele active cu suport utf-8-sig (ignora BOM Excel) si semnaleaza randurile defecte
    masini = []
    anomalii = []
    if not os.path.exists(FISIER_ACTIV):
        return (masini, anomalii) if returneaza_anomalii else masini

    antet_verificat = False
    with open(FISIER_ACTIV, mode="r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for nr_linie, rand in enumerate(reader, start=1):
            if not rand or all(not c.strip() for c in rand):
                continue
            # Verifica doar primul rand ne-gol pentru a sari peste antet
            if not antet_verificat:
                antet_verificat = True
                if _este_antet_activ(rand):
                    continue
            curat = [c.strip() for c in rand]
            if len(curat) == 7:
                masini.append(curat)
            elif len(curat) == 5:
                # Compatibilitate cu formatul vechi fara nume si prenume
                masini.append([curat[0], curat[1], "", "", curat[2], curat[3], curat[4]])
            else:
                anomalii.append(f"Linia {nr_linie} ({len(curat)} coloane în loc de 7)")

    return (masini, anomalii) if returneaza_anomalii else masini


def salveaza_masini_active(masini):
    # Salveaza lista activa atomic pentru a preveni coruperea sau golirea fisierului
    _scrie_csv_atomic(FISIER_ACTIV, ANTET_ACTIV, masini)


def citeste_snapshot_istoric():
    # Citeste continutul brut al fisierului istoric pentru detectarea modificarilor externe
    if not os.path.exists(FISIER_ISTORIC):
        return None
    with open(FISIER_ISTORIC, mode="rb") as f:
        return f.read()


def parseaza_istoric_din_snapshot(snapshot, returneaza_anomalii=False):
    # Parseaza tranzactiile finalizate direct din datele brute ale fisierului
    tranzactii = []
    anomalii = []
    if snapshot is None:
        return (tranzactii, anomalii) if returneaza_anomalii else tranzactii

    text = snapshot.decode("utf-8-sig")
    antet_verificat = False
    # Trateaza textul decodat ca pe un fisier in memorie pentru csv.reader
    reader = csv.reader(io.StringIO(text, newline=""))
    for nr_linie, rand in enumerate(reader, start=1):
        if not rand or all(not c.strip() for c in rand):
            continue
        if not antet_verificat:
            antet_verificat = True
            if _este_antet_istoric(rand):
                continue
        curat = [c.strip() for c in rand]
        if len(curat) == 8:
            tranzactii.append(curat)
        else:
            anomalii.append(f"Linia {nr_linie} ({len(curat)} coloane în loc de 8)")

    return (tranzactii, anomalii) if returneaza_anomalii else tranzactii


def incarca_istoric_incasari(returneaza_anomalii=False):
    # Citeste tranzactiile finalizate cu suport utf-8-sig si semnaleaza randurile cu structura invalida
    snapshot = citeste_snapshot_istoric()
    return parseaza_istoric_din_snapshot(snapshot, returneaza_anomalii=returneaza_anomalii)


def adauga_in_istoric(
    nr, tip, ora_intrare, data_intrare, ora_iesire, data_iesire, ore_taxate, suma
):
    # Valideaza suma inainte de scriere si actualizeaza atomic fisierul istoric
    # (copie bytes + rand serializat + fsync + os.replace) pentru a evita randurile partiale
    suma_val = parseaza_suma_valida(suma)
    director = os.path.dirname(os.path.abspath(FISIER_ISTORIC))
    os.makedirs(director, exist_ok=True)

    # Serializeaza randul nou si antetul ca bytes UTF-8 inainte de a atinge discul
    buf = io.StringIO()
    csv.writer(buf).writerow([
        nr, tip, ora_intrare, data_intrare,
        ora_iesire, data_iesire, ore_taxate, f"{suma_val:.2f}"
    ])
    linie_noua_bytes = buf.getvalue().encode("utf-8")

    buf_antet = io.StringIO()
    csv.writer(buf_antet).writerow(ANTET_ISTORIC)
    antet_bytes = buf_antet.getvalue().encode("utf-8")

    este_gol = True
    lipseste_newline = False
    if os.path.exists(FISIER_ISTORIC):
        dimensiune = os.path.getsize(FISIER_ISTORIC)
        if dimensiune > 0:
            # Fisierele mici se citesc complet pentru a detecta cazurile cu doar BOM sau spatii
            if dimensiune <= 4096:
                with open(FISIER_ISTORIC, mode="rb") as f_check:
                    continut = f_check.read()
                fara_bom = continut
                while fara_bom.startswith(b"\xef\xbb\xbf"):
                    fara_bom = fara_bom[3:]
                if fara_bom.strip() != b"":
                    este_gol = False
                    lipseste_newline = continut[-1:] not in (b"\n", b"\r")
            else:
                este_gol = False
                # Pentru fisiere mari citeste doar ultimul octet ca sa detecteze lipsa newline-ului
                with open(FISIER_ISTORIC, mode="rb") as f_check:
                    f_check.seek(-1, os.SEEK_END)
                    ultimul_octet = f_check.read(1)
                    lipseste_newline = ultimul_octet not in (b"\n", b"\r")

    cale_tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=director,
            prefix=".tmp_",
            suffix=".csv",
            delete=False
        ) as f_tmp:
            cale_tmp = f_tmp.name
            if este_gol:
                f_tmp.write(antet_bytes)
            else:
                with open(FISIER_ISTORIC, mode="rb") as f_vechi:
                    shutil.copyfileobj(f_vechi, f_tmp)
                # Adauga terminator de linie ca randul nou sa nu se lipeasca de ultimul rand existent
                if lipseste_newline:
                    f_tmp.write(b"\r\n")
            f_tmp.write(linie_noua_bytes)
            f_tmp.flush()
            # Forteaza scrierea pe disc inainte de inlocuire
            os.fsync(f_tmp.fileno())
        os.replace(cale_tmp, FISIER_ISTORIC)
        cale_tmp = None
    finally:
        # Sterge fisierul temporar ramas in caz de eroare
        if cale_tmp and os.path.exists(cale_tmp):
            try:
                os.remove(cale_tmp)
            except OSError:
                pass


def calculeaza_incasari_totale(returneaza_anomalii=False):
    # Insumeaza incasarile valide si finite, raportand optional sumele invalide si liniile gresite
    tranzactii, anomalii_coloane = incarca_istoric_incasari(returneaza_anomalii=True)
    total = 0.0
    sume_invalide = 0

    for tr in tranzactii:
        try:
            total += parseaza_suma_valida(tr[7])
        except ValueError:
            sume_invalide += 1

    if returneaza_anomalii:
        return total, sume_invalide, anomalii_coloane
    return total


def reseteaza_istoric():
    # Reseteaza atomic istoricul incasarilor pastrand doar antetul CSV
    _scrie_csv_atomic(FISIER_ISTORIC, ANTET_ISTORIC, [])