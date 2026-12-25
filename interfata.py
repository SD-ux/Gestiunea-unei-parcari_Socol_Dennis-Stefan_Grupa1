import csv  # Pentru prinderea erorilor de format la citirea fisierelor CSV
import os  # Pentru verificarea fonturilor cu diacritice din sistem
import re  # Pentru formatarea numerelor de inmatriculare cu spatii
import math  # Pentru rotunjirea in sus la calculul orelor si al randurilor de pe harta
from datetime import datetime  # Pentru ora si data curenta si calculul duratei
from xml.sax.saxutils import escape  # Protejeaza textele din celulele PDF impotriva caracterelor speciale XML
import tkinter as tk  # Biblioteca principala pentru ferestre si elemente grafice
import tkinter.font as tkfont  # Pentru masurarea reala a latimii textului pe harta
from tkinter import ttk, messagebox, filedialog  # Elemente grafice moderne, mesaje popup si ferestre de salvare
try:
    import winsound  # Pentru sunetul de avertizare pe Windows
except ImportError:
    winsound = None  # Daca nu suntem pe Windows, folosim root.bell()
import date  # Conectam modulul nostru date.py

# Titlu unic folosit in ferestre, raport PDF si documentatie
TITLU_APLICATIE = "Gestionarea unei parcari"

# Setari generale ale parcarii, capacitatea maxima se poate schimba
CAPACITATE_MAXIMA = 20
TARIFE_ORARE = {
    "autoturism": 5.0,
    "motocicleta": 3.0,
    "duba": 8.0
}
FORMAT_ORA = "%H:%M:%S"
FORMAT_DATA = "%d-%m-%Y"
FORMAT_COMPLET = "%d-%m-%Y %H:%M:%S"
FORMAT_COMPLET_FARA_SEC = "%d-%m-%Y %H:%M"  # Pastram si formatul vechi ca sa functioneze cu fisiere CSV mai vechi


