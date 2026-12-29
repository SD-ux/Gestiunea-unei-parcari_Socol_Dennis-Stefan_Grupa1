import csv  # Pentru prinderea erorilor de format la citirea fișierelor CSV
import math  # Pentru rotunjirea în sus la calculul orelor și al rândurilor de pe hartă
import os  # Pentru verificarea fonturilor cu diacritice din sistem
import re  # Pentru formatarea numerelor de înmatriculare și curățarea locurilor
from datetime import datetime  # Pentru ora și data curentă și calculul duratei
from xml.sax.saxutils import escape  # Protejează textele din celulele PDF împotriva caracterelor XML
import tkinter as tk  # Biblioteca principală pentru ferestre și elemente grafice
import tkinter.font as tkfont  # Pentru măsurarea reală a lățimii textului pe hartă
from tkinter import ttk, messagebox, filedialog  # Elemente moderne, popup-uri și ferestre de salvare
try:
    import winsound  # Pentru sunetul de avertizare pe Windows
except ImportError:
    winsound = None  # Dacă nu suntem pe Windows, folosim root.bell()
import date  # Conectăm modulul nostru date.py

# Titlu unic folosit în ferestre, raport PDF și documentație
TITLU_APLICATIE = "Gestionarea unei parcări"

# Setări generale ale parcării; capacitatea maximă și tarifele pot fi modificate aici
CAPACITATE_MAXIMA = 20
TARIFE_ORARE = {
    "autoturism": 5.0,
    "motocicleta": 3.0,
    "duba": 8.0,
    "camion": 10.0,
}
# Denumirile afisate cu diacritice corecte pentru fiecare tip cunoscut
ETICHETE_TIP = {
    "autoturism": "Autoturism",
    "motocicleta": "Motocicletă",
    "duba": "Dubă",
    "camion": "Camion"
}
# Formate standard pentru afisarea si parsarea orei si datei
FORMAT_ORA = "%H:%M:%S"
FORMAT_DATA = "%d-%m-%Y"
FORMAT_COMPLET = "%d-%m-%Y %H:%M:%S"
FORMAT_COMPLET_FARA_SEC = "%d-%m-%Y %H:%M"  # Păstrat pentru compatibilitate cu fișiere CSV mai vechi


def elimina_diacritice(text):
    # Transformă diacriticele în litere ASCII (pentru comparații și fallback font PDF Helvetica)
    return date.elimina_diacritice(text)


def cheie_tip_vehicul(tip):
    # Normalizează tipul vehiculului (ex. "Motocicletă" -> "motocicleta")
    return elimina_diacritice(tip).strip().lower()


def tip_vehicul_cunoscut(tip):
    # Verifică dacă tipul vehiculului există în dicționarul TARIFE_ORARE
    cheie = cheie_tip_vehicul(tip)
    return any(cheie_tip_vehicul(k) == cheie for k in TARIFE_ORARE)


def nume_tip_afisat(tip):
    # Returnează denumirea cu diacritice corecte pentru afișare în interfață, PDF și manual
    cheie = cheie_tip_vehicul(tip)
    return ETICHETE_TIP.get(cheie, str(tip).strip().capitalize())


def obtine_tarif_orar(tip):
    # Caută tariful ignorând diacriticele și majusculele; folosește primul tarif ca rezervă
    cheie = cheie_tip_vehicul(tip)
    for k, tarif in TARIFE_ORARE.items():
        if cheie_tip_vehicul(k) == cheie:
            return float(tarif)
    return float(next(iter(TARIFE_ORARE.values()), 5.0))


