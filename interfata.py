import math  # Pentru rotunjirea in sus la calculul orelor si al randurilor de pe harta
import os  # Pentru verificarea fonturilor cu diacritice din sistem
import re  # Pentru formatarea si normalizarea textelor
from datetime import datetime  # Pentru ora si data curenta si calculul duratei
from xml.sax.saxutils import escape  # Protejeaza textele din celulele PDF impotriva caracterelor speciale XML
import tkinter as tk  # Biblioteca principala pentru ferestre si elemente grafice
import tkinter.font as tkfont  # Pentru masurarea reala a latimii textului pe harta
from tkinter import ttk, messagebox, filedialog  # Elemente grafice moderne, mesaje popup si ferestre de salvare

try:
    import winsound  # Pentru sunetul de avertizare pe Windows
except ImportError:
    winsound = None  # Daca nu suntem pe Windows, folosim root.bell()

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    REPORTLAB_DISPONIBIL = True
except ImportError:
    REPORTLAB_DISPONIBIL = False

import date  # Conectam modulul nostru date.py

TITLU_APLICATIE = "Gestionarea unei parcari"
CAPACITATE_MAXIMA = 20
TARIFE_ORARE = {
    "autoturism": 5.0,
    "motocicleta": 3.0,
    "duba": 8.0
}
FORMAT_ORA = "%H:%M:%S"
FORMAT_DATA = "%d-%m-%Y"
FORMAT_COMPLET = "%d-%m-%Y %H:%M:%S"
FORMAT_COMPLET_FARA_SEC = "%d-%m-%Y %H:%M"