def creeaza_aplicatie():
    # Construieste fereastra principala a aplicatiei
    root = tk.Tk()
    root.title(TITLU_APLICATIE)  # Titlul ferestrei principale
    root.geometry("980x620")  # Dimensiunea ferestrei la pornire
    root.minsize(880, 520)  # Dimensiunea minima permisa

    # Referinte catre ferestrele secundare pentru a nu se deschide duplicat
    stare_harta = {
        "fereastra": None,
        "canvas": None,
        "lbl_ocupate": None,
        "lbl_libere": None,
        "lbl_avertisment": None,
    }
    stare_ajutor = {
        "fereastra": None
    }
    stare_despre = {
        "fereastra": None
    }

    # FUNCTII INTERNE

    def formateaza_numar_inmatriculare(nr):
        # Transforma numarul introdus legat, cu spatii sau cu cratima in formatul cu spatii
        curat = re.sub(r"[\s\-]+", "", str(nr).strip().upper())
        potrivire = re.fullmatch(r"^([A-Z]{1,2})(\d{1,3})([A-Z]{1,3})$", curat)
        if not potrivire:
            return curat
        judet, cifre, litere = potrivire.groups()
        return f"{judet} {cifre} {litere}"

    def extrage_numar_loc(valoare_loc):
        # Extrage textul numeric al locului si elimina doar prefixul P de la inceput
        raw_loc = str(valoare_loc).strip().upper()
        return raw_loc, re.sub(r"^P\s*", "", raw_loc).strip()

    def calculeaza_detalii_plata(rand_id):
        # Calculeaza durata de stationare si suma de plata pentru randul selectat
        nr, tip, _nume, _prenume, ora_intrare_str, data_intrare_str, _loc = tabel.item(rand_id)["values"]
        tip_afisat = str(tip).capitalize()

        ora_iesire_dt = datetime.now().replace(microsecond=0)  # Momentul curent este tratat ca ora iesirii
        ora_iesire_str = ora_iesire_dt.strftime(FORMAT_ORA)
        data_iesire_str = ora_iesire_dt.strftime(FORMAT_DATA)

        # Transforma data si ora intrarii in format datetime pentru a face diferenta
        text_intrare = f"{data_intrare_str} {ora_intrare_str}"
        try:
            ora_intrare_dt = datetime.strptime(text_intrare, FORMAT_COMPLET)
        except ValueError:
            ora_intrare_dt = datetime.strptime(text_intrare, FORMAT_COMPLET_FARA_SEC)

        secunde = max(0, (ora_iesire_dt - ora_intrare_dt).total_seconds())
        ore_taxate = max(1, math.ceil(secunde / 3600))  # Rotunjeste in sus la ora intreaga, minim o ora
        tarif_ora = TARIFE_ORARE.get(str(tip).lower(), 5.0)
        suma_plata = ore_taxate * tarif_ora

        return (
            str(nr), tip_afisat, ora_intrare_str, data_intrare_str,
            ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
        )

    def gaseste_primul_loc_liber():
        # Returneaza cel mai mic numar de loc liber din intervalul disponibil
        if CAPACITATE_MAXIMA <= 0 or len(tabel.get_children()) >= CAPACITATE_MAXIMA:
            return None  # Nu permite depasirea capacitatii maxime curente

        locuri_ocupate = set()
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                _raw_loc, loc_text = extrage_numar_loc(valori[6])
                try:
                    loc_numar = int(loc_text)
                    if loc_numar > 0:
                        locuri_ocupate.add(loc_numar)
                except ValueError:
                    continue

        for loc in range(1, CAPACITATE_MAXIMA + 1):
            if loc not in locuri_ocupate:
                return loc
        return None  # Returneaza None daca nu mai sunt locuri libere

    def calculeaza_suma_masini_active():
        # Aduna suma curenta pentru toate vehiculele aflate in parcare
        total_activ = 0.0
        for rand in tabel.get_children():
            try:
                detalii = calculeaza_detalii_plata(rand)
                total_activ += detalii[7]
            except ValueError:
                continue
        return total_activ

    def actualizeaza_statistici():
        # Actualizeaza etichetele de status din partea de jos
        ocupate = len(tabel.get_children())
        libere = max(0, CAPACITATE_MAXIMA - ocupate)  # Nu permite afisarea unor locuri libere negative

        try:
            incasari_totale = date.calculeaza_incasari_totale()
            lbl_incasari_totale.config(
                text=f"Incasari totale: {incasari_totale:.2f} lei",
                fg="darkgreen"
            )
        except (PermissionError, OSError, csv.Error):
            lbl_incasari_totale.config(
                text="Incasari totale: eroare CSV",
                fg="#c0392b"
            )

        de_incasat_active = calculeaza_suma_masini_active()

        culoare_ocupate = "#c0392b" if ocupate > CAPACITATE_MAXIMA else "black"
        lbl_ocupate_val.config(text=f"Locuri ocupate: {ocupate} / {CAPACITATE_MAXIMA}", fg=culoare_ocupate)
        lbl_libere_val.config(text=f"Locuri libere: {libere}")
        lbl_de_incasat.config(text=f"Parcare activa: {de_incasat_active:.2f} lei")

    def actualizare_automata():
        # Recalculeaza automat sumele la fiecare 10 secunde
        actualizeaza_statistici()
        root.after(10000, actualizare_automata)

    def salveaza_raport_pdf():
        # Salveaza in fisier PDF ales de utilizator situatia curenta si istoricul incasarilor
        try:
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_CENTER
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        except ImportError:
            messagebox.showerror(
                "Biblioteca lipsa",
                "Pentru a salva in PDF, instaleaza reportlab:\npip install reportlab"
            )
            return

        # Citeste istoricul inainte de salvare ca sa nu genereze un raport gol la eroare CSV
        try:
            tranzactii = date.incarca_istoric_incasari()
        except (PermissionError, OSError, csv.Error) as e:
            messagebox.showerror(
                "Eroare la citire",
                f"Nu se poate citi fisierul istoric_incasari.csv:\n{e}\n"
                "Verificati daca fisierul este deschis in alta aplicatie."
            )
            return

        acum = datetime.now()
        cale_fisier = filedialog.asksaveasfilename(
            title="Salveaza raportul",
            defaultextension=".pdf",
            filetypes=[("Fisiere PDF", "*.pdf"), ("Toate fisierele", "*.*")],
            initialfile=f"raport_parcare_{acum.strftime('%d-%m-%Y_%H-%M')}.pdf"
        )
        if not cale_fisier:  # Opreste executia daca utilizatorul inchide fereastra de salvare
            return

        confirmare_reset = messagebox.askyesno(
            "Confirmare salvare raport",
            "Dupa salvarea raportului PDF, istoricul incasarilor va fi resetat la 0.00 lei.\n"
            "Vehiculele active raman neschimbate.\n\n"
            "Continui salvarea?"
        )
        if not confirmare_reset:
            return

        # Cautam un font din sistem care stie diacritice romanesti, altfel ramanem pe Helvetica
        font_normal = "Helvetica"
        font_bold = "Helvetica-Bold"
        fonturi_inregistrate = pdfmetrics.getRegisteredFontNames()
        if "FontRO" in fonturi_inregistrate and "FontRO-Bold" in fonturi_inregistrate:
            font_normal = "FontRO"
            font_bold = "FontRO-Bold"
        else:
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

        # Margini potrivite ca tabelele de 510 pt sa incapa corect pe pagina A4
        doc = SimpleDocTemplate(
            cale_fisier, pagesize=A4,
            leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40
        )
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

        def celula_antet(text):
            return Paragraph(escape(str(text)), stil_antet)

        def celula_text(text):
            return Paragraph(escape(str(text)), stil_celula)

        elemente = []

        elemente.append(Paragraph(f"Raport {TITLU_APLICATIE}", stil_titlu))
        elemente.append(Spacer(1, 10))

        # 1. Chenar separat pentru Data generarii si Ora generarii
        tabel_meta = Table(
            [
                [f"Data generarii: {acum.strftime('%d-%m-%Y')}", f"Ora generarii: {acum.strftime('%H:%M')}"]
            ],
            colWidths=[255, 255]
        )
        tabel_meta.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.75, colors.grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("FONTNAME", (0, 0), (-1, -1), font_bold),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elemente.append(tabel_meta)
        elemente.append(Spacer(1, 14))

        # 2. Tabelul principal cu masinile active
        elemente.append(Paragraph("Vehicule active in parcare", stil_sectiune))
        date_tabel = [[
            celula_antet("Nr. inmatriculare"),
            celula_antet("Tip vehicul"),
            celula_antet("Nume"),
            celula_antet("Prenume"),
            celula_antet("Ora intrare"),
            celula_antet("Data intrare"),
            celula_antet("Loc"),
            celula_antet("Suma"),
        ]]

        randuri_active = tabel.get_children()
        for rand in randuri_active:
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                nr, tip, nume, prenume, ora_in, data_in, loc = valori[:7]
                try:
                    detalii = calculeaza_detalii_plata(rand)
                    suma_curenta = f"{detalii[7]:.2f} lei"
                except ValueError:
                    suma_curenta = "0.00 lei (invalid)"
                date_tabel.append([
                    celula_text(nr),
                    celula_text(str(tip).capitalize()),
                    celula_text(nume),
                    celula_text(prenume),
                    celula_text(ora_in),
                    celula_text(data_in),
                    celula_text(loc),
                    celula_text(suma_curenta),
                ])

        if not randuri_active:  # Mesaj afisat daca nu exista inregistrari active
            date_tabel.append([celula_text("Nu exista vehicule active in parcare."), "", "", "", "", "", "", ""])

        # repeatRows repeta antetul daca tabelul trece pe pagina urmatoare
        tabel_pdf = Table(date_tabel, colWidths=[78, 60, 62, 82, 54, 62, 36, 76], repeatRows=1)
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
        if not randuri_active:
            stil_tabel.append(("SPAN", (0, 1), (-1, 1)))  # Uneste celulele pe randul de mesaj
        tabel_pdf.setStyle(TableStyle(stil_tabel))
        elemente.append(tabel_pdf)
        elemente.append(Spacer(1, 16))

        # 3. Tabelul cu tranzactiile finalizate din istoricul incasarilor
        elemente.append(Paragraph("Istoric tranzactii finalizate (incasari)", stil_sectiune))
        date_istoric = [[
            celula_antet("Nr. inmatriculare"),
            celula_antet("Tip vehicul"),
            celula_antet("Ora intrare"),
            celula_antet("Data intrare"),
            celula_antet("Ora iesire"),
            celula_antet("Data iesire"),
            celula_antet("Ore taxate"),
            celula_antet("Suma"),
        ]]

        incasari_totale = 0.0
        randuri_sume_invalide = 0
        for tr in tranzactii:
            nr_t, tip_t, ora_in_t, data_in_t, ora_out_t, data_out_t, ore_t, suma_t = tr
            try:
                suma_val = float(suma_t)
                incasari_totale += suma_val
                suma_fmt = f"{suma_val:.2f} lei"
            except ValueError:
                randuri_sume_invalide += 1
                suma_fmt = f"{suma_t} (invalid)"
            date_istoric.append([
                celula_text(nr_t),
                celula_text(str(tip_t).capitalize()),
                celula_text(ora_in_t),
                celula_text(data_in_t),
                celula_text(ora_out_t),
                celula_text(data_out_t),
                celula_text(ore_t),
                celula_text(suma_fmt),
            ])

        if not tranzactii:  # Mesaj afisat daca nu exista tranzactii finalizate
            date_istoric.append([celula_text("Nu exista tranzactii finalizate in istoric."), "", "", "", "", "", "", ""])

        tabel_istoric = Table(date_istoric, colWidths=[78, 60, 56, 62, 56, 62, 56, 80], repeatRows=1)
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
        if not tranzactii:
            stil_istoric.append(("SPAN", (0, 1), (-1, 1)))  # Uneste celulele pe randul de mesaj
        tabel_istoric.setStyle(TableStyle(stil_istoric))
        elemente.append(tabel_istoric)
        elemente.append(Spacer(1, 16))

        # 4. Chenar separat pentru statistici
        de_incasat_active = calculeaza_suma_masini_active()
        ocupate = len(randuri_active)
        libere = max(0, CAPACITATE_MAXIMA - ocupate)

        date_sumar = [
            [Paragraph(f"<b>Locuri ocupate:</b> {ocupate} / {CAPACITATE_MAXIMA}  |  <b>Locuri libere:</b> {libere}", stil_normal)],
            [Paragraph(f"<b>Tranzactii finalizate in raport:</b> {len(tranzactii)}", stil_normal)],
            [Paragraph(f"<b>Incasari totale:</b> {incasari_totale:.2f} lei", stil_normal)],
            [Paragraph(f"<b>Parcare activa:</b> {de_incasat_active:.2f} lei", stil_normal)],
        ]
        if randuri_sume_invalide > 0:
            date_sumar.append([
                Paragraph(
                    f"<b>Atentie:</b> {randuri_sume_invalide} rand(uri) cu suma invalida au fost excluse din total.",
                    stil_normal
                )
            ])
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
        elemente.append(tabel_sumar)

        try:
            doc.build(elemente)  # Genereaza si scrie documentul PDF pe disc
        except PermissionError:
            # Prindem eroarea in caz ca fisierul PDF este deja deschis in alt program
            messagebox.showerror(
                "Eroare la salvare",
                "Nu se poate salva raportul deoarece fisierul este deschis in alta aplicatie.\n"
                "Inchideti fisierul PDF si incercati din nou."
            )
            return
        except OSError as e:
            messagebox.showerror("Eroare la salvare", f"A aparut o eroare la scrierea fisierului PDF:\n{e}")
            return

        # Reseteaza doar incasarile totale dupa salvarea fisierului PDF
        try:
            date.reseteaza_istoric()
        except (PermissionError, OSError) as e:
            messagebox.showwarning(
                "Atentie",
                "Raportul PDF a fost salvat, dar istoricul incasarilor nu a putut fi resetat:\n"
                f"{e}\nInchideti fisierul istoric_incasari.csv daca este deschis in alta aplicatie."
            )
        actualizeaza_statistici()

    def deseneaza_harta(event=None):
        # Redeseneaza dinamic toate locurile pe canvas
        fereastra = stare_harta["fereastra"]
        canvas = stare_harta["canvas"]
        if not fereastra or not fereastra.winfo_exists() or not canvas:
            return

        # Dictionar care mapeaza fiecare loc valid la lista de vehicule de pe acel loc
        harta_locuri = {}
        vehicule_loc_invalid = []
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                raw_loc, loc_text = extrage_numar_loc(valori[6])
                try:
                    loc = int(loc_text)
                except ValueError:
                    vehicule_loc_invalid.append(f"{raw_loc or 'gol'} ({valori[0]})")
                    continue
                if loc <= 0:
                    vehicule_loc_invalid.append(f"{raw_loc} ({valori[0]})")
                    continue
                harta_locuri.setdefault(loc, []).append(
                    (str(valori[0]), str(valori[2]), str(valori[3]))
                )

        # Include si locurile ramase peste capacitatea curenta dupa micsorarea ei
        locuri_afisate = list(range(1, max(0, CAPACITATE_MAXIMA) + 1))
        locuri_peste_limita = sorted(loc for loc in harta_locuri if loc > CAPACITATE_MAXIMA)
        locuri_duplicate = sorted(loc for loc, lista in harta_locuri.items() if len(lista) > 1)
        locuri_afisate.extend(locuri_peste_limita)
        total_locuri_afisate = len(locuri_afisate)

        nr_ocupate = len(tabel.get_children())
        nr_libere = max(0, CAPACITATE_MAXIMA - nr_ocupate)

        stare_harta["lbl_ocupate"].config(text=f"Locuri ocupate: {nr_ocupate}")
        stare_harta["lbl_libere"].config(text=f"Locuri libere: {nr_libere}")

        mesaje_avertisment = []
        if locuri_peste_limita:
            lista_txt = ", ".join(f"P{loc}" for loc in locuri_peste_limita)
            mesaje_avertisment.append(
                f"Locuri peste capacitatea maxima ({CAPACITATE_MAXIMA}): {lista_txt}"
            )
        if locuri_duplicate:
            lista_dup = ", ".join(f"P{loc}" for loc in locuri_duplicate)
            mesaje_avertisment.append(f"Locuri duplicate in fisier: {lista_dup}")
        if vehicule_loc_invalid:
            lista_inv = ", ".join(vehicule_loc_invalid)
            mesaje_avertisment.append(f"Locuri invalide (neafisate pe harta): {lista_inv}")
        stare_harta["lbl_avertisment"].config(text="\n".join(mesaje_avertisment))

        canvas.delete("all")  # Sterge desenul anterior inainte de actualizare
        if total_locuri_afisate == 0:  # Evita impartirea la zero daca capacitatea este zero
            return

        # Alege un numar impar de coloane pentru aliniere simetrica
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

        latime_tinta = 880
        inaltime_tinta = 540
        spatiu_gap_x = 12 if coloane >= 7 else 22
        spatiu_gap_y = 10 if randuri >= 6 else 16
        margine = 20

        latime = max(78, min(115, (latime_tinta - 2 * margine - (coloane - 1) * spatiu_gap_x) // coloane))
        inaltime_baza = max(98, min(132, (inaltime_tinta - 2 * margine - (randuri - 1) * spatiu_gap_y) // randuri))

        # Imparte fiecare loc in trei sectiuni verticale, casuta nume se extinde dinamic la nevoie
        inaltime_loc_baza = int(inaltime_baza * 0.45)
        inaltime_nr_baza = int(inaltime_baza * 0.23)
        inaltime_nume_baza = inaltime_baza - inaltime_loc_baza - inaltime_nr_baza

        font_loc = 10 if latime >= 90 else 9
        font_nr = 8 if latime >= 90 else 7
        font_nume_size = 7
        fonturi_nume = {
            marime: tkfont.Font(family="Arial", size=marime, weight="bold")
            for marime in (6, 7)
        }

        def imparte_text_pe_latime(text, max_px, font_obj):
            # Imparte un camp (nume sau prenume) pe linii astfel incat sa incapa in casuta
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
                    # Daca un singur segment este mai lat decat casuta, il imparte pe caractere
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

        # Calculeaza inaltimea reala a casetei cu numele pentru fiecare rand in functie de cel mai lung text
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

                # Daca sunt multe linii, micsoram usor fontul pana la 6 inainte de a mari mult casuta
                if len(toate_linii) > 3 and marime > 6:
                    marime = 6
                    linii_nume = imparte_text_pe_latime(nume_p, max_latime_text, fonturi_nume[marime])
                    linii_prenume = imparte_text_pe_latime(prenume_p, max_latime_text, fonturi_nume[marime])
                    toate_linii = linii_nume + linii_prenume
            else:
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

        canvas.update_idletasks()
        cw = max(canvas.winfo_width(), latime_grila + 2 * margine)
        ch = max(canvas.winfo_height(), inaltime_grila + 2 * margine)

        offset_y = max(0, (ch - inaltime_grila) / 2) - margine  # Centreaza grila pe verticala

        for i, numar_loc in enumerate(locuri_afisate):
            rand = i // coloane
            col = i % coloane

            nr_pe_rand = min(coloane, total_locuri_afisate - rand * coloane)
            latime_rand = nr_pe_rand * latime + (nr_pe_rand - 1) * spatiu_gap_x
            offset_x_rand = (cw - latime_rand) / 2  # Centreaza fiecare rand pe orizontala

            x1 = offset_x_rand + col * spatiu_x
            y1 = offset_y + y_start_rand[rand]
            x2 = x1 + latime
            y2 = y1 + inaltime_loc_baza
            y3 = y2 + inaltime_nr_baza
            y4 = y3 + inaltimi_nume_rand[rand]

            este_ocupat = numar_loc in harta_locuri
            este_peste_limita = numar_loc > CAPACITATE_MAXIMA
            este_duplicat = este_ocupat and len(harta_locuri[numar_loc]) > 1
            if este_peste_limita and este_duplicat:
                culoare = "#d35400"  # Portocaliu inchis pentru loc peste capacitate si duplicat
                eticheta_loc = f"P{numar_loc}*!"
            elif este_peste_limita:
                culoare = "#d35400"  # Portocaliu inchis pentru loc peste capacitatea maxima
                eticheta_loc = f"P{numar_loc}*"
            elif este_duplicat:
                culoare = "#d35400"  # Portocaliu inchis pentru loc duplicat
                eticheta_loc = f"P{numar_loc}!"
            elif este_ocupat:
                culoare = "#e74c3c"  # Rosu pentru loc ocupat
                eticheta_loc = f"P{numar_loc}"
            else:
                culoare = "#3498db"  # Albastru pentru loc liber
                eticheta_loc = f"P{numar_loc}"

            # Deseneaza caseta superioara colorata cu eticheta locului
            canvas.create_rectangle(x1, y1, x2, y2, fill=culoare, outline="#333333", width=1.5)
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2,
                text=eticheta_loc, fill="white", font=("Arial", font_loc, "bold")
            )

            # Deseneaza casetele inferioare pentru detaliile vehiculului si ale proprietarului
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

        canvas.config(scrollregion=(0, 0, cw, max(ch, inaltime_grila + 2 * margine)))  # Actualizeaza zona de derulare

    def actualizeaza_harta_daca_deschisa():
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            deseneaza_harta()

    def incarca_date_initiale():
        # Reincarca datele din fisierul CSV si actualizeaza interfata
        try:
            masini_incarcate = date.incarca_masini_active()
        except (PermissionError, OSError, csv.Error) as e:
            messagebox.showerror(
                "Eroare la citire",
                f"Nu se poate citi fisierul parcare_activa.csv:\n{e}\n"
                "Verificati daca fisierul este deschis in alta aplicatie sau corupt."
            )
            actualizeaza_statistici()
            return

        tabel.delete(*tabel.get_children())
        locuri_vazute = set()
        locuri_peste_capacitate = set()
        locuri_duplicate = set()
        locuri_invalide = []
        numere_vazute = set()
        numere_duplicate = set()

        for masina in masini_incarcate:
            if len(masina) == 7:
                masina[0] = formateaza_numar_inmatriculare(masina[0])
                masina[1] = str(masina[1]).capitalize()
                masina[2] = date.formateaza_nume(str(masina[2])) if str(masina[2]).strip() else ""
                masina[3] = date.formateaza_prenume(str(masina[3])) or str(masina[3]).strip()
                raw_loc, loc_text = extrage_numar_loc(masina[6])
                if loc_text.lstrip("-").isdigit():
                    masina[6] = f"P{loc_text}"
                else:
                    masina[6] = raw_loc

                nr_norm = date.normalizeaza_numar_inmatriculare(masina[0])
                if nr_norm:
                    if nr_norm in numere_vazute:
                        numere_duplicate.add(masina[0])
                    numere_vazute.add(nr_norm)

                loc_eticheta_err = masina[6] if masina[6] else "gol"
                try:
                    loc_numar = int(loc_text)
                    if loc_numar <= 0:
                        locuri_invalide.append(f"{loc_eticheta_err} ({masina[0]})")
                    else:
                        if loc_numar in locuri_vazute:
                            locuri_duplicate.add(loc_numar)
                        locuri_vazute.add(loc_numar)
                        if loc_numar > CAPACITATE_MAXIMA:
                            locuri_peste_capacitate.add(loc_numar)
                except ValueError:
                    locuri_invalide.append(f"{loc_eticheta_err} ({masina[0]})")

                tabel.insert("", tk.END, values=masina)

        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

        # Grupeaza toate anomaliile detectate in fisierul CSV intrun singur avertisment
        avertismente = []
        if locuri_peste_capacitate:
            lista = ", ".join(f"P{loc}" for loc in sorted(locuri_peste_capacitate))
            avertismente.append(
                f"Locuri peste capacitatea maxima ({CAPACITATE_MAXIMA}): {lista} (apar cu portocaliu pe harta)."
            )
        if locuri_duplicate:
            lista = ", ".join(f"P{loc}" for loc in sorted(locuri_duplicate))
            avertismente.append(
                f"Locuri duplicate atribuite mai multor vehicule: {lista} (apar cu portocaliu pe harta)."
            )
        if locuri_invalide:
            lista = ", ".join(locuri_invalide)
            avertismente.append(
                f"Locuri invalide (raman in tabel, dar nu apar pe harta): {lista}."
            )
        if numere_duplicate:
            lista = ", ".join(sorted(numere_duplicate))
            avertismente.append(
                f"Numere de inmatriculare duplicate in fisier: {lista}."
            )

        if avertismente:
            mesaj_avert = "Probleme detectate in parcare_activa.csv:\n\n" + "\n".join(avertismente)
            root.after(
                150,
                lambda txt=mesaj_avert: messagebox.showwarning("Atentie la datele CSV", txt)
            )

    def intrare_masina():
        # Preia si valideaza datele introduse de utilizator
        nr_raw = e_nr.get().strip().upper()
        tip = cb_tip.get().capitalize()
        nume_raw = e_nume.get().strip()
        prenume_raw = e_prenume.get().strip()

        if not nr_raw:
            messagebox.showwarning("Atentie", "Introduceti numarul de inmatriculare!")
            return

        if not date.valideaza_numar_inmatriculare(nr_raw):
            messagebox.showerror("Numar invalid", "Formatul numarului de inmatriculare este invalid!")
            return

        nr = formateaza_numar_inmatriculare(nr_raw)

        if not nume_raw:
            messagebox.showerror("Camp gol", "Campul pentru nume este gol!")
            return

        if not date.valideaza_nume_sau_prenume(nume_raw, max_cuvinte=1):
            messagebox.showwarning(
                "Atentie",
                "Introduceti un nume valid (un singur cuvant, doar litere, fara cratime la capete)!"
            )
            return

        if not prenume_raw:
            messagebox.showerror("Camp gol", "Campul pentru prenume este gol!")
            return

        if not date.valideaza_nume_sau_prenume(prenume_raw, max_cuvinte=3):
            messagebox.showwarning(
                "Atentie",
                "Introduceti un prenume valid (1 pana la 3 cuvinte, doar litere, fara cratime la capete)!"
            )
            return

        nume = date.formateaza_nume(nume_raw)
        prenume = date.formateaza_prenume(prenume_raw)
        if prenume is None:
            messagebox.showwarning("Atentie", "Introduceti un prenume valid!")
            return

        # Verifica duplicatele inainte de capacitate si separa cazul cand coincide si persoana
        nr_normalizat = date.normalizeaza_numar_inmatriculare(nr)
        prenume_comparare = re.sub(r"[\s\-]+", "-", prenume.lower())
        loc_duplicat_nr = None
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            nr_ex = date.normalizeaza_numar_inmatriculare(str(valori[0]))
            if nr_ex == nr_normalizat:
                nume_ex = date.formateaza_nume(str(valori[2])).lower()
                prenume_ex = re.sub(r"[\s\-]+", "-", str(valori[3]).strip().lower())
                if nume_ex == nume.lower() and prenume_ex == prenume_comparare:
                    tip_ex = str(valori[1]).strip().capitalize()
                    detaliu_tip = f"\nTip vehicul inregistrat: {tip_ex}." if tip_ex != tip else ""
                    messagebox.showwarning(
                        "Atentie",
                        f"Atat numarul de inmatriculare {nr}, cat si persoana {nume} {prenume} "
                        f"au fost deja introduse (locul {valori[6]})!{detaliu_tip}"
                    )
                    return
                if loc_duplicat_nr is None:
                    loc_duplicat_nr = valori[6]

        if loc_duplicat_nr is not None:
            messagebox.showwarning(
                "Atentie",
                f"Numarul de inmatriculare {nr} a fost deja introdus (locul {loc_duplicat_nr})!"
            )
            return

        loc_liber = gaseste_primul_loc_liber()
        if loc_liber is None:
            messagebox.showerror("Parcare plina", "Nu mai exista locuri disponibile in parcare!")
            return

        confirmare = messagebox.askyesno(
            "Confirmare intrare",
            f"Confirmi intrarea vehiculului {nr} ({tip})?\n"
            f"Proprietar: {nume} {prenume}\n"
            f"Loc alocat: P{loc_liber}"
        )
        if not confirmare:
            return

        acum = datetime.now()
        ora_intrare = acum.strftime(FORMAT_ORA)
        data_intrare = acum.strftime(FORMAT_DATA)

        rand_nou = [nr, tip, nume, prenume, ora_intrare, data_intrare, f"P{loc_liber}"]
        masini_noi = [list(tabel.item(rand)["values"]) for rand in tabel.get_children()] + [rand_nou]
        try:
            date.salveaza_masini_active(masini_noi)
        except (PermissionError, OSError) as e:
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate salva vehiculul in parcare_activa.csv:\n{e}\n"
                "Verificati daca fisierul este deschis in alta aplicatie."
            )
            return

        tabel.insert("", tk.END, values=rand_nou)
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

        # Goleste campurile de introducere dupa adaugare
        e_nr.delete(0, tk.END)
        e_nume.delete(0, tk.END)
        e_prenume.delete(0, tk.END)

    def iesire_masina():
        # Proceseaza iesirea randului selectat din tabel
        selectat = tabel.selection()
        if not selectat:
            messagebox.showwarning(
                "Atentie",
                "Selectati un vehicul din tabel pentru a inregistra iesirea!"
            )
            return

        try:
            (
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
            ) = calculeaza_detalii_plata(selectat[0])
        except ValueError:
            messagebox.showerror("Eroare", "Formatul orei sau datei de intrare este invalid!")
            return

        eticheta_ora = "ora" if ore_taxate == 1 else "ore"
        confirmare = messagebox.askyesno(
            "Confirmare iesire",
            f"Confirmi iesirea vehiculului {nr}?\n"
            f"Durata taxata: {ore_taxate} {eticheta_ora}\n"
            f"Suma de plata: {suma_plata:.2f} lei"
        )
        if not confirmare:
            return

        # Salveaza intai noua lista activa si scrie in istoric, cu restaurare la eroare
        masini_vechi = [list(tabel.item(rand)["values"]) for rand in tabel.get_children()]
        masini_noi = [
            list(tabel.item(rand)["values"])
            for rand in tabel.get_children()
            if rand != selectat[0]
        ]

        try:
            date.salveaza_masini_active(masini_noi)
        except (PermissionError, OSError) as e:
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate actualiza fisierul parcare_activa.csv:\n{e}\n"
                "Verificati daca fisierul este deschis in alta aplicatie."
            )
            return

        try:
            date.adauga_in_istoric(
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
            )
        except (PermissionError, OSError) as e:
            try:
                date.salveaza_masini_active(masini_vechi)
            except (PermissionError, OSError):
                messagebox.showerror(
                    "Eroare critica la salvare",
                    f"Nu s-a putut scrie in istoric_incasari.csv ({e}) si nici "
                    "restaura parcare_activa.csv.\nVerificati fisierele CSV."
                )
                return
            messagebox.showerror(
                "Eroare la salvare",
                f"Nu se poate scrie tranzactia in istoric_incasari.csv:\n{e}\n"
                "Vehiculul a ramas in parcare."
            )
            return

        tabel.delete(selectat[0])
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def arata_harta_parcare():
        # Deschide fereastra cu harta sau o aduce in fata daca exista deja
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            stare_harta["fereastra"].lift()
            deseneaza_harta()
            return

        fereastra_harta = tk.Toplevel(root)
        fereastra_harta.title("Harta parcare - Status locuri")
        fereastra_harta.geometry("940x700")
        fereastra_harta.minsize(600, 380)

        def la_inchidere():  # Curata referintele la inchiderea ferestrei
            stare_harta["fereastra"] = None
            stare_harta["canvas"] = None
            stare_harta["lbl_ocupate"] = None
            stare_harta["lbl_libere"] = None
            stare_harta["lbl_avertisment"] = None
            fereastra_harta.destroy()

        fereastra_harta.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(fereastra_harta, text="Parcare", font=("Arial", 16, "bold")).pack(pady=(10, 4))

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

        cadru_canvas = tk.Frame(fereastra_harta)
        cadru_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        canvas = tk.Canvas(cadru_canvas, bg="white", highlightthickness=1, highlightbackground="#cccccc")
        scroll_y = ttk.Scrollbar(cadru_canvas, orient=tk.VERTICAL, command=canvas.yview)
        scroll_x = ttk.Scrollbar(cadru_canvas, orient=tk.HORIZONTAL, command=canvas.xview)
        canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        cadru_legenda = tk.Frame(fereastra_harta)
        cadru_legenda.pack(pady=8)

        tk.Label(cadru_legenda, text="  ", bg="#3498db", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Loc liber", font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 20))

        tk.Label(cadru_legenda, text="  ", bg="#e74c3c", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Loc ocupat", font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 20))

        tk.Label(cadru_legenda, text="  ", bg="#d35400", relief="solid", borderwidth=1).pack(side=tk.LEFT, padx=(0, 5))
        tk.Label(cadru_legenda, text="Peste capacitate / duplicat", font=("Arial", 10)).pack(side=tk.LEFT)

        stare_harta["fereastra"] = fereastra_harta
        stare_harta["canvas"] = canvas
        stare_harta["lbl_ocupate"] = lbl_ocupate
        stare_harta["lbl_libere"] = lbl_libere
        stare_harta["lbl_avertisment"] = lbl_avertisment

        canvas.bind("<Configure>", deseneaza_harta)  # Redeseneaza automat la redimensionare
        deseneaza_harta()

    def deschide_manual_ajutor():
        # Deschide fereastra cu manualul intern de utilizare
        if stare_ajutor["fereastra"] and stare_ajutor["fereastra"].winfo_exists():
            stare_ajutor["fereastra"].lift()
            return

        fereastra_ajutor = tk.Toplevel(root)
        fereastra_ajutor.title("Ajutor - Manual de utilizare")
        fereastra_ajutor.geometry("620x500")
        fereastra_ajutor.minsize(500, 380)

        def la_inchidere():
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

        continut = [
            ("titlu", "1. Pașii de bază (Intrare și Ieșire vehicule)\n"),
            ("normal", (
                "• Pentru a înregistra o mașină: completează numărul de înmatriculare, tipul vehiculului, "
                "numele și prenumele și apasă „Intrare masina”. Confirmarea afișează numărul, tipul, proprietarul și locul alocat.\n"
                "• Pentru a scoate o mașină: selectează rândul din tabel și apasă „Iesire masina si achitarea platii”.\n"
                "• În fereastra de confirmare la ieșire sunt afișate numărul de înmatriculare, durata taxată și suma de plată.\n"
                "• Pentru reîncărcarea manuală a datelor din CSV se folosește Fișier → Actualizează.\n"
            )),
            ("titlu", "2. Reguli, validări și tarife orare\n"),
            ("normal", (
                "• Formatul numărului: 1–2 litere, 1–3 cifre (nu toate zero), 1–3 litere (ex: B111POP sau B-111-POP devin B 111 POP).\n"
                "• Nu se permite parcarea simultană a aceluiași număr de înmatriculare (indiferent de tipul vehiculului). "
                "Dacă coincid și numele și prenumele, mesajul indică atât numărul cât și persoana; altfel indică doar numărul.\n"
                "• Numele acceptă un singur cuvânt; prenumele acceptă 1–3 cuvinte (doar litere, fără cratime la capete sau duble).\n"
                "• Tarife: Autoturism 5.00 lei/oră, Motocicletă 3.00 lei/oră, Dubă 8.00 lei/oră (rotunjit în sus, minim o oră).\n"
            )),
            ("titlu", "3. Raport PDF și istoric încasări\n"),
            ("normal", (
                "• Din Fișier → Salvează raport se generează un PDF cu vehiculele active și istoricul tranzacțiilor finalizate.\n"
                "• Înainte de salvare se cere confirmarea pentru resetarea automată a încasărilor la 0.00 lei.\n"
                "• Vehiculele aflate în parcare nu sunt afectate la salvarea raportului.\n"
            )),
        ]
        for tag, paragraf in continut:
            text_ajutor.insert(tk.END, paragraf, tag)
        text_ajutor.config(state=tk.DISABLED)  # Dezactiveaza editarea textului de catre utilizator

        tk.Button(fereastra_ajutor, text="Închide", command=la_inchidere, width=14, bg="#e0e0e0").pack(pady=(4, 12))
        stare_ajutor["fereastra"] = fereastra_ajutor

    def despre():
        # Deschide fereastra cu informatii despre aplicatie
        if stare_despre["fereastra"] and stare_despre["fereastra"].winfo_exists():
            stare_despre["fereastra"].lift()
            return

        fereastra_despre = tk.Toplevel(root)
        fereastra_despre.title("Despre")
        fereastra_despre.geometry("420x210")
        fereastra_despre.resizable(False, False)

        def la_inchidere():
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
        # Reda sunetul de avertizare si afiseaza mesajul implicit Windows de confirmare
        if winsound is not None:
            try:
                winsound.MessageBeep(winsound.MB_ICONWARNING)
            except Exception:
                root.bell()
        else:
            root.bell()

        if messagebox.askyesno("Confirmare iesire", "Esti sigur ca vrei sa inchizi aplicatia?"):
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", confirma_iesire)

    # MENIU
    meniu = tk.Menu(root)

    m_fisier = tk.Menu(meniu, tearoff=0)
    m_fisier.add_command(label="Salvează raport", command=salveaza_raport_pdf)
    m_fisier.add_command(label="Actualizează", command=incarca_date_initiale)
    m_fisier.add_separator()
    m_fisier.add_command(label="Ieșire", command=confirma_iesire)
    meniu.add_cascade(label="Fișier", menu=m_fisier)

    m_ajutor = tk.Menu(meniu, tearoff=0)
    m_ajutor.add_command(label="Manual de utilizare", command=deschide_manual_ajutor)
    m_ajutor.add_separator()
    m_ajutor.add_command(label="Despre", command=despre)
    meniu.add_cascade(label="Ajutor", menu=m_ajutor)

    root.config(menu=meniu)  # Ataseaza bara de meniu la fereastra principala

    # ZONA 1: INTRARE MASINA
    cadru_intrare = tk.LabelFrame(root, text="Inregistrare intrare vehicul", padx=10, pady=10)
    cadru_intrare.pack(fill=tk.X, padx=10, pady=8)

    tk.Label(cadru_intrare, text="Numar inmatriculare:").grid(row=0, column=0, sticky="w", padx=4, pady=2)
    e_nr = tk.Entry(cadru_intrare, width=22)
    e_nr.grid(row=0, column=1, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Tip vehicul:").grid(row=0, column=2, sticky="w", padx=4, pady=2)
    cb_tip = ttk.Combobox(
        cadru_intrare,
        values=[tip.capitalize() for tip in TARIFE_ORARE.keys()],
        state="readonly",  # Permite doar alegerea din lista predefinita
        width=19
    )
    cb_tip.current(0)  # Selecteaza implicit prima optiune
    cb_tip.grid(row=0, column=3, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Nume:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
    e_nume = tk.Entry(cadru_intrare, width=22)
    e_nume.grid(row=1, column=1, padx=4, pady=4)

    tk.Label(cadru_intrare, text="Prenume:").grid(row=1, column=2, sticky="w", padx=4, pady=4)
    e_prenume = tk.Entry(cadru_intrare, width=22)
    e_prenume.grid(row=1, column=3, padx=4, pady=4)

    tk.Button(
        cadru_intrare, text="Intrare masina", command=intrare_masina, bg="lightgreen", width=16, height=2
    ).grid(row=0, column=4, rowspan=2, padx=14)

    # ZONA 2: TABEL MASINI ACTIVE
    cadru_tabel = tk.Frame(root)
    cadru_tabel.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    tabel = ttk.Treeview(
        cadru_tabel,
        columns=("nr", "tip", "nume", "prenume", "ora_intrare", "data_intrare", "loc"),
        show="headings",  # Afiseaza doar capetele de tabel
        selectmode="browse",  # Previne selectarea simultana a mai multor randuri
        height=12
    )
    tabel.heading("nr", text="Numar inmatriculare")
    tabel.heading("tip", text="Tip vehicul")
    tabel.heading("nume", text="Nume")
    tabel.heading("prenume", text="Prenume")
    tabel.heading("ora_intrare", text="Ora intrarii")
    tabel.heading("data_intrare", text="Data intrarii")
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
    tabel.configure(yscroll=scrollbar.set)  # Leaga bara de derulare de tabel
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # ZONA 3: IESIRE, HARTA SI STATISTICI (TIP TABEL)
    cadru_jos = tk.Frame(root, padx=10, pady=10)
    cadru_jos.pack(fill=tk.X)

    tk.Button(
        cadru_jos, text="Iesire masina si \n achitarea platii", command=iesire_masina, bg="#ffcccc", width=20, height=2
    ).pack(side=tk.LEFT)

    tk.Button(
        cadru_jos, text="Harta parcare", command=arata_harta_parcare, bg="#cce5ff", width=20, height=2
    ).pack(side=tk.LEFT, padx=12)

    cadru_stats = tk.Frame(cadru_jos, bg="black")  # Fundal negru pentru conturul celulelor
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

    incarca_date_initiale()  # Incarca datele salvate si actualizeaza statisticile
    root.after(10000, actualizare_automata)  # Programeaza prima actualizare automata dupa 10 secunde

    return root