def creeaza_aplicatie():
    # Construiește fereastra principală a aplicației
    root = tk.Tk()
    root.title(TITLU_APLICATIE)
    root.geometry("980x620")
    root.minsize(880, 520)

    # Referințe către ferestrele secundare pentru a nu se deschide duplicat
    stare_harta = {
        "fereastra": None,
        "canvas": None,
        "lbl_ocupate": None,
        "lbl_libere": None,
        "lbl_avertisment": None,
        "fonturi_nume": {},  # Cache de fonturi Tkinter pentru a nu le recrea la redimensionare
        "after_redesenare": None,  # Handle pentru debounce la redimensionarea ferestrei
    }
    stare_ajutor = {"fereastra": None}
    stare_despre = {"fereastra": None}

    # Cache în memorie pentru totalul încasărilor (evită citirea CSV la fiecare 10 secunde)
    stare_incasari = {
        "total": 0.0,
        "sume_invalide": 0,
        "anomalii_coloane": [],
        "eroare": None,
    }

    # Stocheaza valorile originale ca siruri, indexate dupa id-ul randului din Treeview
    valori_randuri = {}

    # FUNCȚII INTERNE

    def obtine_valori_rand(rand_id):
        # Returneaza valorile originale ca siruri pentru a evita conversia automata din Treeview
        if rand_id in valori_randuri:
            return list(valori_randuri[rand_id])
        return [str(v) for v in tabel.item(rand_id)["values"]]

    def formateaza_numar_inmatriculare(nr):
        # Formatează strict doar numerele românești valide; păstrează intacte valorile invalide din CSV
        nr_curat = re.sub(r"\s+", " ", str(nr).strip().upper())
        if not date.valideaza_numar_inmatriculare(nr_curat):
            return nr_curat
        curat = date.normalizeaza_numar_inmatriculare(nr_curat)
        potrivire = re.fullmatch(r"^([A-Z]{1,2})([0-9]{1,3})([A-Z]{1,3})$", curat)
        if not potrivire:
            return nr_curat
        judet, cifre, litere = potrivire.groups()
        return f"{judet} {cifre} {litere}"

    def extrage_numar_loc(valoare_loc):
        # Extrage textul numeric al locului și elimină doar prefixul P de la început
        raw_loc = str(valoare_loc).strip().upper()
        return raw_loc, re.sub(r"^P\s*", "", raw_loc).strip()

    def parseaza_numar_loc(valoare_loc):
        # Acceptă strict întregi ASCII (cu semn minus opțional), respingând P+5, P1_0, P², P٥ etc.
        raw_loc, loc_text = extrage_numar_loc(valoare_loc)
        if re.fullmatch(r"-?[0-9]+", loc_text):
            return raw_loc, loc_text, int(loc_text)
        return raw_loc, loc_text, None

    def parseaza_data_ora_intrare(ora_str, data_str):
        # Parsează data și ora intrării (cu secunde sau formatul vechi fără secunde)
        text_intrare = f"{str(data_str).strip()} {str(ora_str).strip()}"
        try:
            return datetime.strptime(text_intrare, FORMAT_COMPLET)
        except ValueError:
            return datetime.strptime(text_intrare, FORMAT_COMPLET_FARA_SEC)

    def calculeaza_detalii_plata(rand_id, acum=None):
        # Calculează durata de staționare și suma de plată pentru rândul selectat
        valori = obtine_valori_rand(rand_id)
        if len(valori) < 7:
            raise ValueError("Rând invalid în tabel!")
        nr, tip, _nume, _prenume, ora_intrare_str, data_intrare_str, _loc = valori[:7]
        tip_afisat = nume_tip_afisat(tip)

        ora_iesire_dt = (acum if acum is not None else datetime.now()).replace(microsecond=0)
        ora_iesire_str = ora_iesire_dt.strftime(FORMAT_ORA)
        data_iesire_str = ora_iesire_dt.strftime(FORMAT_DATA)

        ora_intrare_dt = parseaza_data_ora_intrare(ora_intrare_str, data_intrare_str)

        # Evita durate negative daca data de intrare este in viitor
        secunde = max(0, (ora_iesire_dt - ora_intrare_dt).total_seconds())
        ore_taxate = max(1, math.ceil(secunde / 3600))  # Rotunjire în sus la oră întreagă, minim o oră
        tarif_ora = obtine_tarif_orar(tip)
        suma_plata = ore_taxate * tarif_ora

        return (
            str(nr), tip_afisat, str(ora_intrare_str), str(data_intrare_str),
            ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
        )

    def gaseste_primul_loc_liber():
        # Returnează cel mai mic număr de loc liber din intervalul disponibil
        if CAPACITATE_MAXIMA <= 0 or len(tabel.get_children()) >= CAPACITATE_MAXIMA:
            return None

        # Colecteaza doar numerele de loc valide si pozitive deja ocupate
        locuri_ocupate = set()
        for rand in tabel.get_children():
            valori = obtine_valori_rand(rand)
            if len(valori) >= 7:
                _raw_loc, _loc_text, loc_numar = parseaza_numar_loc(valori[6])
                if loc_numar is not None and loc_numar > 0:
                    locuri_ocupate.add(loc_numar)

        # Cauta primul numar liber intre 1 si CAPACITATE_MAXIMA
        for loc in range(1, CAPACITATE_MAXIMA + 1):
            if loc not in locuri_ocupate:
                return loc
        return None

    def calculeaza_statistici_active(acum=None):
        # Adună suma curentă și numără rândurile active cu dată invalidă, din viitor sau tip necunoscut
        total_activ = 0.0
        nr_date_invalide = 0
        nr_date_viitor = 0
        nr_tip_necunoscut = 0
        referinta = (acum if acum is not None else datetime.now()).replace(microsecond=0)
        for rand in tabel.get_children():
            valori = obtine_valori_rand(rand)
            if len(valori) >= 2 and not tip_vehicul_cunoscut(valori[1]):
                nr_tip_necunoscut += 1
            try:
                detalii = calculeaza_detalii_plata(rand, acum=referinta)
                total_activ += detalii[7]
                # Semnaleaza vehiculele cu data de intrare in viitor (taxate cu minim o ora)
                if parseaza_data_ora_intrare(detalii[2], detalii[3]) > referinta:
                    nr_date_viitor += 1
            except ValueError:
                nr_date_invalide += 1
        return total_activ, nr_date_invalide, nr_date_viitor, nr_tip_necunoscut

    def calculeaza_suma_masini_active(acum=None):
        # Returnează doar suma curentă pentru vehiculele aflate în parcare
        total_activ, _inv, _viitor, _tip_nec = calculeaza_statistici_active(acum=acum)
        return total_activ

    def reincarca_incasari_din_disc():
        # Recitește istoricul de pe disc doar când datele se schimbă (pornire, Actualizează, ieșire, resetare)
        try:
            total, sume_invalide, anomalii_coloane = date.calculeaza_incasari_totale(
                returneaza_anomalii=True
            )
            stare_incasari["total"] = total
            stare_incasari["sume_invalide"] = sume_invalide
            stare_incasari["anomalii_coloane"] = anomalii_coloane
            stare_incasari["eroare"] = None
        except (PermissionError, OSError, csv.Error, UnicodeDecodeError) as e:
            stare_incasari["eroare"] = e

    def actualizeaza_statistici():
        # Actualizează etichetele de status din partea de jos folosind cache-ul pentru încasări
        ocupate = len(tabel.get_children())
        libere = max(0, CAPACITATE_MAXIMA - ocupate)

        # Afiseaza totalul incasarilor sau o avertizare in functie de starea citirii CSV
        if stare_incasari["eroare"] is not None:
            lbl_incasari_totale.config(
                text="Încasări totale: eroare CSV",
                fg="#c0392b"
            )
        else:
            nr_anomalii = stare_incasari["sume_invalide"] + len(stare_incasari["anomalii_coloane"])
            if nr_anomalii > 0:
                eticheta_err = "eroare CSV" if nr_anomalii == 1 else "erori CSV"
                lbl_incasari_totale.config(
                    text=f"Încasări totale: {stare_incasari['total']:.2f} lei ({nr_anomalii} {eticheta_err})",
                    fg="#b9770e"
                )
            else:
                lbl_incasari_totale.config(
                    text=f"Încasări totale: {stare_incasari['total']:.2f} lei",
                    fg="darkgreen"
                )

        de_incasat_active, nr_date_invalide, _nr_viitor, _nr_tip_nec = calculeaza_statistici_active()

        # Evidentiaza cu rosu daca numarul de vehicule depaseste capacitatea configurata
        culoare_ocupate = "#c0392b" if ocupate > CAPACITATE_MAXIMA else "black"
        lbl_ocupate_val.config(text=f"Locuri ocupate: {ocupate} / {CAPACITATE_MAXIMA}", fg=culoare_ocupate)
        lbl_libere_val.config(text=f"Locuri libere: {libere}")
        if nr_date_invalide > 0:
            eticheta_inv = "dată invalidă" if nr_date_invalide == 1 else "date invalide"
            lbl_de_incasat.config(
                text=f"Parcare activă: {de_incasat_active:.2f} lei ({nr_date_invalide} {eticheta_inv})"
            )
        else:
            lbl_de_incasat.config(text=f"Parcare activă: {de_incasat_active:.2f} lei")

    def actualizare_automata():
        # Recalculează sumele vehiculelor active la fiecare 10 secunde fără a citi discul
        actualizeaza_statistici()
        root.after(10000, actualizare_automata)

    def salveaza_raport_pdf():
        # Salvează în fișier PDF situația curentă și istoricul (cu opțiune de resetare sau raport informativ)
        try:
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_CENTER
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.pdfgen import canvas as pdf_canvas
            from reportlab.platypus import (
                SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
                KeepTogether, CondPageBreak
            )
        except ImportError:
            messagebox.showerror(
                "Bibliotecă lipsă",
                "Pentru a salva în PDF, instalați reportlab:\npip install reportlab"
            )
            return

        # Citește istoricul înainte de salvare ca să nu genereze un raport gol la eroare CSV
        try:
            snapshot_pre = date.citeste_snapshot_istoric()
            tranzactii, anomalii_coloane = date.parseaza_istoric_din_snapshot(
                snapshot_pre, returneaza_anomalii=True
            )
        except (PermissionError, OSError, csv.Error, UnicodeDecodeError) as e:
            messagebox.showerror(
                "Eroare la citire",
                f"Nu se poate citi fișierul istoric_incasari.csv:\n{e}\n"
                "Verificați dacă fișierul este deschis în altă aplicație sau salvat într-un format diferit de UTF-8."
            )
            return

        # Numara cate tranzactii din istoric au suma invalida inainte de dialoguri
        nr_sume_invalide_pre = 0
        for tr in tranzactii:
            try:
                date.parseaza_suma_valida(tr[7])
            except ValueError:
                nr_sume_invalide_pre += 1

        # Deschide fereastra de alegere a numelui si locatiei fisierului PDF
        acum = datetime.now()
        cale_fisier = filedialog.asksaveasfilename(
            title="Salvează raportul",
            defaultextension=".pdf",
            filetypes=[("Fișiere PDF", "*.pdf"), ("Toate fișierele", "*.*")],
            initialfile=f"raport_parcare_{acum.strftime('%d-%m-%Y_%H-%M')}.pdf"
        )
        if not cale_fisier:
            return

        # Construieste mesajul de confirmare pentru resetare sau pastrarea istoricului
        mesaj_reset = (
            "Doriți să resetați istoricul încasărilor la 0.00 lei după salvarea raportului?\n\n"
            "• Da — salvează raportul și resetează încasările\n"
            "• Nu — salvează un raport informativ (păstrează istoricul)\n"
            "• Anulează — oprește salvarea\n\n"
            "Vehiculele active rămân neschimbate în ambele cazuri."
        )
        if nr_sume_invalide_pre > 0 or anomalii_coloane:
            detalii_defecte = []
            if anomalii_coloane:
                detalii_defecte.append(f"{len(anomalii_coloane)} rând(uri) cu număr invalid de coloane")
            if nr_sume_invalide_pre > 0:
                detalii_defecte.append(f"{nr_sume_invalide_pre} rând(uri) cu sumă invalidă")
            mesaj_reset += (
                "\n\nAtenție: istoricul conține "
                + " și ".join(detalii_defecte)
                + ". Dacă alegeți „Da”, aceste rânduri vor fi șterse definitiv."
            )

        optiune_reset = messagebox.askyesnocancel("Salvare raport PDF", mesaj_reset)
        if optiune_reset is None:
            return
        reseteaza_dupa_salvare = bool(optiune_reset)

        # Reciteste istoricul dupa inchiderea dialogurilor pentru a detecta modificari externe
        try:
            snapshot_pdf = date.citeste_snapshot_istoric()
            if snapshot_pdf != snapshot_pre:
                tranzactii, anomalii_coloane = date.parseaza_istoric_din_snapshot(
                    snapshot_pdf, returneaza_anomalii=True
                )
        except (PermissionError, OSError, csv.Error, UnicodeDecodeError) as e:
            messagebox.showerror(
                "Eroare la citire",
                f"Nu se poate reciti fișierul istoric_incasari.csv:\n{e}\n"
                "Verificați dacă fișierul este deschis în altă aplicație sau salvat într-un format diferit de UTF-8."
            )
            return

        # Daca istoricul s-a schimbat extern si s-a cerut resetare, cere o noua confirmare
        if reseteaza_dupa_salvare and snapshot_pdf != snapshot_pre:
            nr_sume_invalide_nou = 0
            for tr in tranzactii:
                try:
                    date.parseaza_suma_valida(tr[7])
                except ValueError:
                    nr_sume_invalide_nou += 1
            mesaj_modificat = (
                "Fișierul istoric_incasari.csv a fost modificat extern în timp ce dialogurile erau deschise.\n"
                f"Raportul actualizat conține acum {len(tranzactii)} tranzacții.\n\n"
                "• Da — salvează raportul actualizat și resetează întreg istoricul curent\n"
                "• Nu — salvează raportul actualizat fără resetare\n"
                "• Anulează — oprește salvarea"
            )
            if nr_sume_invalide_nou > 0 or anomalii_coloane:
                detalii_defecte_noi = []
                if anomalii_coloane:
                    detalii_defecte_noi.append(f"{len(anomalii_coloane)} rând(uri) cu număr invalid de coloane")
                if nr_sume_invalide_nou > 0:
                    detalii_defecte_noi.append(f"{nr_sume_invalide_nou} rând(uri) cu sumă invalidă")
                mesaj_modificat += (
                    "\n\nAtenție: istoricul actualizat conține "
                    + " și ".join(detalii_defecte_noi)
                    + ". Dacă alegeți „Da”, aceste rânduri vor fi șterse definitiv."
                )
            optiune_actualizata = messagebox.askyesnocancel("Istoric modificat extern", mesaj_modificat)
            if optiune_actualizata is None:
                return
            reseteaza_dupa_salvare = bool(optiune_actualizata)
            # Verifica daca fisierul a fost modificat din nou cat timp a fost deschis dialogul
            try:
                snapshot_verif = date.citeste_snapshot_istoric()
            except (PermissionError, OSError) as e:
                messagebox.showerror(
                    "Eroare la citire",
                    f"Nu se poate reciti fișierul istoric_incasari.csv:\n{e}"
                )
                return
            if snapshot_verif != snapshot_pdf:
                messagebox.showwarning(
                    "Istoric modificat extern",
                    "Fișierul istoric_incasari.csv a fost modificat din nou în timpul confirmării.\n"
                    "Salvarea a fost oprită; încercați din nou."
                )
                return

        # Recapturăm momentul exact după închiderea dialogurilor ca antetul și sumele să coincidă
        acum = datetime.now()
        acum_referinta = acum.replace(microsecond=0)

        # Căutăm un font din sistem cu diacritice, altfel folosim Helvetica cu fallback ASCII
        font_normal = "Helvetica"
        font_bold = "Helvetica-Bold"
        fonturi_inregistrate = pdfmetrics.getRegisteredFontNames()
        if "FontRO" in fonturi_inregistrate and "FontRO-Bold" in fonturi_inregistrate:
            font_normal = "FontRO"
            font_bold = "FontRO-Bold"
        else:
            # Cauta perechi de fonturi TrueType disponibile pe Windows, Linux sau macOS
            variante_fonturi = [
                (
                    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf"),
                    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf"),
                ),
                (
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                ),
                (
                    "/System/Library/Fonts/Supplemental/Arial.ttf",
                    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                ),
                (
                    "/Library/Fonts/Arial.ttf",
                    "/Library/Fonts/Arial Bold.ttf",
                ),
            ]
            for cale_normal, cale_bold in variante_fonturi:
                if os.path.exists(cale_normal) and os.path.exists(cale_bold):
                    try:
                        pdfmetrics.registerFont(TTFont("FontRO", cale_normal))
                        pdfmetrics.registerFont(TTFont("FontRO-Bold", cale_bold))
                        pdfmetrics.registerFontFamily(
                            "FontRO",
                            normal="FontRO",
                            bold="FontRO-Bold",
                            italic="FontRO",
                            boldItalic="FontRO-Bold"
                        )
                        font_normal = "FontRO"
                        font_bold = "FontRO-Bold"
                        break
                    except Exception:
                        continue

        are_diacritice = (font_normal == "FontRO")

        def text_pdf(text):
            # Pastreaza diacriticele daca fontul le suporta, altfel le elimina
            return str(text) if are_diacritice else elimina_diacritice(text)

        def linie_sumar(eticheta, valoare):
            # Creeaza un rand cu eticheta boldata si valoare escapata XML pentru tabelul de sumar
            return [
                Paragraph(
                    f"<b>{escape(text_pdf(eticheta))}</b> {escape(text_pdf(valoare))}",
                    stil_normal
                )
            ]

        # Configureaza documentul PDF pe format A4 cu margini fixe
        doc = SimpleDocTemplate(
            cale_fisier, pagesize=A4,
            leftMargin=40, rightMargin=40, topMargin=50, bottomMargin=50
        )

        class NumberedCanvas(pdf_canvas.Canvas):
            # Reține paginile înainte de salvare ca să poată scrie totalul real (Pagina X din Y)
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._saved_page_states = []

            def showPage(self):
                self._saved_page_states.append(dict(self.__dict__))
                self._startPage()

            def save(self):
                total_pagini = len(self._saved_page_states)
                for stare in self._saved_page_states:
                    self.__dict__.update(stare)
                    self._deseneaza_antet_subsol(total_pagini)
                    super().showPage()
                super().save()

            def _deseneaza_antet_subsol(self, total_pagini):
                latime_pag, inaltime_pag = A4
                self.saveState()

                # Antet discret doar pe paginile de continuare (pagina 2, 3, 4+)
                if self._pageNumber > 1:
                    self.setStrokeColor(colors.lightgrey)
                    self.setLineWidth(0.5)
                    self.line(40, inaltime_pag - 34, latime_pag - 40, inaltime_pag - 34)
                    self.setFont(font_normal, 8)
                    self.setFillColor(colors.grey)
                    self.drawString(40, inaltime_pag - 28, text_pdf(f"Raport {TITLU_APLICATIE}"))
                    self.drawRightString(
                        latime_pag - 40,
                        inaltime_pag - 28,
                        text_pdf(f"Generat: {acum.strftime('%d-%m-%Y %H:%M')}")
                    )

                # Subsol discret cu numerotarea paginilor
                self.setStrokeColor(colors.lightgrey)
                self.setLineWidth(0.5)
                self.line(40, 34, latime_pag - 40, 34)
                self.setFont(font_normal, 8)
                self.setFillColor(colors.grey)
                self.drawString(40, 22, text_pdf(TITLU_APLICATIE))
                self.drawRightString(
                    latime_pag - 40,
                    22,
                    text_pdf(f"Pagina {self._pageNumber} din {total_pagini}")
                )

                self.restoreState()

        # Defineste stilurile de text pentru titlu, sectiuni si celulele tabelelor
        stiluri = getSampleStyleSheet()
        stil_titlu = ParagraphStyle("TitluRO", parent=stiluri["Title"], fontName=font_bold)
        stil_sectiune = ParagraphStyle(
            "SectiuneRO", parent=stiluri["Normal"], fontName=font_bold, fontSize=10, spaceAfter=6
        )
        stil_normal = ParagraphStyle("NormalRO", parent=stiluri["Normal"], fontName=font_normal)
        stil_antet = ParagraphStyle(
            "AntetTabelRO", parent=stiluri["Normal"], fontName=font_bold,
            fontSize=7.5, leading=9, alignment=TA_CENTER, textColor=colors.white
        )
        stil_celula = ParagraphStyle(
            "CelulaTabelRO", parent=stiluri["Normal"], fontName=font_normal,
            fontSize=7.5, leading=9, alignment=TA_CENTER
        )

        # Returneaza celule Paragraph cu text escapat XML
        def celula_antet(text):
            return Paragraph(escape(text_pdf(text)), stil_antet)

        def celula_text(text):
            return Paragraph(escape(text_pdf(text)), stil_celula)

        elemente = []
        elemente.append(Paragraph(escape(text_pdf(f"Raport {TITLU_APLICATIE}")), stil_titlu))
        elemente.append(Spacer(1, 10))

        # 1. Chenar pentru data, ora și tipul raportului (total 510 pt)
        eticheta_tip_raport = (
            "Tip: Închidere / resetare încasări"
            if reseteaza_dupa_salvare
            else "Tip: Raport informativ (istoric păstrat)"
        )
        tabel_meta = Table(
            [[
                text_pdf(f"Data generării: {acum.strftime('%d-%m-%Y')}"),
                text_pdf(f"Ora generării: {acum.strftime('%H:%M')}"),
                text_pdf(eticheta_tip_raport),
            ]],
            colWidths=[155, 125, 230]
        )
        tabel_meta.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.75, colors.grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("FONTNAME", (0, 0), (-1, -1), font_bold),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elemente.append(tabel_meta)
        elemente.append(Spacer(1, 14))

        # 2. Tabelul principal cu vehiculele active
        elemente.append(CondPageBreak(90))
        elemente.append(Paragraph(escape(text_pdf("Vehicule active în parcare")), stil_sectiune))
        date_tabel = [[
            celula_antet("Nr. înmatriculare"),
            celula_antet("Tip vehicul"),
            celula_antet("Nume"),
            celula_antet("Prenume"),
            celula_antet("Oră intrare"),
            celula_antet("Dată intrare"),
            celula_antet("Loc"),
            celula_antet("Sumă"),
        ]]

        randuri_active = tabel.get_children()
        de_incasat_active = 0.0
        randuri_data_invalida = 0
        randuri_data_viitor = 0
        randuri_tip_necunoscut = 0

        # Calculeaza sumele curente si marcheaza anomaliile pentru fiecare vehicul activ
        for rand in randuri_active:
            valori = obtine_valori_rand(rand)
            if len(valori) >= 7:
                nr, tip, nume, prenume, ora_in, data_in, loc = valori[:7]
                if tip_vehicul_cunoscut(tip):
                    tip_pdf = nume_tip_afisat(tip)
                else:
                    randuri_tip_necunoscut += 1
                    tip_pdf = f"{nume_tip_afisat(tip)} (implicit)"
                try:
                    detalii = calculeaza_detalii_plata(rand, acum=acum_referinta)
                    de_incasat_active += detalii[7]
                    if parseaza_data_ora_intrare(ora_in, data_in) > acum_referinta:
                        randuri_data_viitor += 1
                        suma_curenta = f"{detalii[7]:.2f} lei (viitor)"
                    else:
                        suma_curenta = f"{detalii[7]:.2f} lei"
                except ValueError:
                    randuri_data_invalida += 1
                    suma_curenta = "0.00 lei (invalid)"
                date_tabel.append([
                    celula_text(nr),
                    celula_text(tip_pdf),
                    celula_text(nume),
                    celula_text(prenume),
                    celula_text(ora_in),
                    celula_text(data_in),
                    celula_text(loc),
                    celula_text(suma_curenta),
                ])

        if not randuri_active:
            date_tabel.append([celula_text("Nu există vehicule active în parcare."), "", "", "", "", "", "", ""])

        tabel_pdf = Table(date_tabel, colWidths=[82, 56, 79, 77, 56, 60, 30, 70], repeatRows=1)
        stil_tabel = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2980b9")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.75, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f4")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        # Uneste celulele pe un singur rand daca nu exista vehicule active
        if not randuri_active:
            stil_tabel.append(("SPAN", (0, 1), (-1, 1)))
        tabel_pdf.setStyle(TableStyle(stil_tabel))
        elemente.append(tabel_pdf)
        elemente.append(Spacer(1, 16))

        # 3. Tabelul cu tranzacțiile finalizate din istoricul încasărilor
        elemente.append(CondPageBreak(90))
        elemente.append(Paragraph(escape(text_pdf("Istoric tranzacții finalizate (încasări)")), stil_sectiune))
        date_istoric = [[
            celula_antet("Nr. înmatriculare"),
            celula_antet("Tip vehicul"),
            celula_antet("Oră intrare"),
            celula_antet("Dată intrare"),
            celula_antet("Oră ieșire"),
            celula_antet("Dată ieșire"),
            celula_antet("Ore taxate"),
            celula_antet("Sumă"),
        ]]

        incasari_totale = 0.0
        randuri_sume_invalide = 0
        # Parcurge tranzactiile finalizate si aduna doar sumele valide
        for tr in tranzactii:
            nr_t, tip_t, ora_in_t, data_in_t, ora_out_t, data_out_t, ore_t, suma_t = tr
            try:
                suma_val = date.parseaza_suma_valida(suma_t)
                incasari_totale += suma_val
                suma_fmt = f"{suma_val:.2f} lei"
            except ValueError:
                randuri_sume_invalide += 1
                suma_fmt = f"{suma_t} (invalid)"
            date_istoric.append([
                celula_text(nr_t),
                celula_text(nume_tip_afisat(tip_t)),
                celula_text(ora_in_t),
                celula_text(data_in_t),
                celula_text(ora_out_t),
                celula_text(data_out_t),
                celula_text(ore_t),
                celula_text(suma_fmt),
            ])

        if not tranzactii:
            date_istoric.append([celula_text("Nu există tranzacții finalizate în istoric."), "", "", "", "", "", "", ""])

        tabel_istoric = Table(date_istoric, colWidths=[82, 58, 56, 62, 56, 62, 56, 78], repeatRows=1)
        stil_istoric = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e8449")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.75, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f4")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        # Uneste celulele pe un singur rand daca istoricul este gol
        if not tranzactii:
            stil_istoric.append(("SPAN", (0, 1), (-1, 1)))
        tabel_istoric.setStyle(TableStyle(stil_istoric))
        elemente.append(tabel_istoric)
        elemente.append(Spacer(1, 16))

        # 4. Chenar separat pentru statistici, păstrat întreg pe aceeași pagină
        ocupate = len(randuri_active)
        libere = max(0, CAPACITATE_MAXIMA - ocupate)

        date_sumar = [
            [Paragraph(
                f"<b>{escape(text_pdf('Locuri ocupate:'))}</b> {escape(text_pdf(ocupate))} / {escape(text_pdf(CAPACITATE_MAXIMA))}"
                f"  |  <b>{escape(text_pdf('Locuri libere:'))}</b> {escape(text_pdf(libere))}",
                stil_normal
            )],
            linie_sumar("Tranzacții finalizate în raport:", f"{len(tranzactii)}"),
            linie_sumar("Încasări totale:", f"{incasari_totale:.2f} lei"),
            linie_sumar("Parcare activă:", f"{de_incasat_active:.2f} lei"),
        ]
        # Adauga avertismente in sumar pentru orice anomalii intalnite in date
        if randuri_data_invalida > 0:
            date_sumar.append(
                linie_sumar(
                    "Atenție:",
                    f"{randuri_data_invalida} vehicul(e) cu dată/oră de intrare invalidă au fost excluse din suma activă."
                )
            )
        if randuri_data_viitor > 0:
            date_sumar.append(
                linie_sumar(
                    "Atenție:",
                    f"{randuri_data_viitor} vehicul(e) au data/ora de intrare în viitor (taxate cu minim 1 oră)."
                )
            )
        if randuri_tip_necunoscut > 0:
            date_sumar.append(
                linie_sumar(
                    "Atenție:",
                    f"{randuri_tip_necunoscut} vehicul(e) cu tip necunoscut au fost tarifate cu tariful implicit ({obtine_tarif_orar(''):.2f} lei/oră)."
                )
            )
        if randuri_sume_invalide > 0:
            date_sumar.append(
                linie_sumar(
                    "Atenție:",
                    f"{randuri_sume_invalide} rând(uri) cu sumă invalidă au fost excluse din total."
                )
            )
        if anomalii_coloane:
            date_sumar.append(
                linie_sumar(
                    "Atenție:",
                    f"{len(anomalii_coloane)} rând(uri) din istoric cu număr invalid de coloane au fost omise."
                )
            )
        tabel_sumar = Table(date_sumar, colWidths=[510])
        tabel_sumar.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.75, colors.grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elemente.append(KeepTogether([tabel_sumar]))

        # Genereaza fisierul PDF pe disc si gestioneaza eventualele erori de scriere
        try:
            doc.build(elemente, canvasmaker=NumberedCanvas)
        except PermissionError:
            messagebox.showerror(
                "Eroare la salvare",
                "Nu se poate salva raportul deoarece fișierul este deschis în altă aplicație.\n"
                "Închideți fișierul PDF și încercați din nou."
            )
            return
        except OSError as e:
            messagebox.showerror("Eroare la salvare", f"A apărut o eroare la scrierea fișierului PDF:\n{e}")
            return
        except Exception as e:
            messagebox.showerror(
                "Eroare la generarea PDF",
                f"A apărut o eroare la construirea raportului PDF:\n{type(e).__name__}: {e}"
            )
            return

        # Reseteaza istoricul doar daca fisierul nu a fost modificat intre timp in exterior
        if reseteaza_dupa_salvare:
            try:
                snapshot_curent = date.citeste_snapshot_istoric()
            except (PermissionError, OSError) as e:
                messagebox.showwarning(
                    "Atenție",
                    "Raportul PDF a fost salvat, dar istoricul încasărilor nu a putut fi verificat și nu a fost resetat:\n"
                    f"{e}\nÎnchideți fișierul istoric_incasari.csv dacă este deschis în altă aplicație."
                )
            else:
                if snapshot_curent != snapshot_pdf:
                    messagebox.showwarning(
                        "Atenție",
                        "Raportul PDF a fost salvat, dar fișierul istoric_incasari.csv a fost modificat extern "
                        "în timpul generării raportului.\nPentru a nu pierde date noi, istoricul nu a fost resetat."
                    )
                else:
                    try:
                        date.reseteaza_istoric()
                    except (PermissionError, OSError) as e:
                        messagebox.showwarning(
                            "Atenție",
                            "Raportul PDF a fost salvat, dar istoricul încasărilor nu a putut fi resetat:\n"
                            f"{e}\nÎnchideți fișierul istoric_incasari.csv dacă este deschis în altă aplicație."
                        )
                    else:
                        messagebox.showinfo(
                            "Raport salvat",
                            "Raportul PDF a fost salvat, iar istoricul încasărilor a fost resetat la 0.00 lei."
                        )
            reincarca_incasari_din_disc()
            actualizeaza_statistici()
        else:
            # Raport informativ: reincarca statisticile fara a sterge istoricul
            reincarca_incasari_din_disc()
            actualizeaza_statistici()
            messagebox.showinfo(
                "Raport salvat",
                "Raportul PDF informativ a fost salvat.\nIstoricul încasărilor a fost păstrat."
            )

    def anuleaza_redesenare_programata():
        # Anuleaza orice redesenare amanata a hartii aflata inca in asteptare
        if stare_harta["after_redesenare"] is not None:
            try:
                root.after_cancel(stare_harta["after_redesenare"])
            except tk.TclError:
                pass
            stare_harta["after_redesenare"] = None

    def _executa_redesenare_programata():
        # Curata handle-ul temporizatorului si declanseaza redesenarea efectiva a hartii
        stare_harta["after_redesenare"] = None
        deseneaza_harta()

    def programeaza_redesenare_harta(event=None):
        # Debounce la redimensionare pentru a evita redesenări redundante/sacadate
        anuleaza_redesenare_programata()
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            stare_harta["after_redesenare"] = root.after(50, _executa_redesenare_programata)

    def deseneaza_harta(event=None):
        # Redesenează dinamic toate locurile pe canvas
        fereastra = stare_harta["fereastra"]
        canvas = stare_harta["canvas"]
        if not fereastra or not fereastra.winfo_exists() or not canvas:
            return

        # Reutilizăm obiectele de font pentru a evita recrearea lor la fiecare redimensionare
        if not stare_harta["fonturi_nume"]:
            stare_harta["fonturi_nume"] = {
                marime: tkfont.Font(family="Arial", size=marime, weight="bold")
                for marime in (6, 7)
            }
        fonturi_nume = stare_harta["fonturi_nume"]

        # Grupeaza vehiculele active pe numarul locului si separa locurile invalide
        harta_locuri = {}
        vehicule_loc_invalid = []
        for rand in tabel.get_children():
            valori = obtine_valori_rand(rand)
            if len(valori) >= 7:
                raw_loc, _loc_text, loc = parseaza_numar_loc(valori[6])
                if loc is None or loc <= 0:
                    vehicule_loc_invalid.append(f"{raw_loc or 'gol'} ({valori[0]})")
                    continue
                harta_locuri.setdefault(loc, []).append(
                    (str(valori[0]), str(valori[2]), str(valori[3]))
                )

        # Construieste lista locurilor afisate (1..CAPACITATE_MAXIMA plus eventualele locuri peste limita)
        locuri_afisate = list(range(1, max(0, CAPACITATE_MAXIMA) + 1))
        locuri_peste_limita = sorted(loc for loc in harta_locuri if loc > CAPACITATE_MAXIMA)
        locuri_duplicate = sorted(loc for loc, lista in harta_locuri.items() if len(lista) > 1)
        locuri_afisate.extend(locuri_peste_limita)
        total_locuri_afisate = len(locuri_afisate)

        nr_ocupate = len(tabel.get_children())
        nr_libere = max(0, CAPACITATE_MAXIMA - nr_ocupate)

        stare_harta["lbl_ocupate"].config(text=f"Locuri ocupate: {nr_ocupate}")
        stare_harta["lbl_libere"].config(text=f"Locuri libere: {nr_libere}")

        # Aduna mesajele de avertisment afisate deasupra hartii
        mesaje_avertisment = []
        if locuri_peste_limita:
            lista_txt = ", ".join(f"P{loc}" for loc in locuri_peste_limita)
            mesaje_avertisment.append(
                f"Locuri peste capacitatea maximă de {CAPACITATE_MAXIMA} locuri: {lista_txt}"
            )
        if locuri_duplicate:
            lista_dup = ", ".join(f"P{loc}" for loc in locuri_duplicate)
            mesaje_avertisment.append(f"Locuri duplicate în fișier: {lista_dup}")
        if vehicule_loc_invalid:
            lista_inv = ", ".join(vehicule_loc_invalid)
            mesaje_avertisment.append(f"Locuri invalide (neafișate pe hartă): {lista_inv}")
        stare_harta["lbl_avertisment"].config(text="\n".join(mesaje_avertisment))

        canvas.delete("all")
        if total_locuri_afisate == 0:
            return

        # Alege un numar de coloane echilibrat in functie de numarul total de locuri
        if total_locuri_afisate <= 5:
            coloane = max(1, total_locuri_afisate)
        elif total_locuri_afisate <= 25:
            coloane = 5
        elif total_locuri_afisate <= 49:
            coloane = 7
        else:
            coloane = math.ceil(math.sqrt(total_locuri_afisate))
            if coloane % 2 == 0:
                coloane += 1

        randuri = math.ceil(total_locuri_afisate / coloane)

        # Calculeaza dimensiunile de baza ale dreptunghiurilor si spatierea dintre ele
        latime_tinta = 880
        inaltime_tinta = 540
        spatiu_gap_x = 12 if coloane >= 7 else 22
        spatiu_gap_y = 10 if randuri >= 6 else 16
        margine = 20

        latime = max(78, min(115, (latime_tinta - 2 * margine - (coloane - 1) * spatiu_gap_x) // coloane))
        inaltime_baza = max(98, min(132, (inaltime_tinta - 2 * margine - (randuri - 1) * spatiu_gap_y) // randuri))

        inaltime_loc_baza = int(inaltime_baza * 0.45)
        inaltime_nr_baza = int(inaltime_baza * 0.23)
        inaltime_nume_baza = inaltime_baza - inaltime_loc_baza - inaltime_nr_baza

        font_loc = 10 if latime >= 90 else 9
        font_nr = 8 if latime >= 90 else 7
        font_nume_size = 7

        def imparte_text_pe_latime(text, max_px, font_obj):
            # Imparte un text pe mai multe linii astfel incat sa incapa in latimea reala in pixeli
            text = text.strip()
            if not text:
                return []
            if font_obj.measure(text) <= max_px:
                return [text]
            segmente = [s for s in text.replace("-", "- ").split() if s]
            linii = []
            linie_curenta = ""

            for seg in segmente:
                if not linie_curenta:
                    candidat = seg
                elif (
                    linie_curenta.endswith("-")
                    and not linie_curenta.endswith(" -")
                    and linie_curenta != "-"
                ):
                    candidat = f"{linie_curenta}{seg}"
                else:
                    candidat = f"{linie_curenta} {seg}"

                if font_obj.measure(candidat) <= max_px:
                    linie_curenta = candidat
                else:
                    if linie_curenta:
                        linii.append(linie_curenta)
                    # Sparge cuvintele prea lungi caracter cu caracter daca depasesc singure latimea celulei
                    if font_obj.measure(seg) > max_px:
                        bucata = ""
                        for ch in seg:
                            if font_obj.measure(bucata + ch) <= max_px or not bucata:
                                bucata += ch
                            else:
                                linii.append(bucata)
                                bucata = ch
                        linie_curenta = bucata
                    else:
                        linie_curenta = seg

            if linie_curenta:
                linii.append(linie_curenta)
            return linii

        # Pregateste textele infasurate si calculeaza inaltimea necesara a fiecarui rand
        max_latime_text = max(24, latime - 8)
        inaltimi_nume_rand = [inaltime_nume_baza] * randuri
        text_persoana_per_loc = {}
        font_nume_per_loc = {}

        for i, numar_loc in enumerate(locuri_afisate):
            rand = i // coloane
            if numar_loc not in harta_locuri:
                continue

            persoane = harta_locuri[numar_loc]
            marime = font_nume_size
            if len(persoane) == 1:
                _nr_auto, nume_p, prenume_p = persoane[0]
                linii_nume = imparte_text_pe_latime(nume_p, max_latime_text, fonturi_nume[marime])
                linii_prenume = imparte_text_pe_latime(prenume_p, max_latime_text, fonturi_nume[marime])
                toate_linii = linii_nume + linii_prenume

                # Pentru un singur vehicul, reduce fontul la 6 daca textul depaseste 3 linii
                if len(toate_linii) > 3 and marime > 6:
                    marime = 6
                    linii_nume = imparte_text_pe_latime(nume_p, max_latime_text, fonturi_nume[marime])
                    linii_prenume = imparte_text_pe_latime(prenume_p, max_latime_text, fonturi_nume[marime])
                    toate_linii = linii_nume + linii_prenume
            else:
                # Pentru locuri duplicate, afiseaza toate vehiculele ocupante cu font de 6
                marime = 6
                toate_linii = []
                for nr_a, nume_a, prenume_a in persoane:
                    toate_linii.extend(imparte_text_pe_latime(nr_a, max_latime_text, fonturi_nume[marime]))
                    nume_complet = f"{nume_a} {prenume_a}".strip()
                    if nume_complet:
                        toate_linii.extend(imparte_text_pe_latime(nume_complet, max_latime_text, fonturi_nume[marime]))

            linie_px = fonturi_nume[marime].metrics("linespace")
            inaltime_necesara = max(inaltime_nume_baza, len(toate_linii) * linie_px + 8)
            if inaltime_necesara > inaltimi_nume_rand[rand]:
                inaltimi_nume_rand[rand] = inaltime_necesara

            text_persoana_per_loc[numar_loc] = "\n".join(toate_linii)
            font_nume_per_loc[numar_loc] = marime

        # Calculeaza coordonatele verticale de start ale fiecarui rand si dimensiunea grilei
        inaltimi_totale_rand = [
            inaltime_loc_baza + inaltime_nr_baza + h_nume
            for h_nume in inaltimi_nume_rand
        ]
        y_start_rand = [margine]
        for r in range(1, randuri):
            y_start_rand.append(y_start_rand[-1] + inaltimi_totale_rand[r - 1] + spatiu_gap_y)

        spatiu_x = latime + spatiu_gap_x
        latime_grila = coloane * latime + (coloane - 1) * spatiu_gap_x
        inaltime_grila = sum(inaltimi_totale_rand) + (randuri - 1) * spatiu_gap_y

        # Citeste dimensiunea curenta a canvasului pentru centrarea grilei
        latime_canvas = canvas.winfo_width()
        inaltime_canvas = canvas.winfo_height()
        if latime_canvas <= 1 or inaltime_canvas <= 1:
            canvas.update_idletasks()
            latime_canvas = canvas.winfo_width()
            inaltime_canvas = canvas.winfo_height()

        cw = max(latime_canvas, latime_grila + 2 * margine)
        ch = max(inaltime_canvas, inaltime_grila + 2 * margine)

        offset_y = max(0, (ch - inaltime_grila) / 2) - margine

        # Deseneaza fiecare loc impartit in 3 zone: eticheta loc, numar auto, proprietar
        for i, numar_loc in enumerate(locuri_afisate):
            rand = i // coloane
            col = i % coloane

            nr_pe_rand = min(coloane, total_locuri_afisate - rand * coloane)
            latime_rand = nr_pe_rand * latime + (nr_pe_rand - 1) * spatiu_gap_x
            offset_x_rand = (cw - latime_rand) / 2

            x1 = offset_x_rand + col * spatiu_x
            y1 = offset_y + y_start_rand[rand]
            x2 = x1 + latime
            y2 = y1 + inaltime_loc_baza
            y3 = y2 + inaltime_nr_baza
            y4 = y3 + inaltimi_nume_rand[rand]

            este_ocupat = numar_loc in harta_locuri
            este_peste_limita = numar_loc > CAPACITATE_MAXIMA
            este_duplicat = este_ocupat and len(harta_locuri[numar_loc]) > 1
            # Alege culoarea si marcajul (* peste capacitate, ! duplicat)
            if este_peste_limita and este_duplicat:
                culoare = "#d35400"
                eticheta_loc = f"P{numar_loc}*!"
            elif este_peste_limita:
                culoare = "#d35400"
                eticheta_loc = f"P{numar_loc}*"
            elif este_duplicat:
                culoare = "#d35400"
                eticheta_loc = f"P{numar_loc}!"
            elif este_ocupat:
                culoare = "#e74c3c"
                eticheta_loc = f"P{numar_loc}"
            else:
                culoare = "#3498db"
                eticheta_loc = f"P{numar_loc}"

            canvas.create_rectangle(x1, y1, x2, y2, fill=culoare, outline="#333333", width=1.5)
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2,
                text=eticheta_loc, fill="white", font=("Arial", font_loc, "bold")
            )

            canvas.create_rectangle(x1, y2, x2, y3, fill="#ffffff", outline="#333333", width=1.5)
            canvas.create_rectangle(x1, y3, x2, y4, fill="#f1f5f9", outline="#333333", width=1.5)

            if este_ocupat:
                persoane = harta_locuri[numar_loc]
                nr_afisat = persoane[0][0] if len(persoane) == 1 else f"{len(persoane)} veh."
                canvas.create_text(
                    (x1 + x2) / 2, (y2 + y3) / 2,
                    text=nr_afisat, fill="#111111", font=("Arial", font_nr, "bold")
                )
                text_persoana = text_persoana_per_loc[numar_loc]
                marime_p = font_nume_per_loc[numar_loc]
                canvas.create_text(
                    (x1 + x2) / 2, (y3 + y4) / 2,
                    text=text_persoana, fill="#1e293b", font=("Arial", marime_p, "bold"),
                    justify="center"
                )

        # Actualizeaza zona de derulare pentru barele de scroll
        canvas.config(scrollregion=(0, 0, cw, max(ch, inaltime_grila + 2 * margine)))

    def actualizeaza_harta_daca_deschisa():
        # Forteaza redesenarea imediata a hartii daca fereastra secundara este deschisa
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            anuleaza_redesenare_programata()
            deseneaza_harta()

    def incarca_date_initiale():
        # Reîncarcă datele din fișierele CSV, actualizează cache-ul și raportează toate anomaliile
        avertismente = []

        try:
            masini_incarcate, anomalii_active = date.incarca_masini_active(returneaza_anomalii=True)
        except (PermissionError, OSError, csv.Error, UnicodeDecodeError) as e:
            reincarca_incasari_din_disc()
            actualizeaza_statistici()
            messagebox.showerror(
                "Eroare la citire",
                f"Nu se poate citi fișierul parcare_activa.csv:\n{e}\n"
                "Verificați dacă fișierul este deschis în altă aplicație, corupt sau salvat într-un format diferit de UTF-8."
            )
            return

        # Curata tabelul si cache-ul local inainte de a reincarca randurile
        tabel.delete(*tabel.get_children())
        valori_randuri.clear()
        acum_verificare = datetime.now().replace(microsecond=0)

        # Liste si multimi pentru colectarea anomaliilor gasite la validarea randurilor
        locuri_vazute = set()
        locuri_peste_capacitate = set()
        locuri_duplicate = set()
        locuri_invalide = []
        numere_vazute = set()
        numere_duplicate = set()
        numere_invalide = []
        tipuri_necunoscute = []
        nume_neconforme = []
        prenume_neconforme = []
        date_invalide = []
        date_viitor = []

        for masina in masini_incarcate:
            if len(masina) == 7:
                masina[0] = formateaza_numar_inmatriculare(masina[0])
                eticheta_nr = masina[0] if masina[0] else "gol"
                if not date.valideaza_numar_inmatriculare(masina[0]):
                    numere_invalide.append(eticheta_nr)

                masina[1] = nume_tip_afisat(masina[1])
                if not tip_vehicul_cunoscut(masina[1]):
                    tipuri_necunoscute.append(f"{masina[1] or 'gol'} ({eticheta_nr})")

                # Valideaza si normalizeaza numele si prenumele sau le semnaleaza daca sunt neconforme
                nume_raw = str(masina[2]).strip()
                if not nume_raw:
                    masina[2] = ""
                elif date.valideaza_nume_sau_prenume(nume_raw, max_cuvinte=2):
                    masina[2] = date.formateaza_nume(nume_raw)
                else:
                    masina[2] = re.sub(r"\s+", " ", date.normalizeaza_diacritice(nume_raw)).strip()
                    nume_neconforme.append(f"{masina[2]} ({eticheta_nr})")

                prenume_raw = str(masina[3]).strip()
                if not prenume_raw:
                    masina[3] = ""
                elif date.valideaza_nume_sau_prenume(prenume_raw, max_cuvinte=3):
                    masina[3] = date.formateaza_prenume(prenume_raw)
                else:
                    masina[3] = re.sub(r"\s+", " ", date.normalizeaza_diacritice(prenume_raw)).strip()
                    prenume_neconforme.append(f"{masina[3]} ({eticheta_nr})")

                # Verifica validitatea datei si orei de intrare si daca sunt in viitor
                try:
                    ora_intrare_dt = parseaza_data_ora_intrare(masina[4], masina[5])
                    if ora_intrare_dt > acum_verificare:
                        date_viitor.append(f"{eticheta_nr} ({masina[5]} {masina[4]})")
                except ValueError:
                    date_invalide.append(f"{eticheta_nr} ({masina[5]} {masina[4]})")

                # Normalizeaza codul locului si detecteaza duplicatele, locurile invalide sau peste limita
                raw_loc, _loc_text, loc_numar = parseaza_numar_loc(masina[6])
                if loc_numar is not None and loc_numar > 0:
                    masina[6] = f"P{loc_numar}"
                    if loc_numar in locuri_vazute:
                        locuri_duplicate.add(loc_numar)
                    locuri_vazute.add(loc_numar)
                    if loc_numar > CAPACITATE_MAXIMA:
                        locuri_peste_capacitate.add(loc_numar)
                else:
                    masina[6] = raw_loc
                    loc_eticheta_err = raw_loc if raw_loc else "gol"
                    locuri_invalide.append(f"{loc_eticheta_err} ({eticheta_nr})")

                # Semnaleaza numerele de inmatriculare duplicate in fisier
                nr_norm = date.normalizeaza_numar_inmatriculare(masina[0])
                if nr_norm:
                    if nr_norm in numere_vazute:
                        numere_duplicate.add(masina[0])
                    numere_vazute.add(nr_norm)

                rand_curat = [str(v) for v in masina]
                rand_id = tabel.insert("", tk.END, values=rand_curat)
                valori_randuri[rand_id] = rand_curat

        reincarca_incasari_din_disc()
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

        # Construieste lista finala de avertismente pentru anomaliile din cele doua fisiere CSV
        if anomalii_active:
            avertismente.append(
                f"Rânduri omise din parcare_activa.csv: {', '.join(anomalii_active)}."
            )
        if numere_invalide:
            avertismente.append(
                f"Numere de înmatriculare neconforme (păstrate nemodificate în tabel): {', '.join(numere_invalide)}."
            )
        if tipuri_necunoscute:
            tarif_implicit = obtine_tarif_orar("")
            avertismente.append(
                f"Tipuri de vehicul necunoscute (taxate implicit cu {tarif_implicit:.2f} lei/oră): "
                f"{', '.join(tipuri_necunoscute)}."
            )
        if nume_neconforme:
            avertismente.append(
                f"Nume neconforme (păstrate normalizat în tabel): {', '.join(nume_neconforme)}."
            )
        if prenume_neconforme:
            avertismente.append(
                f"Prenume neconforme (păstrate normalizat în tabel): {', '.join(prenume_neconforme)}."
            )
        if date_invalide:
            avertismente.append(
                f"Date/ore de intrare invalide (excluse din suma activă): {', '.join(date_invalide)}."
            )
        if date_viitor:
            avertismente.append(
                f"Date/ore de intrare în viitor (taxate cu minim 1 oră): {', '.join(date_viitor)}."
            )
        if locuri_peste_capacitate:
            lista = ", ".join(f"P{loc}" for loc in sorted(locuri_peste_capacitate))
            avertismente.append(
                f"Locuri peste capacitatea maximă ({CAPACITATE_MAXIMA}): {lista} (apar cu portocaliu pe hartă)."
            )
        if locuri_duplicate:
            lista = ", ".join(f"P{loc}" for loc in sorted(locuri_duplicate))
            avertismente.append(
                f"Locuri duplicate atribuite mai multor vehicule: {lista} (apar cu portocaliu pe hartă)."
            )
        if locuri_invalide:
            lista = ", ".join(locuri_invalide)
            avertismente.append(
                f"Locuri invalide (rămân în tabel, dar nu apar pe hartă): {lista}."
            )
        if numere_duplicate:
            lista = ", ".join(sorted(numere_duplicate))
            avertismente.append(
                f"Numere de înmatriculare duplicate în fișier: {lista}."
            )

        if stare_incasari["eroare"] is not None:
            avertismente.append(
                f"Nu se poate citi istoric_incasari.csv: {stare_incasari['eroare']}."
            )
        else:
            if stare_incasari["anomalii_coloane"]:
                avertismente.append(
                    f"Rânduri omise din istoric_incasari.csv: {', '.join(stare_incasari['anomalii_coloane'])}."
                )
            if stare_incasari["sume_invalide"] > 0:
                avertismente.append(
                    f"Sume invalide excluse din totalul încasărilor: {stare_incasari['sume_invalide']} rând(uri)."
                )

        # Afiseaza avertismentul cu o mica intarziere ca fereastra principala sa se incarce mai intai
        if avertismente:
            mesaj_avert = "Probleme detectate în fișierele CSV:\n\n" + "\n".join(avertismente)
            root.after(
                150,
                lambda txt=mesaj_avert: messagebox.showwarning("Atenție la datele CSV", txt)
            )

    def intrare_masina(event=None):
        # Preia, validează strict datele introduse și mută focusul pe câmpul cu eroare dacă este cazul
        if not TARIFE_ORARE:
            messagebox.showerror(
                "Configurare invalidă",
                "Nu există niciun tip de vehicul configurat în TARIFE_ORARE!"
            )
            return

        # Valideaza selectia tipului, numarul de inmatriculare, numele si prenumele
        nr_raw = e_nr.get().strip().upper()
        tip_raw = cb_tip.get().strip()
        if not tip_raw:
            messagebox.showerror("Câmp gol", "Selectați tipul vehiculului!")
            cb_tip.focus_set()
            return
        tip = nume_tip_afisat(tip_raw)
        nume_raw = e_nume.get().strip()
        prenume_raw = e_prenume.get().strip()

        if not nr_raw:
            messagebox.showwarning("Atenție", "Introduceți numărul de înmatriculare!")
            e_nr.focus_set()
            return

        nr_valid, mesaj_nr = date.verifica_numar_inmatriculare(nr_raw)
        if not nr_valid:
            messagebox.showerror("Număr invalid", mesaj_nr)
            e_nr.focus_set()
            return

        nr = formateaza_numar_inmatriculare(nr_raw)

        if not nume_raw:
            messagebox.showerror("Câmp gol", "Câmpul pentru nume este gol!")
            e_nume.focus_set()
            return

        if not date.valideaza_nume_sau_prenume(nume_raw, max_cuvinte=2):
            messagebox.showwarning(
                "Atenție",
                "Introduceți un nume valid (1 sau 2 cuvinte, doar litere latine, fără cratime la capete sau duble)!"
            )
            e_nume.focus_set()
            return

        if not prenume_raw:
            messagebox.showerror("Câmp gol", "Câmpul pentru prenume este gol!")
            e_prenume.focus_set()
            return

        if not date.valideaza_nume_sau_prenume(prenume_raw, max_cuvinte=3):
            messagebox.showwarning(
                "Atenție",
                "Introduceți un prenume valid (1 până la 3 cuvinte, doar litere latine, fără cratime la capete sau duble)!"
            )
            e_prenume.focus_set()
            return

        # Normalizeaza numele si prenumele inainte de verificarea duplicatelor
        nume = date.formateaza_nume(nume_raw)
        prenume = date.formateaza_prenume(prenume_raw)
        if prenume is None:
            messagebox.showwarning("Atenție", "Introduceți un prenume valid!")
            e_prenume.focus_set()
            return

        # Verifică duplicatele înainte de capacitate și include locul în mesajul de avertisment
        nr_normalizat = date.normalizeaza_numar_inmatriculare(nr)
        prenume_comparare = prenume.lower()
        loc_duplicat_nr = None
        for rand in tabel.get_children():
            valori = obtine_valori_rand(rand)
            if len(valori) < 7:
                continue
            nr_ex = date.normalizeaza_numar_inmatriculare(str(valori[0]))
            if nr_ex == nr_normalizat:
                nume_ex = date.formateaza_nume(str(valori[2])).lower()
                prenume_ex = date.formateaza_nume(str(valori[3])).lower()
                if nume_ex == nume.lower() and prenume_ex == prenume_comparare:
                    messagebox.showwarning(
                        "Atenție",
                        f"Atât numărul de înmatriculare {nr}, cât și persoana {nume} {prenume} "
                        f"sunt deja înregistrate pe locul {valori[6]}!"
                    )
                    e_nr.focus_set()
                    return
                if loc_duplicat_nr is None:
                    loc_duplicat_nr = valori[6]

        if loc_duplicat_nr is not None:
            messagebox.showwarning(
                "Atenție",
                f"Numărul de înmatriculare {nr} este deja înregistrat pe locul {loc_duplicat_nr}!"
            )
            e_nr.focus_set()
            return

        # Verifica daca exista un loc liber disponibil in parcare
        loc_liber = gaseste_primul_loc_liber()
        if loc_liber is None:
            messagebox.showerror("Parcare plină", "Nu mai există locuri disponibile în parcare!")
            return

        # Solicita confirmarea utilizatorului inainte de a salva intrarea
        confirmare = messagebox.askyesno(
            "Confirmare intrare",
            f"Confirmi intrarea vehiculului {nr}?\n"
            f"Tip vehicul: {tip}\n"
            f"Proprietar: {nume} {prenume}\n"
            f"Loc alocat: P{loc_liber}"
        )
        if not confirmare:
            return

        # Salveaza lista actualizata pe disc inainte de a insera randul in interfata
        acum = datetime.now()
        ora_intrare = acum.strftime(FORMAT_ORA)
        data_intrare = acum.strftime(FORMAT_DATA)

        rand_nou = [nr, tip, nume, prenume, ora_intrare, data_intrare, f"P{loc_liber}"]
        masini_noi = [obtine_valori_rand(rand) for rand in tabel.get_children()] + [rand_nou]
        try:
            date.salveaza_masini_active(masini_noi)
        except (PermissionError, OSError) as e:
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate salva vehiculul în parcare_activa.csv:\n{e}\n"
                "Verificați dacă fișierul este deschis în altă aplicație."
            )
            return

        rand_id = tabel.insert("", tk.END, values=rand_nou)
        valori_randuri[rand_id] = list(rand_nou)
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

        # Golește câmpurile și mută focusul înapoi pe numărul de înmatriculare
        e_nr.delete(0, tk.END)
        e_nume.delete(0, tk.END)
        e_prenume.delete(0, tk.END)
        e_nr.focus_set()

    def iesire_masina():
        # Procesează ieșirea rândului selectat din tabel
        selectat = tabel.selection()
        if not selectat:
            messagebox.showwarning(
                "Atenție",
                "Selectați un vehicul din tabel pentru a înregistra ieșirea!"
            )
            return

        valori_selectate = obtine_valori_rand(selectat[0])
        tip_raw = str(valori_selectate[1]) if len(valori_selectate) >= 2 else ""
        acum_iesire = datetime.now().replace(microsecond=0)

        # Calculeaza durata taxata si suma de plata pentru vehiculul selectat
        try:
            (
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
            ) = calculeaza_detalii_plata(selectat[0], acum=acum_iesire)
            este_in_viitor = parseaza_data_ora_intrare(ora_intrare_str, data_intrare_str) > acum_iesire
        except ValueError:
            messagebox.showerror("Eroare", "Formatul orei sau datei de intrare este invalid!")
            return

        eticheta_ora = "oră" if ore_taxate == 1 else "ore"
        mesaj_confirmare = (
            f"Confirmi ieșirea vehiculului {nr}?\n"
            f"Durata taxată: {ore_taxate} {eticheta_ora}\n"
            f"Suma de plată: {suma_plata:.2f} lei"
        )
        # Adauga avertismente in confirmare daca tipul este necunoscut sau intrarea e in viitor
        if not tip_vehicul_cunoscut(tip_raw):
            mesaj_confirmare += (
                f"\n\nAtenție: tipul „{tip}” nu este în TARIFE_ORARE "
                f"(se aplică tariful implicit de {obtine_tarif_orar(tip_raw):.2f} lei/oră)."
            )
        if este_in_viitor:
            mesaj_confirmare += (
                "\n\nAtenție: data/ora de intrare este în viitor "
                "(s-a aplicat durata minimă de 1 oră)."
            )

        confirmare = messagebox.askyesno("Confirmare ieșire", mesaj_confirmare)
        if not confirmare:
            return

        # Salveaza starea anterioara pentru a putea reveni in caz de eroare la scrierea istoricului
        masini_vechi = [obtine_valori_rand(rand) for rand in tabel.get_children()]
        masini_noi = [
            obtine_valori_rand(rand)
            for rand in tabel.get_children()
            if rand != selectat[0]
        ]

        # Scoate vehiculul din lista activa pe disc
        try:
            date.salveaza_masini_active(masini_noi)
        except (PermissionError, OSError) as e:
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate actualiza fișierul parcare_activa.csv:\n{e}\n"
                "Verificați dacă fișierul este deschis în altă aplicație."
            )
            return

        # Adauga tranzactia in istoric; daca esueaza, incearca restaurarea fisierului activ
        try:
            date.adauga_in_istoric(
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
            )
        except (PermissionError, OSError, ValueError) as e:
            try:
                date.salveaza_masini_active(masini_vechi)
            except (PermissionError, OSError):
                messagebox.showerror(
                    "Eroare critică la salvare",
                    f"Nu s-a putut scrie în istoric_incasari.csv ({e}) și nici "
                    "restaura parcare_activa.csv.\n"
                    "Vehiculul a rămas în tabelul de pe ecran, dar nu mai figurează în "
                    "parcare_activa.csv pe disc. Închideți aplicațiile care blochează "
                    "fișierul și verificați manual fișierele CSV înainte de a da Actualizează."
                )
                return
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate scrie tranzacția în istoric_incasari.csv:\n{e}\n"
                "Vehiculul a rămas în parcare."
            )
            return

        # Actualizeaza tabelul, statisticile si harta dupa salvarea reusita pe disc
        tabel.delete(selectat[0])
        valori_randuri.pop(selectat[0], None)
        reincarca_incasari_din_disc()
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def arata_harta_parcare():
        # Deschide fereastra cu harta sau o aduce în față dacă există deja
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            stare_harta["fereastra"].lift()
            anuleaza_redesenare_programata()
            deseneaza_harta()
            return

        fereastra_harta = tk.Toplevel(root)
        fereastra_harta.title("Harta parcare - Status locuri")
        fereastra_harta.geometry("940x700")
        fereastra_harta.minsize(600, 380)

        def la_inchidere():
            # Elibereaza referintele si anuleaza redesenarea programata la inchiderea ferestrei
            anuleaza_redesenare_programata()
            stare_harta["fereastra"] = None
            stare_harta["canvas"] = None
            stare_harta["lbl_ocupate"] = None
            stare_harta["lbl_libere"] = None
            stare_harta["lbl_avertisment"] = None
            stare_harta["fonturi_nume"] = {}
            fereastra_harta.destroy()

        fereastra_harta.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(fereastra_harta, text="Parcare", font=("Arial", 16, "bold")).pack(pady=(10, 4))

        # Zonele de status pentru numarul de locuri ocupate, libere si avertismente
        cadru_status = tk.Frame(fereastra_harta)
        cadru_status.pack(pady=(0, 4))

        lbl_ocupate = tk.Label(cadru_status, text="", font=("Arial", 10, "bold"), fg="#c0392b")
        lbl_ocupate.pack(side=tk.LEFT, padx=15)

        lbl_libere = tk.Label(cadru_status, text="", font=("Arial", 10, "bold"), fg="#2980b9")
        lbl_libere.pack(side=tk.LEFT, padx=15)

        lbl_avertisment = tk.Label(
            fereastra_harta, text="", font=("Arial", 9, "bold"),
            fg="#d35400", wraplength=880, justify="center"
        )
        lbl_avertisment.pack(pady=(0, 4), padx=10)

        # Canvas cu bare de derulare verticala si orizontala pentru harti mari
        cadru_canvas = tk.Frame(fereastra_harta)
        cadru_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        canvas = tk.Canvas(cadru_canvas, bg="white", highlightthickness=1, highlightbackground="#cccccc")
        scroll_y = ttk.Scrollbar(cadru_canvas, orient=tk.VERTICAL, command=canvas.yview)
        scroll_x = ttk.Scrollbar(cadru_canvas, orient=tk.HORIZONTAL, command=canvas.xview)
        canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Suport pentru derulare cu rotița mouse-ului pe Windows, macOS și Linux
        def deruleaza_cu_rotita(event):
            if canvas.yview() == (0.0, 1.0):
                return
            if getattr(event, "num", None) == 4:
                canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                canvas.yview_scroll(1, "units")
            elif event.delta:
                pas = -1 if event.delta > 0 else 1
                canvas.yview_scroll(pas, "units")

        fereastra_harta.bind("<MouseWheel>", deruleaza_cu_rotita)
        fereastra_harta.bind("<Button-4>", deruleaza_cu_rotita)
        fereastra_harta.bind("<Button-5>", deruleaza_cu_rotita)

        # Legenda culorilor pentru starile locurilor de parcare
        cadru_legenda = tk.Frame(fereastra_harta)
        cadru_legenda.pack(pady=8)

        tk.Label(cadru_legenda, text="  ", bg="#3498db", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Loc liber", font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 20))

        tk.Label(cadru_legenda, text="  ", bg="#e74c3c", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Loc ocupat", font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 20))

        tk.Label(cadru_legenda, text="  ", bg="#d35400", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Peste capacitate / Duplicat", font=("Arial", 10)).pack(side=tk.LEFT)

        # Salveaza referintele ferestrei in dictionarul de stare partajat
        stare_harta["fereastra"] = fereastra_harta
        stare_harta["canvas"] = canvas
        stare_harta["lbl_ocupate"] = lbl_ocupate
        stare_harta["lbl_libere"] = lbl_libere
        stare_harta["lbl_avertisment"] = lbl_avertisment

        ultimul_wrap = {"val": 880}

        def actualizeaza_wrap_avertisment(event=None):
            # Adapteaza latimea de infasurare a avertismentului la dimensiunea ferestrei
            if event is not None and event.widget is not fereastra_harta:
                return
            if stare_harta["lbl_avertisment"] and stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
                latime_fer = fereastra_harta.winfo_width()
                if latime_fer > 40:
                    nou_wrap = max(200, latime_fer - 60)
                    if nou_wrap != ultimul_wrap["val"]:
                        ultimul_wrap["val"] = nou_wrap
                        stare_harta["lbl_avertisment"].config(wraplength=nou_wrap)

        # Programeaza redesenarea la redimensionare si efectueaza desenarea initiala
        fereastra_harta.bind("<Configure>", actualizeaza_wrap_avertisment)
        canvas.bind("<Configure>", programeaza_redesenare_harta)
        deseneaza_harta()

    def deschide_manual_ajutor():
        # Deschide fereastra cu manualul intern de utilizare (tarife generate dinamic din TARIFE_ORARE)
        if stare_ajutor["fereastra"] and stare_ajutor["fereastra"].winfo_exists():
            stare_ajutor["fereastra"].lift()
            return

        fereastra_ajutor = tk.Toplevel(root)
        fereastra_ajutor.title("Ajutor - Manual de utilizare")
        fereastra_ajutor.geometry("640x520")
        fereastra_ajutor.minsize(500, 380)

        def la_inchidere():
            # Reseteaza referinta la inchiderea ferestrei de ajutor
            stare_ajutor["fereastra"] = None
            fereastra_ajutor.destroy()

        fereastra_ajutor.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(
            fereastra_ajutor,
            text=f"Manual de utilizare - {TITLU_APLICATIE}",
            font=("Arial", 14, "bold"),
            fg="#1f618d"
        ).pack(pady=(12, 6))

        cadru_text = tk.Frame(fereastra_ajutor)
        cadru_text.pack(fill=tk.BOTH, expand=True, padx=14, pady=6)

        # Configurare zona de text read-only cu scrollbar si stiluri pentru titluri
        text_ajutor = tk.Text(
            cadru_text, wrap=tk.WORD, font=("Arial", 10),
            padx=12, pady=10, bg="#f8f9fa", relief="solid", borderwidth=1
        )
        scroll = ttk.Scrollbar(cadru_text, orient=tk.VERTICAL, command=text_ajutor.yview)
        text_ajutor.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text_ajutor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        text_ajutor.tag_configure("titlu", font=("Arial", 11, "bold"), foreground="#2980b9", spacing1=8, spacing3=3)
        text_ajutor.tag_configure("normal", font=("Arial", 10), spacing3=4)

        # Construieste sirul cu tarifele curente direct din dictionarul TARIFE_ORARE
        text_tarife = ", ".join(
            f"{nume_tip_afisat(tip)} {tarif:.2f} lei/oră"
            for tip, tarif in TARIFE_ORARE.items()
        )

        continut = [
            ("titlu", "1. Pașii de bază (Intrare și Ieșire vehicule)\n"),
            ("normal", (
                "• Pentru a înregistra o mașină: completează numărul de înmatriculare, tipul vehiculului, "
                "numele și prenumele și apasă „Intrare mașină” (sau tasta Enter în oricare câmp al formularului). "
                "Confirmarea afișează numărul, tipul, proprietarul și locul alocat.\n"
                "• Pentru a scoate o mașină: selectează rândul din tabel și apasă „Ieșire mașină și achitarea plății”.\n"
                "• În fereastra de confirmare la ieșire sunt afișate numărul de înmatriculare, durata taxată și suma de plată.\n"
                "• Pentru reîncărcarea manuală a datelor din CSV se folosește Fișier → Actualizează.\n"
            )),
            ("titlu", "2. Reguli, validări și tarife orare\n"),
            ("normal", (
                "• Formatul numărului (strict românesc): cod oficial de județ + 2 cifre (sau 2–3 cifre pentru București, B; nu toate zero) "
                "+ exact 3 litere finale (fără litera Q și fără I sau O ca primă literă din grup).\n"
                "• Separatorii trebuie să fie consecvenți: lipit (B123ABC), doar spații (B 123 ABC) sau doar cratime (B-123-ABC), "
                "fără combinații mixte gen B 123-ABC.\n"
                "• Nu se permite parcarea simultană a aceluiași număr de înmatriculare (indiferent de tipul vehiculului). "
                "Mesajul de avertisment afișează și locul ocupat; dacă coincid și numele și prenumele, menționează și persoana.\n"
                "• Numele acceptă 1–2 cuvinte; prenumele acceptă 1–3 cuvinte (doar litere latine, inclusiv diacritice, fără cratime la capete sau duble).\n"
                f"• Tarife: {text_tarife} (rotunjit în sus, minim o oră).\n"
            )),
            ("titlu", "3. Raport PDF și istoric încasări\n"),
            ("normal", (
                "• Din Fișier → Salvează raport se generează un PDF cu vehiculele active și istoricul tranzacțiilor finalizate.\n"
                "• La salvare poți alege între: „Da” (închidere — resetează încasările la 0.00 lei), "
                "„Nu” (raport informativ — păstrează istoricul neatins) sau „Anulează”.\n"
                "• Vehiculele aflate în parcare nu sunt afectate la salvarea raportului.\n"
            )),
        ]
        # Insereaza sectiunile manualului si blocheaza editarea textului
        for tag, paragraf in continut:
            text_ajutor.insert(tk.END, paragraf, tag)
        text_ajutor.config(state=tk.DISABLED)

        tk.Button(fereastra_ajutor, text="Închide", command=la_inchidere, width=14, bg="#e0e0e0").pack(pady=(4, 12))
        stare_ajutor["fereastra"] = fereastra_ajutor

    def despre():
        # Deschide fereastra cu informații despre aplicație
        if stare_despre["fereastra"] and stare_despre["fereastra"].winfo_exists():
            stare_despre["fereastra"].lift()
            return

        fereastra_despre = tk.Toplevel(root)
        fereastra_despre.title("Despre")
        fereastra_despre.geometry("420x210")
        fereastra_despre.resizable(False, False)

        def la_inchidere():
            # Reseteaza referinta la inchiderea ferestrei Despre
            stare_despre["fereastra"] = None
            fereastra_despre.destroy()

        fereastra_despre.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(fereastra_despre, text=TITLU_APLICATIE, font=("Arial", 14, "bold"), fg="#1f618d").pack(pady=(20, 4))
        tk.Label(fereastra_despre, text="Versiunea 1.0", font=("Arial", 10, "bold"), fg="#555555").pack(pady=(0, 12))
        tk.Label(
            fereastra_despre,
            text="Aplicație pentru evidența locurilor de parcare,\nmonitorizarea în timp real a vehiculelor\nși calculul automat al tarifelor",
            font=("Arial", 10), justify="center"
        ).pack(padx=20, pady=(0, 18))
        tk.Button(fereastra_despre, text="Închide", command=la_inchidere, width=12, bg="#e0e0e0").pack()
        stare_despre["fereastra"] = fereastra_despre

    def confirma_iesire():
        # Emite un sunet de avertizare si cere confirmarea inainte de inchiderea aplicatiei
        if winsound is not None:
            try:
                winsound.MessageBeep(winsound.MB_ICONWARNING)
            except Exception:
                root.bell()
        else:
            root.bell()

        if messagebox.askyesno("Confirmare ieșire", "Ești sigur că vrei să închizi aplicația?"):
            anuleaza_redesenare_programata()
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", confirma_iesire)

    # MENIU
    meniu = tk.Menu(root)

    # Meniul Fisier cu actiuni de raportare, reincarcare si iesire
    m_fisier = tk.Menu(meniu, tearoff=0)
    m_fisier.add_command(label="Salvează raport", command=salveaza_raport_pdf)
    m_fisier.add_command(label="Actualizează", command=incarca_date_initiale)
    m_fisier.add_separator()
    m_fisier.add_command(label="Ieșire", command=confirma_iesire)
    meniu.add_cascade(label="Fișier", menu=m_fisier)

    # Meniul Ajutor cu manualul si informatiile despre aplicatie
    m_ajutor = tk.Menu(meniu, tearoff=0)
    m_ajutor.add_command(label="Manual de utilizare", command=deschide_manual_ajutor)
    m_ajutor.add_separator()
    m_ajutor.add_command(label="Despre", command=despre)
    meniu.add_cascade(label="Ajutor", menu=m_ajutor)

    root.config(menu=meniu)

    # ZONA 1: INTRARE VEHICUL
    cadru_intrare = tk.LabelFrame(root, text="Înregistrare intrare vehicul", padx=10, pady=10)
    cadru_intrare.pack(fill=tk.X, padx=10, pady=8)

    tk.Label(cadru_intrare, text="Număr înmatriculare:").grid(row=0, column=0, sticky="w", padx=4, pady=2)
    e_nr = tk.Entry(cadru_intrare, width=22)
    e_nr.grid(row=0, column=1, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Tip vehicul:").grid(row=0, column=2, sticky="w", padx=4, pady=2)
    # Lista derulanta readonly populata cu denumirile afisate ale tipurilor din TARIFE_ORARE
    valori_tip = [nume_tip_afisat(tip) for tip in TARIFE_ORARE.keys()]
    cb_tip = ttk.Combobox(
        cadru_intrare,
        values=valori_tip,
        state="readonly",
        width=19
    )
    if valori_tip:
        cb_tip.current(0)
    cb_tip.grid(row=0, column=3, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Nume:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
    e_nume = tk.Entry(cadru_intrare, width=22)
    e_nume.grid(row=1, column=1, padx=4, pady=4)

    tk.Label(cadru_intrare, text="Prenume:").grid(row=1, column=2, sticky="w", padx=4, pady=4)
    e_prenume = tk.Entry(cadru_intrare, width=22)
    e_prenume.grid(row=1, column=3, padx=4, pady=4)

    # Legarea tastei Enter pe câmpurile formularului pentru înregistrare rapidă
    e_nr.bind("<Return>", intrare_masina)
    e_nume.bind("<Return>", intrare_masina)
    e_prenume.bind("<Return>", intrare_masina)
    cb_tip.bind("<Return>", intrare_masina)

    tk.Button(
        cadru_intrare, text="Intrare mașină", command=intrare_masina, bg="lightgreen", width=16, height=2
    ).grid(row=0, column=4, rowspan=2, padx=14)

    # ZONA 2: TABEL VEHICULE ACTIVE
    cadru_tabel = tk.Frame(root)
    cadru_tabel.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    tabel = ttk.Treeview(
        cadru_tabel,
        columns=("nr", "tip", "nume", "prenume", "ora_intrare", "data_intrare", "loc"),
        show="headings",
        selectmode="browse",
        height=12
    )
    # Defineste titlurile si latimile coloanelor pentru vehiculele active
    tabel.heading("nr", text="Număr înmatriculare")
    tabel.heading("tip", text="Tip vehicul")
    tabel.heading("nume", text="Nume")
    tabel.heading("prenume", text="Prenume")
    tabel.heading("ora_intrare", text="Ora intrării")
    tabel.heading("data_intrare", text="Data intrării")
    tabel.heading("loc", text="Loc")

    tabel.column("nr", width=140, anchor="center")
    tabel.column("tip", width=110, anchor="center")
    tabel.column("nume", width=130, anchor="center")
    tabel.column("prenume", width=155, anchor="center")
    tabel.column("ora_intrare", width=95, anchor="center")
    tabel.column("data_intrare", width=115, anchor="center")
    tabel.column("loc", width=65, anchor="center")
    tabel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scrollbar = ttk.Scrollbar(cadru_tabel, orient=tk.VERTICAL, command=tabel.yview)
    tabel.configure(yscroll=scrollbar.set)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # ZONA 3: IEȘIRE, HARTĂ ȘI STATISTICI (TIP TABEL)
    cadru_jos = tk.Frame(root, padx=10, pady=10)
    cadru_jos.pack(fill=tk.X)

    tk.Button(
        cadru_jos, text="Ieșire mașină și\nachitarea plății", command=iesire_masina, bg="#ffcccc", width=20, height=2
    ).pack(side=tk.LEFT)

    tk.Button(
        cadru_jos, text="Hartă parcare", command=arata_harta_parcare, bg="#cce5ff", width=20, height=2
    ).pack(side=tk.LEFT, padx=12)

    # Panoul cu indicatori din coltul dreapta-jos, cu bordura neagra de 1px intre celule
    cadru_stats = tk.Frame(cadru_jos, bg="black")
    cadru_stats.pack(side=tk.RIGHT)

    lbl_ocupate_val = tk.Label(
        cadru_stats, text="", font=("Arial", 10, "bold"), fg="black",
        bg="#f8f9fa", bd=0, padx=10, pady=4
    )
    lbl_ocupate_val.grid(row=0, column=0, padx=(1, 1), pady=(1, 1), sticky="ew")

    lbl_libere_val = tk.Label(
        cadru_stats, text="", font=("Arial", 10, "bold"), fg="black",
        bg="#f8f9fa", bd=0, padx=10, pady=4
    )
    lbl_libere_val.grid(row=0, column=1, padx=(0, 1), pady=(1, 1), sticky="ew")

    lbl_incasari_totale = tk.Label(
        cadru_stats, text="", font=("Arial", 10, "bold"), fg="darkgreen",
        bg="#f8f9fa", bd=0, padx=10, pady=4
    )
    lbl_incasari_totale.grid(row=1, column=0, padx=(1, 1), pady=(0, 1), sticky="ew")

    lbl_de_incasat = tk.Label(
        cadru_stats, text="", font=("Arial", 10, "bold"), fg="#0d4b75",
        bg="#f8f9fa", bd=0, padx=10, pady=4
    )
    lbl_de_incasat.grid(row=1, column=1, padx=(0, 1), pady=(0, 1), sticky="ew")

    # Incarca datele din CSV la pornire si porneste actualizarea automata la 10 secunde
    incarca_date_initiale()
    e_nr.focus_set()  # Cursor pregătit direct pe câmpul de număr la pornire
    root.after(10000, actualizare_automata)

    return root