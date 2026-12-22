import math  # Pentru rotunjirea in sus la calculul orelor si al randurilor de pe harta
from datetime import datetime  # Pentru ora si data curenta si calculul duratei
import tkinter as tk  # Biblioteca principala pentru ferestre si elemente grafice
from tkinter import ttk, messagebox, filedialog  # Widget-uri moderne, mesaje pop-up si ferestre de salvare
import winsound  # Pentru sunetul de avertizare pe Windows
import date  # Conectam modulul nostru date.py

# Setari generale ale parcarii - capacitatea maxima a parcarii se poate schimba
CAPACITATE_MAXIMA = 20
TARIFE_ORARE = {
    "autoturism": 5.0,
    "motocicleta": 3.0,
    "duba": 8.0
}
FORMAT_ORA = "%H:%M"
FORMAT_DATA = "%d-%m-%Y"
FORMAT_COMPLET = "%d-%m-%Y %H:%M"


def creeaza_aplicatie():
    # Construieste fereastra principala a aplicatiei de gestiune a parcarii
    root = tk.Tk()
    root.title("Gestiunea unei parcari")  # Titlul ferestrei principale
    root.geometry("980x620")  # Dimensiunea ferestrei la pornire
    root.minsize(880, 520)  # Dimensiunea minima permisa

    # Referinte catre ferestrele secundare pentru a nu se deschide duplicat
    stare_harta = {
        "fereastra": None,
        "canvas": None,
        "lbl_ocupate": None,
        "lbl_libere": None,
    }
    stare_ajutor = {
        "fereastra": None
    }
    stare_despre = {
        "fereastra": None
    }

    # ---------------- FUNCTII INTERNE ----------------

    def calculeaza_detalii_plata(rand_id):
        # Calculeaza durata de stationare si suma de plata pentru randul selectat
        nr, tip, _nume, _prenume, ora_intrare_str, data_intrare_str, _loc = tabel.item(rand_id)["values"]
        tip_afisat = str(tip).capitalize()

        ora_iesire_dt = datetime.now()  # Momentul curent este tratat ca ora iesirii
        ora_iesire_str = ora_iesire_dt.strftime(FORMAT_ORA)
        data_iesire_str = ora_iesire_dt.strftime(FORMAT_DATA)

        # Transforma data si ora intrarii in format datetime pentru a face diferenta
        ora_intrare_dt = datetime.strptime(f"{data_intrare_str} {ora_intrare_str}", FORMAT_COMPLET)
        secunde = max(0, (ora_iesire_dt - ora_intrare_dt).total_seconds())
        minute = max(1, int(secunde // 60))
        ore_taxate = max(1, math.ceil(secunde / 3600))  # Rotunjeste in sus la ora intreaga, minim o ora
        tarif_ora = TARIFE_ORARE.get(str(tip).lower(), 5.0)
        suma_plata = ore_taxate * tarif_ora

        return (
            nr, tip_afisat, ora_intrare_str, data_intrare_str,
            ora_iesire_str, data_iesire_str, minute, ore_taxate, tarif_ora, suma_plata
        )

    def gaseste_primul_loc_liber():
        # Returneaza cel mai mic numar de loc liber din intervalul disponibil
        locuri_ocupate = set()
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                try:
                    loc_numar = int(str(valori[6]).upper().replace("P", "").strip())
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
                total_activ += detalii[9]
            except ValueError:
                continue
        return total_activ

    def actualizeaza_statistici():
        # Actualizeaza etichetele de status din partea de jos
        ocupate = len(tabel.get_children())
        libere = CAPACITATE_MAXIMA - ocupate

        incasari_totale = date.calculeaza_incasari_totale()
        de_incasat_active = calculeaza_suma_masini_active()

        lbl_ocupate_val.config(text=f"Locuri ocupate: {ocupate} / {CAPACITATE_MAXIMA}")
        lbl_libere_val.config(text=f"Locuri libere: {libere}")
        lbl_incasari_totale.config(text=f"Incasari totale: {incasari_totale:.2f} lei")
        lbl_de_incasat.config(text=f"Parcare activa: {de_incasat_active:.2f} lei")

    def actualizare_automata():
        # Recalculeaza automat sumele la fiecare 10 secunde
        actualizeaza_statistici()
        root.after(10000, actualizare_automata)

    def salveaza_raport_pdf():
        # Salveaza intr-un fisier PDF ales de utilizator situatia curenta
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        except ImportError:
            messagebox.showerror(
                "Biblioteca lipsa",
                "Pentru a salva in PDF, instaleaza reportlab:\npip install reportlab"
            )
            return

        acum = datetime.now()
        cale_fisier = filedialog.asksaveasfilename(
            title="Salveaza datele parcarii (PDF)",
            defaultextension=".pdf",
            filetypes=[("Fisiere PDF", "*.pdf"), ("Toate fisierele", "*.*")],
            initialfile=f"raport_parcare_{acum.strftime('%d-%m-%Y_%H-%M')}.pdf"
        )
        if not cale_fisier:  # Opreste executia daca utilizatorul inchide fereastra de salvare
            return

        doc = SimpleDocTemplate(cale_fisier, pagesize=A4)
        stiluri = getSampleStyleSheet()
        elemente = []

        elemente.append(Paragraph("Raport Gestiune Parcare", stiluri["Title"]))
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
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elemente.append(tabel_meta)
        elemente.append(Spacer(1, 14))

        # 2. Tabelul principal cu masinile active
        date_tabel = [[
            "Nr. inmatriculare", "Tip vehicul", "Nume", "Prenume",
            "Ora intrare", "Data intrare", "Loc", "Suma"
        ]]

        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                nr, tip, nume, prenume, ora_in, data_in, loc = valori[:7]
                try:
                    detalii = calculeaza_detalii_plata(rand)
                    suma_curenta = f"{detalii[9]:.2f} lei"
                except ValueError:
                    suma_curenta = "0.00 lei"
                date_tabel.append([
                    str(nr), str(tip).capitalize(), str(nume), str(prenume),
                    str(ora_in), str(data_in), str(loc), suma_curenta
                ])

        if len(date_tabel) == 1:  # Mesaj afisat daca nu exista inregistrari active
            date_tabel.append(["Nu exista vehicule active in parcare.", "", "", "", "", "", "", ""])

        tabel_pdf = Table(date_tabel, colWidths=[80, 62, 64, 84, 56, 64, 34, 66])
        stil_tabel = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2980b9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.5),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.75, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f4")]),
            ("FONTSIZE", (0, 1), (-1, -1), 7.5),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]
        if len(tabel.get_children()) == 0:
            stil_tabel.append(("SPAN", (0, 1), (-1, 1)))  # Uneste celulele pe randul de mesaj
        tabel_pdf.setStyle(TableStyle(stil_tabel))
        elemente.append(tabel_pdf)

        elemente.append(Spacer(1, 16))

        # 3. Chenar separat pentru statistici
        incasari_totale = date.calculeaza_incasari_totale()
        de_incasat_active = calculeaza_suma_masini_active()
        ocupate = len(tabel.get_children())

        date_sumar = [
            [Paragraph(f"<b>Locuri ocupate:</b> {ocupate} / {CAPACITATE_MAXIMA}  |  <b>Locuri libere:</b> {CAPACITATE_MAXIMA - ocupate}", stiluri["Normal"])],
            [Paragraph(f"<b>Incasari totale:</b> {incasari_totale:.2f} lei", stiluri["Normal"])],
            [Paragraph(f"<b>Parcare activa:</b> {de_incasat_active:.2f} lei", stiluri["Normal"])],
        ]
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

        doc.build(elemente)  # Genereaza si scrie documentul PDF pe disc

        # Reseteaza doar incasarile totale dupa salvarea PDF-ului
        date.reseteaza_istoric()
        actualizeaza_statistici()

    def deseneaza_harta(event=None):
        # Redeseneaza dinamic toate locurile pe canvas
        fereastra = stare_harta["fereastra"]
        canvas = stare_harta["canvas"]
        if not fereastra or not fereastra.winfo_exists() or not canvas:
            return

        # Dictionar care mapeaza fiecare loc ocupat la datele sale
        harta_locuri = {}
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 7:
                try:
                    loc = int(str(valori[6]).upper().replace("P", "").strip())
                    harta_locuri[loc] = (str(valori[0]), str(valori[2]), str(valori[3]))
                except ValueError:
                    continue

        nr_ocupate = len(harta_locuri)
        nr_libere = CAPACITATE_MAXIMA - nr_ocupate

        stare_harta["lbl_ocupate"].config(text=f"Locuri ocupate: {nr_ocupate}")
        stare_harta["lbl_libere"].config(text=f"Locuri libere: {nr_libere}")

        canvas.delete("all")  # Sterge desenul anterior inainte de actualizare

        # Alege un numar impar de coloane pentru aliniere simetrica
        if CAPACITATE_MAXIMA <= 5:
            coloane = max(1, CAPACITATE_MAXIMA)
        elif CAPACITATE_MAXIMA <= 25:
            coloane = 5
        elif CAPACITATE_MAXIMA <= 49:
            coloane = 7
        else:
            coloane = math.ceil(math.sqrt(CAPACITATE_MAXIMA))
            if coloane % 2 == 0:
                coloane += 1

        randuri = math.ceil(CAPACITATE_MAXIMA / coloane)

        latime_tinta = 880
        inaltime_tinta = 540
        spatiu_gap_x = 12 if coloane >= 7 else 22
        spatiu_gap_y = 10 if randuri >= 6 else 16
        margine = 20

        latime = max(78, min(115, (latime_tinta - 2 * margine - (coloane - 1) * spatiu_gap_x) // coloane))
        inaltime_totala = max(98, min(132, (inaltime_tinta - 2 * margine - (randuri - 1) * spatiu_gap_y) // randuri))

        # Imparte fiecare loc in trei sectiuni verticale
        inaltime_loc = int(inaltime_totala * 0.45)
        inaltime_nr = int(inaltime_totala * 0.23)
        inaltime_nume = inaltime_totala - inaltime_loc - inaltime_nr

        spatiu_x = latime + spatiu_gap_x
        spatiu_y = inaltime_totala + spatiu_gap_y

        latime_grila = coloane * latime + (coloane - 1) * spatiu_gap_x
        inaltime_grila = randuri * inaltime_totala + (randuri - 1) * spatiu_gap_y

        canvas.update_idletasks()
        cw = max(canvas.winfo_width(), latime_grila + 2 * margine)
        ch = max(canvas.winfo_height(), inaltime_grila + 2 * margine)

        offset_y = (ch - inaltime_grila) / 2  # Centreaza grila pe verticala

        font_loc = 10 if latime >= 90 else 9
        font_nr = 8 if latime >= 90 else 7
        font_nume = 7

        for i in range(CAPACITATE_MAXIMA):
            numar_loc = i + 1
            rand = i // coloane
            col = i % coloane

            nr_pe_rand = min(coloane, CAPACITATE_MAXIMA - rand * coloane)
            latime_rand = nr_pe_rand * latime + (nr_pe_rand - 1) * spatiu_gap_x
            offset_x_rand = (cw - latime_rand) / 2  # Centreaza fiecare rand pe orizontala

            x1 = offset_x_rand + col * spatiu_x
            y1 = offset_y + rand * spatiu_y
            x2 = x1 + latime
            y2 = y1 + inaltime_loc
            y3 = y2 + inaltime_nr
            y4 = y3 + inaltime_nume

            este_ocupat = numar_loc in harta_locuri
            culoare = "#e74c3c" if este_ocupat else "#3498db"  # Rosu pentru ocupat, albastru pentru liber

            # Deseneaza caseta superioara colorata cu eticheta locului
            canvas.create_rectangle(x1, y1, x2, y2, fill=culoare, outline="#333333", width=1.5)
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2,
                text=f"P{numar_loc}", fill="white", font=("Arial", font_loc, "bold")
            )

            # Deseneaza casetele inferioare pentru detaliile vehiculului si ale proprietarului
            canvas.create_rectangle(x1, y2, x2, y3, fill="#ffffff", outline="#333333", width=1.5)
            canvas.create_rectangle(x1, y3, x2, y4, fill="#f1f5f9", outline="#333333", width=1.5)

            if este_ocupat:
                nr_auto, nume_p, prenume_p = harta_locuri[numar_loc]
                canvas.create_text(
                    (x1 + x2) / 2, (y2 + y3) / 2,
                    text=nr_auto, fill="#111111", font=("Arial", font_nr, "bold")
                )
                text_persoana = f"{nume_p}\n{prenume_p}".strip()
                canvas.create_text(
                    (x1 + x2) / 2, (y3 + y4) / 2,
                    text=text_persoana, fill="#1e293b", font=("Arial", font_nume, "bold"),
                    justify="center"
                )

        canvas.config(scrollregion=(0, 0, cw, ch))  # Actualizeaza zona de derulare

    def actualizeaza_harta_daca_deschisa():
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            deseneaza_harta()

    def salveaza_stare_tabel():
        # Trimite toate randurile curente din tabel catre modulul de fisiere
        masini = [list(tabel.item(rand)["values"]) for rand in tabel.get_children()]
        date.salveaza_masini_active(masini)

    def incarca_date_initiale():
        # Reincarca datele din fisierul CSV si actualizeaza interfata
        tabel.delete(*tabel.get_children())
        for masina in date.incarca_masini_active():
            if len(masina) == 7:
                masina[1] = str(masina[1]).capitalize()
                masina[2] = date.formateaza_nume(str(masina[2])) if str(masina[2]).strip() else ""
                masina[3] = date.formateaza_prenume(str(masina[3])) or ""
                loc_text = str(masina[6]).upper().replace("P", "").strip()
                masina[6] = f"P{loc_text}"
                tabel.insert("", tk.END, values=masina)
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def intrare_masina():
        # Preia si valideaza datele introduse de utilizator
        nr = e_nr.get().strip().upper()
        tip = cb_tip.get().capitalize()
        nume_raw = e_nume.get().strip()
        prenume_raw = e_prenume.get().strip()

        if not nr:
            messagebox.showwarning("Atentie", "Introduceti numarul de inmatriculare!")
            return

        if not date.valideaza_numar_inmatriculare(nr):
            messagebox.showerror("Numar invalid", "Formatul numarului de inmatriculare este invalid!")
            return

        if not nume_raw:
            messagebox.showerror("Camp gol", "Campul pentru nume este gol!")
            return

        if not date.valideaza_nume_sau_prenume(nume_raw, max_cuvinte=1):
            messagebox.showwarning("Atentie", "Introduceti un nume valid!")
            return

        if not prenume_raw:
            messagebox.showerror("Camp gol", "Campul pentru prenume este gol!")
            return

        if not date.valideaza_nume_sau_prenume(prenume_raw, max_cuvinte=3):
            messagebox.showwarning("Atentie", "Introduceti un prenume valid!")
            return

        nume = date.formateaza_nume(nume_raw)
        prenume = date.formateaza_prenume(prenume_raw)

        loc_liber = gaseste_primul_loc_liber()
        if loc_liber is None:
            messagebox.showerror("Parcare plina", "Nu mai exista locuri disponibile in parcare!")
            return

        for rand in tabel.get_children():  # Previne inregistrarea dubla cu aceleasi date
            valori = tabel.item(rand)["values"]
            nr_ex = str(valori[0]).strip().upper()
            tip_ex = str(valori[1]).strip().lower()
            nume_ex = str(valori[2]).strip().lower()
            prenume_ex = str(valori[3]).strip().lower()

            if (
                nr_ex == nr
                and tip_ex == tip.lower()
                and nume_ex == nume.lower()
                and prenume_ex == prenume.lower()
            ):
                messagebox.showwarning("Atentie", "Persoana asta este deja introdusa!")
                return

        confirmare = messagebox.askyesno(
            "Confirmare intrare",
            f"Confirmi intrarea persoanei?"
        )
        if not confirmare:
            return

        acum = datetime.now()
        ora_intrare = acum.strftime(FORMAT_ORA)
        data_intrare = acum.strftime(FORMAT_DATA)

        tabel.insert("", tk.END, values=(nr, tip, nume, prenume, ora_intrare, data_intrare, f"P{loc_liber}"))
        salveaza_stare_tabel()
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
            return

        try:
            (
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, minute, ore_taxate, tarif_ora, suma_plata
            ) = calculeaza_detalii_plata(selectat[0])
        except ValueError:
            messagebox.showerror("Eroare", "Formatul orei sau datei de intrare este invalid!")
            return

        confirmare = messagebox.askyesno(
            "Confirmare iesire",
            f"Confirmi iesirea?"
        )
        if not confirmare:
            return

        tabel.delete(selectat[0])
        salveaza_stare_tabel()
        date.adauga_in_istoric(
            nr, tip, ora_intrare_str, data_intrare_str,
            ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
        )
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def arata_harta_parcare():
        # Deschide fereastra cu harta sau o aduce in prim-plan daca exista deja
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            stare_harta["fereastra"].lift()
            deseneaza_harta()
            return

        fereastra_harta = tk.Toplevel(root)
        fereastra_harta.title("Harta parcare - Status locuri")
        fereastra_harta.geometry("940x680")
        fereastra_harta.minsize(600, 380)

        def la_inchidere():  # Curata referintele la inchiderea ferestrei
            stare_harta["fereastra"] = None
            stare_harta["canvas"] = None
            stare_harta["lbl_ocupate"] = None
            stare_harta["lbl_libere"] = None
            fereastra_harta.destroy()

        fereastra_harta.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(fereastra_harta, text="Parcare", font=("Arial", 16, "bold")).pack(pady=(10, 4))

        cadru_status = tk.Frame(fereastra_harta)
        cadru_status.pack(pady=(0, 8))

        lbl_ocupate = tk.Label(cadru_status, text="", font=("Arial", 10, "bold"), fg="#c0392b")
        lbl_ocupate.pack(side=tk.LEFT, padx=15)

        lbl_libere = tk.Label(cadru_status, text="", font=("Arial", 10, "bold"), fg="#2980b9")
        lbl_libere.pack(side=tk.LEFT, padx=15)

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
        tk.Label(cadru_legenda, text="Loc ocupat", font=("Arial", 10)).pack(side=tk.LEFT)

        stare_harta["fereastra"] = fereastra_harta
        stare_harta["canvas"] = canvas
        stare_harta["lbl_ocupate"] = lbl_ocupate
        stare_harta["lbl_libere"] = lbl_libere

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
            text="Manual de utilizare - Gestiunea unei parcări",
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
                "numele și prenumele și apasă „Intrare masina”.\n"
                "• Pentru a scoate o mașină: selectează rândul din tabel și apasă „Iesire masina si achitarea platii”.\n"
            )),
            ("titlu", "2. Reguli, validări și tarife orare\n"),
            ("normal", (
                "• Formatul numărului: 1–2 litere, 1–3 cifre, 1–3 litere (ex: B 123 ABC).\n"
                "• Tarife: Autoturism 5.00 lei/oră, Motocicletă 3.00 lei/oră, Dubă 8.00 lei/oră.\n"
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

        tk.Label(fereastra_despre, text="Gestiunea unei parcări", font=("Arial", 14, "bold"), fg="#1f618d").pack(pady=(20, 4))
        tk.Label(fereastra_despre, text="Versiunea 1.0", font=("Arial", 10, "bold"), fg="#555555").pack(pady=(0, 12))
        tk.Label(
            fereastra_despre,
            text="Aplicație pentru evidența locurilor de parcare,\nmonitorizarea în timp real a vehiculelor\nsi calculul automat al tarifelor",
            font=("Arial", 10), justify="center"
        ).pack(padx=20, pady=(0, 18))
        tk.Button(fereastra_despre, text="Închide", command=la_inchidere, width=12, bg="#e0e0e0").pack()
        stare_despre["fereastra"] = fereastra_despre

    def confirma_iesire():
        # Reda sunetul de avertizare si afiseaza pop-up-ul default Windows (cu iconita ?)
        try:
            winsound.MessageBeep(winsound.MB_ICONWARNING)
        except Exception:
            root.bell()

        if messagebox.askyesno("Confirmare iesire", "Ești sigur că vrei să părăsești aplicația?"):
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", confirma_iesire)

    # ---------------- MENIU ----------------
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

    # ---------------- ZONA 1: INTRARE MASINA ----------------
    cadru_intrare = tk.LabelFrame(root, text="Inregistrare intrare vehicul", padx=10, pady=10)
    cadru_intrare.pack(fill=tk.X, padx=10, pady=8)

    tk.Label(cadru_intrare, text="Numar inmatriculare:").grid(row=0, column=0, sticky="w", padx=4, pady=2)
    e_nr = tk.Entry(cadru_intrare, width=18)
    e_nr.grid(row=0, column=1, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Tip vehicul:").grid(row=0, column=2, sticky="w", padx=4, pady=2)
    cb_tip = ttk.Combobox(
        cadru_intrare,
        values=[tip.capitalize() for tip in TARIFE_ORARE.keys()],
        state="readonly",  # Permite doar alegerea din lista predefinita
        width=15
    )
    cb_tip.current(0)  # Selecteaza implicit prima optiune
    cb_tip.grid(row=0, column=3, padx=4, pady=2)

    tk.Label(cadru_intrare, text="Nume:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
    e_nume = tk.Entry(cadru_intrare, width=18)
    e_nume.grid(row=1, column=1, padx=4, pady=4)

    tk.Label(cadru_intrare, text="Prenume:").grid(row=1, column=2, sticky="w", padx=4, pady=4)
    e_prenume = tk.Entry(cadru_intrare, width=18)
    e_prenume.grid(row=1, column=3, padx=4, pady=4)

    tk.Button(
        cadru_intrare, text="Intrare masina", command=intrare_masina, bg="lightgreen", width=16, height=2
    ).grid(row=0, column=4, rowspan=2, padx=14)

    # ---------------- ZONA 2: TABEL MASINI ACTIVE ----------------
    cadru_tabel = tk.Frame(root)
    cadru_tabel.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    tabel = ttk.Treeview(
        cadru_tabel,
        columns=("nr", "tip", "nume", "prenume", "ora_intrare", "data_intrare", "loc"),
        show="headings",  # Afiseaza doar capetele de tabel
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

    # ---------------- ZONA 3: IESIRE, HARTA SI STATISTICI (TIP TABEL) ----------------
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

    incarca_date_initiale()  # Incarca datele salvate la deschiderea aplicatiei
    actualizare_automata()  # Porneste actualizarea periodica

    return root##