# Perechi (font_normal, font_bold) cautate in sistem pentru suport complet al diacriticelor romanesti in PDF
_FONTURI_SISTEM_PDF = [
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    (r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\calibrib.ttf"),
    (r"C:\Windows\Fonts\DejaVuSans.ttf", r"C:\Windows\Fonts\DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]

_TABEL_TRANSLITERARE = str.maketrans({
    "ă": "a", "Ă": "A",
    "â": "a", "Â": "A",
    "î": "i", "Î": "I",
    "ș": "s", "Ș": "S", "ş": "s", "Ş": "S",
    "ț": "t", "Ț": "T", "ţ": "t", "Ţ": "T",
})


def _translitereaza_diacritice(text):
    # Folosit doar daca in sistem nu se gaseste niciun font TTF cu diacritice pentru PDF
    return str(text).translate(_TABEL_TRANSLITERARE)


def _inregistreaza_fonturi_pdf():
    # Cauta si inregistreaza un font TTF cu diacritice; daca nu exista, revine la Helvetica
    if "ParcareFont" in pdfmetrics.getRegisteredFontNames():
        return "ParcareFont", "ParcareFontBold", True

    for cale_normal, cale_bold in _FONTURI_SISTEM_PDF:
        if os.path.exists(cale_normal):
            try:
                pdfmetrics.registerFont(TTFont("ParcareFont", cale_normal))
                if os.path.exists(cale_bold):
                    pdfmetrics.registerFont(TTFont("ParcareFontBold", cale_bold))
                    return "ParcareFont", "ParcareFontBold", True
                return "ParcareFont", "ParcareFont", True
            except Exception:
                continue

    return "Helvetica", "Helvetica-Bold", False


def _troncheaza_la_latime(text, font_obj, latime_max):
    # Scurteaza textul cu "..." daca depaseste latimea disponibila pe dalele hartii
    text_str = str(text)
    if latime_max <= 10:
        return ""
    if font_obj.measure(text_str) <= latime_max:
        return text_str
    sufix = "..."
    while text_str and font_obj.measure(text_str + sufix) > latime_max:
        text_str = text_str[:-1]
    return (text_str + sufix) if text_str else ""


def creeaza_aplicatie():
    # Construieste fereastra principala si toate componentele grafice ale aplicatiei
    root = tk.Tk()
    root.title(TITLU_APLICATIE)
    root.geometry("980x620")
    root.minsize(880, 520)

    # Referinte pentru ferestrele secundare, ca sa nu se deschida de doua ori simultan
    stare_harta = {
        "fereastra": None,
        "canvas": None,
        "lbl_ocupate": None,
        "lbl_libere": None,
        "lbl_avertisment": None,
        "fonturi": None,
    }
    stare_istoric = {"fereastra": None, "tabel": None, "lbl_total": None, "lbl_avertisment": None}
    stare_ajutor = {"fereastra": None}
    stare_despre = {"fereastra": None}

    def reda_sunet_avertizare():
        # Reda un sunet discret de avertizare pe Windows sau clopotelul standard pe alte sisteme
        if winsound is not None:
            try:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                return
            except RuntimeError:
                pass
        try:
            root.bell()
        except tk.TclError:
            pass

    def formateaza_numar_inmatriculare(nr):
        # Uniformizeaza numarul de inmatriculare in formatul "B 123 ABC"
        curat = date.normalizeaza_numar_inmatriculare(nr)
        potrivire = re.fullmatch(r"^([A-Z]{1,2})(\d{1,3})([A-Z]{1,3})$", curat)
        if not potrivire:
            return curat
        judet, cifre, litere = potrivire.groups()
        return f"{judet} {cifre} {litere}"

    def parseaza_numar_loc_pozitiv(valoare_loc):
        # Accepta doar cifre ASCII (optionale dupa prefixul "P"), respingand "+5", "5_0" sau "-5"
        raw_loc = str(valoare_loc).strip().upper()
        loc_text = re.sub(r"^P[ \t]*", "", raw_loc).strip()
        if re.fullmatch(r"[0-9]+", loc_text):
            loc_nr = int(loc_text)
            if loc_nr > 0:
                return raw_loc, loc_nr
        return raw_loc, None

    def normalizeaza_loc(valoare_loc):
        # Transforma "05" sau "P05" in forma canonica "P5" pentru consistenta intre tabel si harta
        raw_loc, loc_nr = parseaza_numar_loc_pozitiv(valoare_loc)
        return f"P{loc_nr}" if loc_nr is not None else raw_loc

    def parseaza_moment_intrare(data_intrare_str, ora_intrare_str):
        # Converteste data si ora intrarii in obiect datetime (accepta formatul cu si fara secunde)
        text_intrare = f"{str(data_intrare_str).strip()} {str(ora_intrare_str).strip()}"
        try:
            return datetime.strptime(text_intrare, FORMAT_COMPLET)
        except ValueError:
            return datetime.strptime(text_intrare, FORMAT_COMPLET_FARA_SEC)

    def calculeaza_detalii_plata(rand_id, moment_iesire=None):
        # Calculeaza durata stationarii si suma de plata pentru un rand din tabel
        nr, tip, _nume, _prenume, ora_intrare_str, data_intrare_str, _loc = tabel.item(rand_id)["values"]
        tip_afisat = str(tip).strip().capitalize()

        if moment_iesire is None:
            ora_iesire_dt = datetime.now().replace(microsecond=0)
        else:
            ora_iesire_dt = moment_iesire.replace(microsecond=0)

        ora_iesire_str = ora_iesire_dt.strftime(FORMAT_ORA)
        data_iesire_str = ora_iesire_dt.strftime(FORMAT_DATA)

        ora_intrare_dt = parseaza_moment_intrare(data_intrare_str, ora_intrare_str)
        secunde = max(0, (ora_iesire_dt - ora_intrare_dt).total_seconds())
        ore_taxate = max(1, math.ceil(secunde / 3600))
        tarif_ora = TARIFE_ORARE.get(tip_afisat.lower(), 5.0)
        suma_plata = ore_taxate * tarif_ora

        return (
            str(nr), tip_afisat, str(ora_intrare_str), str(data_intrare_str),
            ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
        )

    def colecteaza_masini_din_tabel():
        # Returneaza toate randurile curente din tabel sub forma de liste cu 7 elemente de tip string
        masini = []
        for rand_id in tabel.get_children():
            valori = tabel.item(rand_id)["values"]
            masini.append([str(v) for v in valori])
        return masini

    def gaseste_primul_loc_liber():
        # Cauta cel mai mic numar de loc liber intre 1 si CAPACITATE_MAXIMA
        if CAPACITATE_MAXIMA <= 0 or len(tabel.get_children()) >= CAPACITATE_MAXIMA:
            return None
        locuri_ocupate = set()
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                _raw_loc, loc_nr = parseaza_numar_loc_pozitiv(valori[6])
                if loc_nr is not None and 1 <= loc_nr <= CAPACITATE_MAXIMA:
                    locuri_ocupate.add(loc_nr)
        for loc in range(1, CAPACITATE_MAXIMA + 1):
            if loc not in locuri_ocupate:
                return loc
        return None

    def deseneaza_harta(_event=None):
        # Redeseneaza grila de locuri pe Canvas folosind fonturile pastrate in cache
        fereastra = stare_harta["fereastra"]
        canvas = stare_harta["canvas"]
        if fereastra is None or canvas is None or not fereastra.winfo_exists():
            return

        canvas.delete("all")
        latime_canvas = max(canvas.winfo_width(), 520)
        inaltime_canvas = max(canvas.winfo_height(), 360)

        # Aduna datele vehiculelor active indexate dupa numarul locului
        ocupate_pe_loc = {}
        probleme_locuri = []
        nr_ocupate_valide = 0

        for rand_id in tabel.get_children():
            valori = tabel.item(rand_id)["values"]
            if len(valori) < 7:
                continue
            nr_veh = str(valori[0])
            tip_veh = str(valori[1]).strip().capitalize()
            nume_veh = str(valori[2]).strip()
            raw_loc, loc_nr = parseaza_numar_loc_pozitiv(valori[6])
            if loc_nr is None:
                probleme_locuri.append(f"{nr_veh} (loc invalid: {raw_loc})")
                continue
            if loc_nr > CAPACITATE_MAXIMA:
                probleme_locuri.append(f"{nr_veh} (loc în afara intervalului: P{loc_nr})")
                continue
            if loc_nr in ocupate_pe_loc:
                probleme_locuri.append(f"loc duplicat P{loc_nr} ({nr_veh})")
                continue
            ocupate_pe_loc[loc_nr] = (nr_veh, tip_veh, nume_veh)
            nr_ocupate_valide += 1

        total_vehicule = len(tabel.get_children())
        libere = max(0, CAPACITATE_MAXIMA - nr_ocupate_valide)

        if stare_harta["lbl_ocupate"] is not None:
            stare_harta["lbl_ocupate"].config(text=f"Ocupate: {total_vehicule} / {CAPACITATE_MAXIMA}")
        if stare_harta["lbl_libere"] is not None:
            stare_harta["lbl_libere"].config(text=f"Libere: {libere}")
        if stare_harta["lbl_avertisment"] is not None:
            if probleme_locuri:
                stare_harta["lbl_avertisment"].config(
                    text="Atenție locuri: " + "; ".join(probleme_locuri[:3])
                    + ("..." if len(probleme_locuri) > 3 else "")
                )
            else:
                stare_harta["lbl_avertisment"].config(text="")

        if CAPACITATE_MAXIMA <= 0:
            canvas.create_text(
                latime_canvas / 2, inaltime_canvas / 2,
                text="Capacitatea parcării este setată la 0.", fill="#555555"
            )
            return

        # Calculeaza grila potrivita pentru numarul total de locuri
        coloane = min(5, CAPACITATE_MAXIMA) if CAPACITATE_MAXIMA >= 5 else CAPACITATE_MAXIMA
        randuri_grila = math.ceil(CAPACITATE_MAXIMA / coloane)
        margine = 18
        spatiu = 12

        latime_dala = max(78, (latime_canvas - 2 * margine - (coloane - 1) * spatiu) / coloane)
        inaltime_dala = max(64, (inaltime_canvas - 2 * margine - (randuri_grila - 1) * spatiu) / randuri_grila)

        # Creeaza o singura data obiectele tkfont.Font si doar le ajusteaza dimensiunea la redimensionare
        if stare_harta["fonturi"] is None:
            stare_harta["fonturi"] = {
                "titlu": tkfont.Font(family="Segoe UI", size=11, weight="bold"),
                "nr": tkfont.Font(family="Segoe UI", size=9, weight="bold"),
                "detaliu": tkfont.Font(family="Segoe UI", size=8),
            }
        font_titlu = stare_harta["fonturi"]["titlu"]
        font_nr = stare_harta["fonturi"]["nr"]
        font_detaliu = stare_harta["fonturi"]["detaliu"]

        dim_baza = 11 if latime_dala >= 130 else (10 if latime_dala >= 100 else 9)
        font_titlu.configure(size=dim_baza)
        font_nr.configure(size=max(8, dim_baza - 2))
        font_detaliu.configure(size=max(7, dim_baza - 3))

        latime_text_max = latime_dala - 12

        for idx in range(CAPACITATE_MAXIMA):
            loc_nr = idx + 1
            r = idx // coloane
            c = idx % coloane
            x1 = margine + c * (latime_dala + spatiu)
            y1 = margine + r * (inaltime_dala + spatiu)
            x2 = x1 + latime_dala
            y2 = y1 + inaltime_dala
            cx = (x1 + x2) / 2

            if loc_nr in ocupate_pe_loc:
                nr_veh, tip_veh, nume_veh = ocupate_pe_loc[loc_nr]
                canvas.create_rectangle(x1, y1, x2, y2, fill="#fdecea", outline="#c62828", width=2)
                canvas.create_text(cx, y1 + inaltime_dala * 0.22, text=f"P{loc_nr}", font=font_titlu, fill="#b71c1c")
                canvas.create_text(
                    cx, y1 + inaltime_dala * 0.48,
                    text=_troncheaza_la_latime(nr_veh, font_nr, latime_text_max),
                    font=font_nr, fill="#212121"
                )
                detaliu_jos = tip_veh if not nume_veh else f"{tip_veh} • {nume_veh}"
                canvas.create_text(
                    cx, y1 + inaltime_dala * 0.75,
                    text=_troncheaza_la_latime(detaliu_jos, font_detaliu, latime_text_max),
                    font=font_detaliu, fill="#555555"
                )
            else:
                canvas.create_rectangle(x1, y1, x2, y2, fill="#edf7ed", outline="#2e7d32", width=2)
                canvas.create_text(cx, y1 + inaltime_dala * 0.36, text=f"P{loc_nr}", font=font_titlu, fill="#1b5e20")
                canvas.create_text(cx, y1 + inaltime_dala * 0.66, text="LIBER", font=font_nr, fill="#2e7d32")

    def actualizeaza_statistici():
        # Actualizeaza etichetele de ocupare si incasari din fereastra principala si redeseneaza harta daca e deschisa
        ocupate = len(tabel.get_children())
        libere = max(0, CAPACITATE_MAXIMA - ocupate)
        culoare_locuri = "#c62828" if libere == 0 else "#1b5e20"
        lbl_locuri.config(
            text=f"Ocupate: {ocupate}/{CAPACITATE_MAXIMA}  |  Libere: {libere}",
            fg=culoare_locuri
        )
        try:
            total_incasari = date.calculeaza_incasari_totale()
            lbl_incasari.config(text=f"Încasări realizate: {total_incasari:.2f} lei")
        except OSError:
            lbl_incasari.config(text="Încasări realizate: eroare citire fișier")

        if stare_harta["fereastra"] is not None and stare_harta["fereastra"].winfo_exists():
            deseneaza_harta()

    def seteaza_status(mesaj):
        # Actualizeaza bara de stare din partea de jos a ferestrei principale
        lbl_status.config(text=mesaj)

    def reincarca_tabel_din_istoric_ui():
        # Reincarca randurile in fereastra de istoric daca este deschisa
        fereastra = stare_istoric["fereastra"]
        tbl_ist = stare_istoric["tabel"]
        if fereastra is None or tbl_ist is None or not fereastra.winfo_exists():
            return

        for item in tbl_ist.get_children():
            tbl_ist.delete(item)

        try:
            tranzactii = date.incarca_istoric_incasari()
        except OSError as e:
            stare_istoric["lbl_total"].config(text="Total: eroare citire fișier")
            stare_istoric["lbl_avertisment"].config(text=str(e))
            return

        total = 0.0
        invalide = 0
        for rand in tranzactii:
            suma = date.parseaza_suma_valida(rand[7])
            if suma is None:
                invalide += 1
            else:
                total += suma
            tbl_ist.insert("", tk.END, values=rand)

        stare_istoric["lbl_total"].config(
            text=f"Tranzacții: {len(tranzactii)}  |  Total încasat: {total:.2f} lei"
        )
        if invalide > 0:
            stare_istoric["lbl_avertisment"].config(
                text=f"Atenție: {invalide} rând(uri) din istoric au sume invalide și nu intră în total."
            )
        else:
            stare_istoric["lbl_avertisment"].config(text="")

    def incarca_date_initiale(arata_confirmare=False):
        # Goleste tabelul si incarca vehiculele active din fisierul CSV, semnaland eventualele anomalii
        for item in tabel.get_children():
            tabel.delete(item)

        try:
            masini = date.incarca_masini_active()
        except OSError as e:
            messagebox.showerror("Eroare fișier", f"Nu s-a putut citi fișierul de date:\n{e}")
            actualizeaza_statistici()
            return

        avertismente = []
        numere_vazute = set()
        locuri_vazute = set()

        for index_rand, masina in enumerate(masini, start=1):
            masina = [str(v) for v in masina]
            # Curata si uniformizeaza numarul, tipul vehiculului, numele, prenumele si locul
            masina[0] = formateaza_numar_inmatriculare(masina[0])
            masina[1] = str(masina[1]).strip().capitalize()

            nume_curat = str(masina[2]).strip()
            if nume_curat:
                nume_fmt = date.formateaza_nume(nume_curat)
                if nume_fmt is not None:
                    masina[2] = nume_fmt
                else:
                    masina[2] = re.sub(r"[ \t\-]+", "-", nume_curat).strip("-")
                    avertismente.append(
                        f"Rând {index_rand} ({masina[0]}): numele '{nume_curat}' depășește 2 cuvinte."
                    )

            prenume_curat = str(masina[3]).strip()
            if prenume_curat:
                prenume_fmt = date.formateaza_prenume(prenume_curat)
                if prenume_fmt is not None:
                    masina[3] = prenume_fmt
                else:
                    masina[3] = re.sub(r"[ \t\-]+", "-", prenume_curat).strip("-")
                    avertismente.append(
                        f"Rând {index_rand} ({masina[0]}): prenumele '{prenume_curat}' depășește 3 cuvinte."
                    )

            masina[4] = str(masina[4]).strip()
            masina[5] = str(masina[5]).strip()
            masina[6] = normalizeaza_loc(masina[6])

            # Verifica eventualele probleme din CSV pentru a le semnala imediat utilizatorului
            if masina[1].lower() not in TARIFE_ORARE:
                avertismente.append(
                    f"Rând {index_rand} ({masina[0]}): tip necunoscut '{masina[1]}' (se va aplica tariful implicit de 5.00 lei/oră)."
                )

            try:
                parseaza_moment_intrare(masina[5], masina[4])
            except ValueError:
                avertismente.append(
                    f"Rând {index_rand} ({masina[0]}): dată/oră invalidă ('{masina[5]} {masina[4]}')."
                )

            nr_norm = date.normalizeaza_numar_inmatriculare(masina[0])
            if nr_norm in numere_vazute:
                avertismente.append(f"Rând {index_rand}: număr duplicat '{masina[0]}'.")
            numere_vazute.add(nr_norm)

            raw_loc, loc_nr = parseaza_numar_loc_pozitiv(masina[6])
            if loc_nr is None:
                avertismente.append(f"Rând {index_rand} ({masina[0]}): loc invalid '{raw_loc}'.")
            elif loc_nr > CAPACITATE_MAXIMA:
                avertismente.append(
                    f"Rând {index_rand} ({masina[0]}): loc '{masina[6]}' în afara capacității 1–{CAPACITATE_MAXIMA}."
                )
            elif loc_nr in locuri_vazute:
                avertismente.append(f"Rând {index_rand} ({masina[0]}): loc duplicat '{masina[6]}'.")
            else:
                locuri_vazute.add(loc_nr)

            tabel.insert("", tk.END, values=masina)

        actualizeaza_statistici()
        reincarca_tabel_din_istoric_ui()
        seteaza_status(f"S-au încărcat {len(masini)} vehicul(e) active.")

        if avertismente:
            reda_sunet_avertizare()
            mesaj_lim = "\n".join(avertismente[:8])
            if len(avertismente) > 8:
                mesaj_lim += f"\n... și încă {len(avertismente) - 8} avertisment(e)."
            messagebox.showwarning(
                "Avertismente la încărcarea datelor",
                "Fișierul parcare_activa.csv conține câteva neconcordanțe:\n\n" + mesaj_lim
            )
        elif arata_confirmare:
            messagebox.showinfo("Reîncărcare", f"Datele au fost reîncărcate ({len(masini)} vehicule active).")

    def salveaza_manual():
        # Permite salvarea explicita a tabelului curent in fisierul CSV
        try:
            date.salveaza_masini_active(colecteaza_masini_din_tabel())
            seteaza_status("Datele active au fost salvate în parcare_activa.csv.")
            messagebox.showinfo("Salvare reușită", "Datele active au fost salvate în parcare_activa.csv.")
        except OSError as e:
            messagebox.showerror(
                "Eroare salvare",
                f"Nu s-a putut salva fișierul parcare_activa.csv.\nVerificați dacă este deschis în alt program.\n\nDetalii: {e}"
            )

    def reincarca_date():
        # Reincarca datele de pe disc dupa confirmarea utilizatorului
        if messagebox.askyesno("Reîncărcare date", "Doriți să reîncărcați datele din parcare_activa.csv?"):
            incarca_date_initiale(arata_confirmare=True)

    def intrare_masina(_event=None):
        # Valideaza datele din formular si inregistreaza un vehicul nou pe primul loc liber
        if len(tabel.get_children()) >= CAPACITATE_MAXIMA:
            reda_sunet_avertizare()
            messagebox.showwarning(
                "Parcare plină",
                f"Toate cele {CAPACITATE_MAXIMA} locuri sunt ocupate momentan!"
            )
            return

        nr_raw = entry_nr.get().strip()
        tip_raw = combo_tip.get().strip()
        nume_raw = entry_nume.get().strip()
        prenume_raw = entry_prenume.get().strip()

        if not nr_raw:
            reda_sunet_avertizare()
            messagebox.showwarning("Atenție", "Introduceți numărul de înmatriculare!")
            entry_nr.focus_set()
            return

        if not date.valideaza_numar_inmatriculare(nr_raw):
            reda_sunet_avertizare()
            messagebox.showwarning(
                "Atenție",
                "Număr de înmatriculare invalid!\nExemplu valid: B 123 ABC, B-123-ABC sau CJ 12 XYZ (fără 000)."
            )
            entry_nr.focus_set()
            return

        if tip_raw.lower() not in TARIFE_ORARE:
            reda_sunet_avertizare()
            messagebox.showwarning("Atenție", "Selectați un tip de vehicul valid din listă!")
            combo_tip.focus_set()
            return

        if not date.valideaza_nume_sau_prenume(nume_raw, max_cuvinte=2):
            reda_sunet_avertizare()
            messagebox.showwarning(
                "Atenție",
                "Introduceți un nume valid (1 până la 2 cuvinte, doar litere, fără cratime la capete)!\n"
                "Exemplu: Popescu sau Popescu-Ionescu (spațiile sau cratimele repetate devin o singură cratimă)."
            )
            entry_nume.focus_set()
            return

        if not date.valideaza_nume_sau_prenume(prenume_raw, max_cuvinte=3):
            reda_sunet_avertizare()
            messagebox.showwarning(
                "Atenție",
                "Introduceți un prenume valid (1 până la 3 cuvinte, doar litere, fără cratime la capete)!"
            )
            entry_prenume.focus_set()
            return

        nr_formatat = formateaza_numar_inmatriculare(nr_raw)
        nr_normalizat = date.normalizeaza_numar_inmatriculare(nr_formatat)
        tip_afisat = tip_raw.capitalize()
        nume = date.formateaza_nume(nume_raw)
        prenume = date.formateaza_prenume(prenume_raw)

        # Normalizare simetrica pentru compararea duplicatelor (inclusiv "Popescu --- Ionescu" vs "Popescu Ionescu")
        nume_comparare = date.normalizeaza_text_comparare(nume)
        prenume_comparare = date.normalizeaza_text_comparare(prenume)

        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            nr_ex_norm = date.normalizeaza_numar_inmatriculare(valori[0])
            if nr_ex_norm == nr_normalizat:
                nume_ex = date.normalizeaza_text_comparare(valori[2])
                prenume_ex = date.normalizeaza_text_comparare(valori[3])
                reda_sunet_avertizare()
                if nume_ex == nume_comparare and prenume_ex == prenume_comparare:
                    messagebox.showwarning(
                        "Vehicul duplicat",
                        f"Vehiculul {nr_formatat} (deținut de {nume} {prenume}) se află deja în parcare pe locul {valori[6]}!"
                    )
                else:
                    messagebox.showwarning(
                        "Vehicul duplicat",
                        f"Vehiculul cu numărul {nr_formatat} se află deja în parcare pe locul {valori[6]}!"
                    )
                entry_nr.focus_set()
                return

        loc_liber = gaseste_primul_loc_liber()
        if loc_liber is None:
            reda_sunet_avertizare()
            messagebox.showwarning("Parcare plină", "Nu s-a găsit niciun loc liber disponibil!")
            return

        acum = datetime.now().replace(microsecond=0)
        ora_intrare = acum.strftime(FORMAT_ORA)
        data_intrare = acum.strftime(FORMAT_DATA)
        loc_str = f"P{loc_liber}"

        rand_nou = [nr_formatat, tip_afisat, nume, prenume, ora_intrare, data_intrare, loc_str]
        masini_noi = colecteaza_masini_din_tabel() + [rand_nou]

        try:
            date.salveaza_masini_active(masini_noi)
        except OSError as e:
            messagebox.showerror(
                "Eroare salvare",
                f"Vehiculul nu a fost înregistrat deoarece fișierul nu a putut fi salvat:\n{e}"
            )
            return

        tabel.insert("", tk.END, values=rand_nou)
        entry_nr.delete(0, tk.END)
        entry_nume.delete(0, tk.END)
        entry_prenume.delete(0, tk.END)
        entry_nr.focus_set()
        actualizeaza_statistici()
        seteaza_status(f"Intrare înregistrată: {nr_formatat} ({nume} {prenume}) pe locul {loc_str}.")

    def iesire_masina(_event=None):
        # Calculeaza plata, cere confirmare, actualizeaza lista activa si adauga tranzactia in istoric
        selectie = tabel.selection()
        if not selectie:
            reda_sunet_avertizare()
            messagebox.showinfo("Selectare necesară", "Selectați un vehicul din tabel pentru a înregistra ieșirea.")
            return

        rand_id = selectie[0]
        valori = tabel.item(rand_id)["values"]
        moment_iesire = datetime.now().replace(microsecond=0)

        try:
            ora_intrare_dt = parseaza_moment_intrare(valori[5], valori[4])
            detalii = calculeaza_detalii_plata(rand_id, moment_iesire=moment_iesire)
        except ValueError:
            reda_sunet_avertizare()
            messagebox.showerror(
                "Dată/oră invalidă",
                f"Data sau ora de intrare pentru {valori[0]} ('{valori[5]} {valori[4]}') este invalidă.\n"
                "Corectați fișierul parcare_activa.csv și folosiți Fișier > Reîncarcă datele."
            )
            return

        nr, tip_afisat, ora_intrare_str, data_intrare_str, ora_iesire_str, data_iesire_str, ore_taxate, suma_plata = detalii
        avertisment_viitor = ""
        if ora_intrare_dt > moment_iesire:
            avertisment_viitor = "\n\nAtenție: ora de intrare este în viitor; se taxează minim 1 oră."

        confirmat = messagebox.askyesno(
            "Confirmare ieșire și plată",
            f"Vehicul: {nr} ({tip_afisat})\n"
            f"Loc: {valori[6]}\n"
            f"Intrare: {data_intrare_str} {ora_intrare_str}\n"
            f"Ieșire: {data_iesire_str} {ora_iesire_str}\n"
            f"Ore taxate: {ore_taxate}\n"
            f"Total de plată: {suma_plata:.2f} lei"
            f"{avertisment_viitor}\n\n"
            "Confirmați eliberarea locului?"
        )
        if not confirmat:
            return

        # Pastreaza o copie pentru restaurare in caz ca scrierea in istoric esueaza
        masini_inainte = colecteaza_masini_din_tabel()
        masini_dupa = [
            [str(v) for v in tabel.item(r_id)["values"]]
            for r_id in tabel.get_children()
            if r_id != rand_id
        ]

        try:
            date.salveaza_masini_active(masini_dupa)
        except OSError as e:
            messagebox.showerror(
                "Eroare salvare",
                f"Ieșirea nu a fost înregistrată deoarece parcare_activa.csv nu a putut fi actualizat:\n{e}"
            )
            return

        try:
            date.adauga_in_istoric(
                nr, tip_afisat, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
            )
        except (OSError, ValueError) as e:
            # Restaureaza lista activa daca salvarea in istoric a esuat
            try:
                date.salveaza_masini_active(masini_inainte)
                mesaj_rollback = "Lista activă a fost restaurată la starea anterioară."
            except OSError as e_rb:
                mesaj_rollback = f"Atenție: nici restaurarea parcare_activa.csv nu a reușit ({e_rb})."
            messagebox.showerror(
                "Eroare istoric",
                f"Nu s-a putut scrie tranzacția în istoric_incasari.csv:\n{e}\n\n{mesaj_rollback}"
            )
            return

        tabel.delete(rand_id)
        actualizeaza_statistici()
        reincarca_tabel_din_istoric_ui()
        seteaza_status(f"Ieșire finalizată: {nr} — {suma_plata:.2f} lei ({ore_taxate} h).")
        messagebox.showinfo(
            "Ieșire înregistrată",
            f"Vehiculul {nr} a părăsit parcarea.\n"
            f"Durată taxată: {ore_taxate} oră/ore\n"
            f"Suma încasată: {suma_plata:.2f} lei"
        )

    def deschide_harta():
        # Deschide o fereastra separata cu harta vizuala a locurilor (o singura instanta activa)
        if stare_harta["fereastra"] is not None and stare_harta["fereastra"].winfo_exists():
            stare_harta["fereastra"].deiconify()
            stare_harta["fereastra"].lift()
            stare_harta["fereastra"].focus_force()
            deseneaza_harta()
            return

        fer = tk.Toplevel(root)
        fer.title("Harta locurilor de parcare")
        fer.geometry("760x500")
        fer.minsize(560, 400)

        cadru_info = tk.Frame(fer, pady=8, padx=12)
        cadru_info.pack(fill=tk.X)

        lbl_ocupate = tk.Label(cadru_info, text="", font=("Segoe UI", 10, "bold"), fg="#b71c1c")
        lbl_ocupate.pack(side=tk.LEFT, padx=(0, 16))
        lbl_libere = tk.Label(cadru_info, text="", font=("Segoe UI", 10, "bold"), fg="#1b5e20")
        lbl_libere.pack(side=tk.LEFT)
        tk.Label(cadru_info, text="Verde = liber  |  Roșu = ocupat", font=("Segoe UI", 9), fg="#555555").pack(side=tk.RIGHT)

        lbl_avertisment = tk.Label(fer, text="", font=("Segoe UI", 9), fg="#e65100", padx=12, anchor="w")
        lbl_avertisment.pack(fill=tk.X)

        canvas = tk.Canvas(fer, bg="#fafafa", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        stare_harta["fereastra"] = fer
        stare_harta["canvas"] = canvas
        stare_harta["lbl_ocupate"] = lbl_ocupate
        stare_harta["lbl_libere"] = lbl_libere
        stare_harta["lbl_avertisment"] = lbl_avertisment

        def inchide_harta():
            stare_harta["fereastra"] = None
            stare_harta["canvas"] = None
            stare_harta["lbl_ocupate"] = None
            stare_harta["lbl_libere"] = None
            stare_harta["lbl_avertisment"] = None
            stare_harta["fonturi"] = None
            fer.destroy()

        fer.protocol("WM_DELETE_WINDOW", inchide_harta)
        canvas.bind("<Configure>", deseneaza_harta)
        fer.after(20, deseneaza_harta)

    def deschide_istoric():
        # Deschide fereastra cu istoricul tranzactiilor finalizate si optiunea de resetare
        if stare_istoric["fereastra"] is not None and stare_istoric["fereastra"].winfo_exists():
            stare_istoric["fereastra"].deiconify()
            stare_istoric["fereastra"].lift()
            stare_istoric["fereastra"].focus_force()
            reincarca_tabel_din_istoric_ui()
            return

        fer = tk.Toplevel(root)
        fer.title("Istoric încasări")
        fer.geometry("860x440")
        fer.minsize(700, 320)

        cadru_sus = tk.Frame(fer, padx=12, pady=8)
        cadru_sus.pack(fill=tk.X)
        lbl_total = tk.Label(cadru_sus, text="", font=("Segoe UI", 10, "bold"), fg="#1a237e")
        lbl_total.pack(side=tk.LEFT)

        def reseteaza_cu_confirmare():
            if not messagebox.askyesno(
                "Resetare istoric",
                "Sigur doriți să ștergeți toate tranzacțiile din istoric_incasari.csv?\nAceastă acțiune este ireversibilă."
            ):
                return
            try:
                date.reseteaza_istoric()
                reincarca_tabel_din_istoric_ui()
                actualizeaza_statistici()
                seteaza_status("Istoricul încasărilor a fost resetat.")
                messagebox.showinfo("Resetare finalizată", "Istoricul încasărilor a fost golit.")
            except OSError as e:
                messagebox.showerror("Eroare", f"Nu s-a putut reseta istoricul:\n{e}")

        tk.Button(cadru_sus, text="Resetează istoricul", command=reseteaza_cu_confirmare).pack(side=tk.RIGHT)

        lbl_avert = tk.Label(fer, text="", font=("Segoe UI", 9), fg="#e65100", padx=12, anchor="w")
        lbl_avert.pack(fill=tk.X)

        cadru_tbl = tk.Frame(fer, padx=10, pady=6)
        cadru_tbl.pack(fill=tk.BOTH, expand=True)

        coloane_ist = ("nr", "tip", "ora_in", "data_in", "ora_out", "data_out", "ore", "suma")
        tbl_ist = ttk.Treeview(cadru_tbl, columns=coloane_ist, show="headings")
        config_ist = [
            ("nr", "Nr. înmatriculare", 125),
            ("tip", "Tip vehicul", 100),
            ("ora_in", "Ora intrare", 85),
            ("data_in", "Data intrare", 95),
            ("ora_out", "Ora ieșire", 85),
            ("data_out", "Data ieșire", 95),
            ("ore", "Ore taxate", 80),
            ("suma", "Sumă (lei)", 95),
        ]
        for col, titlu, latime in config_ist:
            tbl_ist.heading(col, text=titlu)
            tbl_ist.column(col, width=latime, anchor=tk.CENTER)

        scroll_v = ttk.Scrollbar(cadru_tbl, orient=tk.VERTICAL, command=tbl_ist.yview)
        tbl_ist.configure(yscrollcommand=scroll_v.set)
        tbl_ist.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_v.pack(side=tk.RIGHT, fill=tk.Y)

        stare_istoric["fereastra"] = fer
        stare_istoric["tabel"] = tbl_ist
        stare_istoric["lbl_total"] = lbl_total
        stare_istoric["lbl_avertisment"] = lbl_avert

        def inchide_istoric():
            stare_istoric["fereastra"] = None
            stare_istoric["tabel"] = None
            stare_istoric["lbl_total"] = None
            stare_istoric["lbl_avertisment"] = None
            fer.destroy()

        fer.protocol("WM_DELETE_WINDOW", inchide_istoric)
        reincarca_tabel_din_istoric_ui()

    def salveaza_raport_pdf():
        # Genereaza un raport PDF A4 cu vehiculele active, istoricul incasarilor si sumarul financiar
        if not REPORTLAB_DISPONIBIL:
            messagebox.showerror(
                "Bibliotecă lipsă",
                "Exportul PDF necesită biblioteca 'reportlab'.\n"
                "Instalați-o din terminal cu comanda:\n\npip install reportlab"
            )
            return

        ora_raport_dt = datetime.now().replace(microsecond=0)
        nume_implicit = f"raport_parcare_{ora_raport_dt.strftime('%Y%m%d_%H%M%S')}.pdf"
        cale_pdf = filedialog.asksaveasfilename(
            title="Salvează raportul PDF",
            defaultextension=".pdf",
            initialfile=nume_implicit,
            filetypes=[("Fișiere PDF", "*.pdf")]
        )
        if not cale_pdf:
            return

        font_normal, font_bold, are_diacritice = _inregistreaza_fonturi_pdf()

        def curata_pdf(text):
            # Protejeaza textele pentru XML Paragraph si translitereaza doar daca lipsesc fonturile cu diacritice
            val = str(text)
            if not are_diacritice:
                val = _translitereaza_diacritice(val)
            return escape(val)

        stiluri = getSampleStyleSheet()
        stil_titlu = ParagraphStyle(
            "TitluPDF", parent=stiluri["Title"], fontName=font_bold, fontSize=16, spaceAfter=6
        )
        stil_subtitlu = ParagraphStyle(
            "SubtitluPDF", parent=stiluri["Heading2"], fontName=font_bold, fontSize=12, spaceBefore=10, spaceAfter=6
        )
        stil_text = ParagraphStyle(
            "TextPDF", parent=stiluri["Normal"], fontName=font_normal, fontSize=9.5, leading=13
        )
        stil_celula = ParagraphStyle(
            "CelulaPDF", parent=stiluri["Normal"], fontName=font_normal, fontSize=7.5, leading=9.5
        )
        stil_antet = ParagraphStyle(
            "AntetPDF", parent=stiluri["Normal"], fontName=font_bold, fontSize=7.5, leading=9.5, textColor=colors.white
        )

        elemente = [
            Paragraph(curata_pdf(TITLU_APLICATIE), stil_titlu),
            Paragraph(
                curata_pdf(f"Raport generat la: {ora_raport_dt.strftime(FORMAT_COMPLET)}"),
                stil_text
            ),
            Spacer(1, 10),
        ]

        # 1. Tabel vehicule active — acumuleaza de_incasat_active chiar in aceeasi bucla (aceeasi ora!)
        elemente.append(Paragraph(curata_pdf("1. Vehicule aflate în parcare"), stil_subtitlu))
        date_active = [[
            Paragraph(curata_pdf(titlu), stil_antet)
            for titlu in ["Nr. înmatr.", "Tip", "Nume", "Prenume", "Ora intrare", "Data intrare", "Loc", "Est. (lei)"]
        ]]
        de_incasat_active = 0.0
        randuri_active_invalide = 0
        randuri_active_viitor = 0

        for rand_id in tabel.get_children():
            valori = tabel.item(rand_id)["values"]
            nr, tip, nume, prenume, ora_in, data_in, loc = [str(v) for v in valori]
            try:
                ora_in_dt = parseaza_moment_intrare(data_in, ora_in)
                if ora_in_dt > ora_raport_dt:
                    randuri_active_viitor += 1
                detalii = calculeaza_detalii_plata(rand_id, moment_iesire=ora_raport_dt)
                suma_est = detalii[7]
                de_incasat_active += suma_est
                est_text = f"{suma_est:.2f}"
            except ValueError:
                randuri_active_invalide += 1
                est_text = "Dată invalidă"

            date_active.append([
                Paragraph(curata_pdf(nr), stil_celula),
                Paragraph(curata_pdf(tip), stil_celula),
                Paragraph(curata_pdf(nume), stil_celula),
                Paragraph(curata_pdf(prenume), stil_celula),
                Paragraph(curata_pdf(ora_in), stil_celula),
                Paragraph(curata_pdf(data_in), stil_celula),
                Paragraph(curata_pdf(loc), stil_celula),
                Paragraph(curata_pdf(est_text), stil_celula),
            ])

        if len(date_active) == 1:
            date_active.append([
                Paragraph(curata_pdf("Niciun vehicul activ."), stil_celula),
                "", "", "", "", "", "", ""
            ])

        # Total latimi: 68 + 56 + 88 + 88 + 52 + 58 + 30 + 70 = 510 pt (A4 util cu margini 40+40: 515.27 pt)
        tabel_pdf = Table(date_active, colWidths=[68, 56, 88, 88, 52, 58, 30, 70], repeatRows=1)
        stil_tabel_activ = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        if len(tabel.get_children()) == 0:
            stil_tabel_activ.append(("SPAN", (0, 1), (-1, 1)))
        tabel_pdf.setStyle(TableStyle(stil_tabel_activ))
        elemente.append(tabel_pdf)
        elemente.append(Spacer(1, 12))

        # 2. Tabel istoric incasari
        elemente.append(Paragraph(curata_pdf("2. Istoric încasări finalizate"), stil_subtitlu))
        try:
            tranzactii = date.incarca_istoric_incasari()
        except OSError as e:
            messagebox.showerror("Eroare istoric", f"Nu s-a putut citi istoricul pentru raportul PDF:\n{e}")
            return

        date_istoric = [[
            Paragraph(curata_pdf(titlu), stil_antet)
            for titlu in ["Nr. înmatr.", "Tip", "Ora in.", "Data in.", "Ora ieș.", "Data ieș.", "Ore", "Sumă (lei)"]
        ]]
        incasari_realizate = 0.0
        randuri_sume_invalide = 0

        for rand in tranzactii:
            suma_val = date.parseaza_suma_valida(rand[7])
            if suma_val is None:
                randuri_sume_invalide += 1
                suma_text = "Invalid"
            else:
                incasari_realizate += suma_val
                suma_text = f"{suma_val:.2f}"

            date_istoric.append([
                Paragraph(curata_pdf(rand[0]), stil_celula),
                Paragraph(curata_pdf(rand[1]), stil_celula),
                Paragraph(curata_pdf(rand[2]), stil_celula),
                Paragraph(curata_pdf(rand[3]), stil_celula),
                Paragraph(curata_pdf(rand[4]), stil_celula),
                Paragraph(curata_pdf(rand[5]), stil_celula),
                Paragraph(curata_pdf(rand[6]), stil_celula),
                Paragraph(curata_pdf(suma_text), stil_celula),
            ])

        if len(date_istoric) == 1:
            date_istoric.append([
                Paragraph(curata_pdf("Nu există tranzacții finalizate."), stil_celula),
                "", "", "", "", "", "", ""
            ])

        # Total latimi: 78 + 60 + 56 + 62 + 56 + 62 + 56 + 80 = 510 pt
        tabel_istoric = Table(date_istoric, colWidths=[78, 60, 56, 62, 56, 62, 56, 80], repeatRows=1)
        stil_tabel_ist = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        if len(tranzactii) == 0:
            stil_tabel_ist.append(("SPAN", (0, 1), (-1, 1)))
        tabel_istoric.setStyle(TableStyle(stil_tabel_ist))
        elemente.append(tabel_istoric)
        elemente.append(Spacer(1, 12))

        # 3. Sumar financiar si avertismente de integritate
        elemente.append(Paragraph(curata_pdf("3. Sumar financiar"), stil_subtitlu))
        ocupate = len(tabel.get_children())
        libere = max(0, CAPACITATE_MAXIMA - ocupate)
        elemente.append(Paragraph(curata_pdf(f"Locuri ocupate: {ocupate} / {CAPACITATE_MAXIMA}  |  Locuri libere: {libere}"), stil_text))
        elemente.append(Paragraph(curata_pdf(f"Încasări realizate (istoric): {incasari_realizate:.2f} lei"), stil_text))
        elemente.append(Paragraph(curata_pdf(f"De încasat estimat (vehicule active): {de_incasat_active:.2f} lei"), stil_text))
        elemente.append(Paragraph(curata_pdf(f"Total general estimat: {incasari_realizate + de_incasat_active:.2f} lei"), stil_text))

        if randuri_active_invalide > 0:
            elemente.append(Paragraph(
                curata_pdf(
                    f"Atenție: {randuri_active_invalide} vehicul(e) active au dată/oră invalidă și nu sunt incluse în estimare."
                ),
                stil_text
            ))
        if randuri_active_viitor > 0:
            elemente.append(Paragraph(
                curata_pdf(
                    f"Atenție: {randuri_active_viitor} vehicul(e) active au ora de intrare în viitor (taxare minimă 1 oră)."
                ),
                stil_text
            ))
        if randuri_sume_invalide > 0:
            elemente.append(Paragraph(
                curata_pdf(
                    f"Atenție: {randuri_sume_invalide} rând(uri) din istoric au sume invalide și au fost excluse din total."
                ),
                stil_text
            ))

        try:
            doc = SimpleDocTemplate(
                cale_pdf, pagesize=A4,
                leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40
            )
            doc.build(elemente)
        except PermissionError:
            messagebox.showerror(
                "Eroare scriere PDF",
                "Fișierul PDF nu a putut fi salvat deoarece este deschis în alt program.\nÎnchideți-l și încercați din nou."
            )
            return
        except Exception as e:
            messagebox.showerror("Eroare PDF", f"A apărut o eroare la generarea raportului PDF:\n{e}")
            return

        seteaza_status(f"Raport PDF salvat: {os.path.basename(cale_pdf)}")
        mesaj_succes = f"Raportul PDF a fost salvat cu succes la:\n{cale_pdf}"
        if not are_diacritice:
            mesaj_succes += "\n\nNotă: nu s-a găsit un font TTF cu diacritice în sistem; textele au fost salvate fără diacritice."
        messagebox.showinfo("Export PDF reușit", mesaj_succes)

    def deschide_manual_ajutor():
        # Deschide manualul de utilizare intr-o singura instanta Toplevel
        if stare_ajutor["fereastra"] is not None and stare_ajutor["fereastra"].winfo_exists():
            stare_ajutor["fereastra"].deiconify()
            stare_ajutor["fereastra"].lift()
            stare_ajutor["fereastra"].focus_force()
            return

        fer = tk.Toplevel(root)
        fer.title("Manual de utilizare")
        fer.geometry("620x460")
        fer.minsize(480, 340)

        text_ajutor = tk.Text(fer, wrap=tk.WORD, padx=14, pady=12, font=("Segoe UI", 10))
        scroll = ttk.Scrollbar(fer, orient=tk.VERTICAL, command=text_ajutor.yview)
        text_ajutor.configure(yscrollcommand=scroll.set)
        text_ajutor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        continut = (
            "MANUAL DE UTILIZARE — GESTIONAREA UNEI PARCĂRI\n\n"
            "1. Înregistrarea intrării unui vehicul:\n"
            "• Completați numărul de înmatriculare, tipul vehiculului, numele și prenumele.\n"
            "• Numărul respectă formatul județ (1–2 litere), 1–3 cifre (nu 000), 1–3 litere (ex. B 123 ABC, B-123-ABC).\n"
            "• Numele acceptă 1–2 cuvinte; prenumele acceptă 1–3 cuvinte (doar litere, fără cratime la capete).\n"
            "• Spațiile sau cratimele repetate dintre cuvinte sunt transformate automat într-o singură cratimă "
            "(ex. «Popescu Ionescu» sau «Popescu --- Ionescu» devin «Popescu-Ionescu»).\n"
            "• Sistemul alocă automat primul loc liber (P1–P20) și salvează datele în parcare_activa.csv.\n\n"
            "2. Înregistrarea ieșirii și calculul tarifului:\n"
            "• Selectați vehiculul din tabel și apăsați «Înregistrează ieșire» (sau tasta Delete).\n"
            "• Durata se rotunjește în sus la ore întregi (minim 1 oră).\n"
            "• Tarife orare: Autoturism — 5 lei/oră, Motocicletă — 3 lei/oră, Dubă — 8 lei/oră.\n"
            "• După confirmare, tranzacția se mută automat în istoric_incasari.csv.\n\n"
            "3. Harta locurilor și istoricul:\n"
            "• «Hartă parcare» afișează vizual locurile libere (verde) și ocupate (roșu).\n"
            "• «Istoric încasări» prezintă tranzacțiile finalizate și permite resetarea istoricului cu confirmare.\n\n"
            "4. Exportul raportului PDF:\n"
            "• Butonul «Raport PDF» generează un document A4 cu vehiculele active, istoricul și sumarul financiar.\n"
            "• Necesită biblioteca reportlab (pip install reportlab).\n\n"
            "5. Persistența datelor:\n"
            "• Fișierele CSV sunt salvate automat lângă fișierul date.py, astfel încât datele se păstrează la repornire.\n"
            "• Fișierele editate și salvate cu Excel (UTF-8 BOM, separator virgulă) sunt citite corect."
        )
        text_ajutor.insert("1.0", continut)
        text_ajutor.config(state=tk.DISABLED)

        stare_ajutor["fereastra"] = fer

        def inchide_ajutor():
            stare_ajutor["fereastra"] = None
            fer.destroy()

        fer.protocol("WM_DELETE_WINDOW", inchide_ajutor)

    def deschide_despre():
        # Deschide fereastra Despre aplicatie (o singura instanta Toplevel)
        if stare_despre["fereastra"] is not None and stare_despre["fereastra"].winfo_exists():
            stare_despre["fereastra"].deiconify()
            stare_despre["fereastra"].lift()
            stare_despre["fereastra"].focus_force()
            return

        fer = tk.Toplevel(root)
        fer.title("Despre aplicație")
        fer.geometry("400x220")
        fer.resizable(False, False)

        def inchide_despre():
            stare_despre["fereastra"] = None
            fer.destroy()

        tk.Label(fer, text=TITLU_APLICATIE, font=("Segoe UI", 13, "bold")).pack(pady=(20, 6))
        tk.Label(
            fer,
            text=(
                "Aplicație desktop în Python cu tkinter\n"
                "pentru gestionarea intrărilor, ieșirilor, tarifelor,\n"
                "hărții locurilor și rapoartelor PDF.\n\n"
                f"Capacitate configurată: {CAPACITATE_MAXIMA} locuri\n"
                "Module: main.py, date.py, interfata.py"
            ),
            font=("Segoe UI", 10),
            justify=tk.CENTER
        ).pack(pady=4)
        tk.Button(fer, text="Închide", width=12, command=inchide_despre).pack(pady=12)

        stare_despre["fereastra"] = fer
        fer.protocol("WM_DELETE_WINDOW", inchide_despre)

    # --- Bara de meniu ---
    bara_meniu = tk.Menu(root)
    meniu_fisier = tk.Menu(bara_meniu, tearoff=0)
    meniu_fisier.add_command(label="Salvează datele", command=salveaza_manual)
    meniu_fisier.add_command(label="Reîncarcă datele", command=reincarca_date)
    meniu_fisier.add_command(label="Exportă raport PDF...", command=salveaza_raport_pdf)
    meniu_fisier.add_separator()
    meniu_fisier.add_command(label="Ieșire", command=root.destroy)
    bara_meniu.add_cascade(label="Fișier", menu=meniu_fisier)

    meniu_viz = tk.Menu(bara_meniu, tearoff=0)
    meniu_viz.add_command(label="Hartă locuri parcare", command=deschide_harta)
    meniu_viz.add_command(label="Istoric încasări", command=deschide_istoric)
    bara_meniu.add_cascade(label="Vizualizare", menu=meniu_viz)

    meniu_ajutor = tk.Menu(bara_meniu, tearoff=0)
    meniu_ajutor.add_command(label="Manual de utilizare", command=deschide_manual_ajutor)
    meniu_ajutor.add_separator()
    meniu_ajutor.add_command(label="Despre", command=deschide_despre)
    bara_meniu.add_cascade(label="Ajutor", menu=meniu_ajutor)
    root.config(menu=bara_meniu)

    # --- Antet cu titlu si statistici live ---
    cadru_antet = tk.Frame(root, padx=14, pady=10, bg="#f0f4f8")
    cadru_antet.pack(fill=tk.X)
    tk.Label(cadru_antet, text=TITLU_APLICATIE, font=("Segoe UI", 15, "bold"), bg="#f0f4f8", fg="#1a237e").pack(side=tk.LEFT)
    lbl_incasari = tk.Label(cadru_antet, text="Încasări realizate: 0.00 lei", font=("Segoe UI", 10, "bold"), bg="#f0f4f8", fg="#2e7d32")
    lbl_incasari.pack(side=tk.RIGHT, padx=(16, 0))
    lbl_locuri = tk.Label(cadru_antet, text=f"Ocupate: 0/{CAPACITATE_MAXIMA}  |  Libere: {CAPACITATE_MAXIMA}", font=("Segoe UI", 10, "bold"), bg="#f0f4f8", fg="#1b5e20")
    lbl_locuri.pack(side=tk.RIGHT)

    # --- Formular intrare vehicul ---
    cadru_form = ttk.LabelFrame(root, text="Înregistrare intrare vehicul", padding=(12, 10))
    cadru_form.pack(fill=tk.X, padx=12, pady=(10, 8))

    tk.Label(cadru_form, text="Nr. înmatriculare:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
    entry_nr = ttk.Entry(cadru_form, width=18)
    entry_nr.grid(row=0, column=1, sticky="w", padx=(0, 14), pady=4)

    tk.Label(cadru_form, text="Tip vehicul:").grid(row=0, column=2, sticky="w", padx=(0, 6), pady=4)
    combo_tip = ttk.Combobox(
        cadru_form,
        values=[k.capitalize() for k in TARIFE_ORARE.keys()],
        state="readonly",
        width=15
    )
    combo_tip.current(0)
    combo_tip.grid(row=0, column=3, sticky="w", padx=(0, 14), pady=4)

    tk.Label(cadru_form, text="Nume:").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=4)
    entry_nume = ttk.Entry(cadru_form, width=22)
    entry_nume.grid(row=1, column=1, sticky="w", padx=(0, 14), pady=4)

    tk.Label(cadru_form, text="Prenume:").grid(row=1, column=2, sticky="w", padx=(0, 6), pady=4)
    entry_prenume = ttk.Entry(cadru_form, width=24)
    entry_prenume.grid(row=1, column=3, sticky="w", padx=(0, 14), pady=4)

    btn_intrare = ttk.Button(cadru_form, text="Înregistrează intrare", command=intrare_masina)
    btn_intrare.grid(row=0, column=4, rowspan=2, sticky="ns", padx=(8, 0), pady=4)

    for widget_entry in (entry_nr, entry_nume, entry_prenume):
        widget_entry.bind("<Return>", intrare_masina)

    # --- Tabel vehicule active (total latimi: 810 px) ---
    cadru_tabel = ttk.LabelFrame(root, text="Vehicule aflate în parcare", padding=8)
    cadru_tabel.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

    coloane = ("nr", "tip", "nume", "prenume", "ora", "data", "loc")
    tabel = ttk.Treeview(cadru_tabel, columns=coloane, show="headings", selectmode="browse")
    config_coloane = [
        ("nr", "Nr. înmatriculare", 140),
        ("tip", "Tip vehicul", 110),
        ("nume", "Nume", 130),
        ("prenume", "Prenume", 155),
        ("ora", "Ora intrare", 95),
        ("data", "Data intrare", 115),
        ("loc", "Loc", 65),
    ]
    for col, titlu, latime in config_coloane:
        tabel.heading(col, text=titlu)
        tabel.column(col, width=latime, minwidth=55, anchor=tk.CENTER)

    scroll_y = ttk.Scrollbar(cadru_tabel, orient=tk.VERTICAL, command=tabel.yview)
    scroll_x = ttk.Scrollbar(cadru_tabel, orient=tk.HORIZONTAL, command=tabel.xview)
    tabel.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    tabel.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")
    scroll_x.grid(row=1, column=0, sticky="ew")
    cadru_tabel.rowconfigure(0, weight=1)
    cadru_tabel.columnconfigure(0, weight=1)
    tabel.bind("<Delete>", iesire_masina)

    # --- Bara de actiuni ---
    cadru_butoane = tk.Frame(root, padx=12, pady=8)
    cadru_butoane.pack(fill=tk.X)

    ttk.Button(cadru_butoane, text="Înregistrează ieșire", command=iesire_masina).pack(side=tk.LEFT, padx=(0, 8))
    ttk.Button(cadru_butoane, text="Hartă parcare", command=deschide_harta).pack(side=tk.LEFT, padx=8)
    ttk.Button(cadru_butoane, text="Istoric încasări", command=deschide_istoric).pack(side=tk.LEFT, padx=8)
    ttk.Button(cadru_butoane, text="Raport PDF", command=salveaza_raport_pdf).pack(side=tk.LEFT, padx=8)
    ttk.Button(cadru_butoane, text="Ieșire", command=root.destroy).pack(side=tk.RIGHT)

    # --- Bara de stare ---
    lbl_status = tk.Label(root, text="Pregătit.", bd=1, relief=tk.SUNKEN, anchor="w", padx=10, pady=3)
    lbl_status.pack(fill=tk.X, side=tk.BOTTOM)

    incarca_date_initiale()
    entry_nr.focus_set()
    return root
