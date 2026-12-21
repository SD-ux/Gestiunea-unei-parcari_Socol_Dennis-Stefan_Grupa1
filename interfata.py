import math  # Pentru rotunjirea in sus (ceil) la calculul orelor si la impartirea grilei hartii
from datetime import datetime  # Pentru obtinerea datei/orei curente si calculul duratei de stationare
import tkinter as tk  # Biblioteca principala pentru interfata grafica
from tkinter import ttk, messagebox, filedialog  # Widget-uri moderne (tabel, combobox), pop-up-uri si dialog de salvare fisier
import date  # Modulul propriu care gestioneaza validarile si fisierele CSV

# Setari generale ale parcarii - capacitatea maxima a parcarii se poate schimba
CAPACITATE_MAXIMA = 20  # Numarul total de locuri disponibile in parcare
TARIFE_ORARE = {  # Dictionar cu pretul pe ora (in lei) pentru fiecare tip de vehicul
    "autoturism": 5.0,
    "motocicleta": 3.0,
    "duba": 8.0
}
FORMAT_ORA = "%H:%M"  # Format standard pentru ora (ex: 14:30)
FORMAT_DATA = "%d-%m-%Y"  # Format standard pentru data (ex: 21-12-2026)
FORMAT_COMPLET = "%d-%m-%Y %H:%M"  # Format combinat folosit la calculul diferentei de timp


def creeaza_aplicatie():
    # Construieste fereastra principala a aplicatiei de gestiune a parcarii.
    root = tk.Tk()  # Creeaza fereastra principala Tkinter
    root.title("Gestiunea unei parcari")  # Seteaza titlul ferestrei
    root.geometry("850x580")  # Dimensiunea initiala (latime x inaltime)
    root.minsize(780, 500)  # Dimensiunea minima la care utilizatorul poate micsora fereastra

    # Referinte catre ferestrele secundare (pentru a evita deschiderea lor de mai multe ori simultan)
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
        # Extrage valorile de pe randul selectat din tabel
        nr, tip, ora_intrare_str, data_intrare_str, _loc = tabel.item(rand_id)["values"]
        tip_afisat = str(tip).capitalize()  # Prima litera majuscula (ex: Autoturism)

        ora_iesire_dt = datetime.now()  # Momentul actual (considerat ora iesirii)
        ora_iesire_str = ora_iesire_dt.strftime(FORMAT_ORA)
        data_iesire_str = ora_iesire_dt.strftime(FORMAT_DATA)

        # Converteste data si ora intrarii din text in obiect datetime pentru a face scaderea
        ora_intrare_dt = datetime.strptime(f"{data_intrare_str} {ora_intrare_str}", FORMAT_COMPLET)
        secunde = max(0, (ora_iesire_dt - ora_intrare_dt).total_seconds())  # Diferenta totala in secunde
        minute = max(1, int(secunde // 60))  # Minim 1 minut afisat
        ore_taxate = max(1, math.ceil(secunde / 3600))  # Rotunjire in sus la ora intreaga (minim 1 ora)
        tarif_ora = TARIFE_ORARE.get(str(tip).lower(), 5.0)  # Cauta tariful dupa tip (implicit 5.0)
        suma_plata = ore_taxate * tarif_ora  # Calculul final al sumei de plata

        return (
            nr, tip_afisat, ora_intrare_str, data_intrare_str,
            ora_iesire_str, data_iesire_str, minute, ore_taxate, tarif_ora, suma_plata
        )

    def gaseste_primul_loc_liber():
        # Creeaza o multime (set) cu numerele locurilor deja ocupate (ex: {1, 2, 4})
        locuri_ocupate = set()
        for rand in tabel.get_children():  # Parcurge toate randurile active din tabel
            valori = tabel.item(rand)["values"]
            if len(valori) >= 5:
                try:
                    # Scoate prefixul "P" din "P1", "P2" si converteste la numar intreg
                    loc_numar = int(str(valori[4]).upper().replace("P", "").strip())
                    locuri_ocupate.add(loc_numar)
                except ValueError:
                    continue

        # Cauta primul numar de la 1 la CAPACITATE_MAXIMA care nu este in multimea locurilor ocupate
        for loc in range(1, CAPACITATE_MAXIMA + 1):
            if loc not in locuri_ocupate:
                return loc
        return None  # Returneaza None daca parcarea este plina

    def calculeaza_suma_masini_active():
        # Aduna sumele curente ale tuturor vehiculelor care se afla inca in parcare
        total_activ = 0.0
        for rand in tabel.get_children():
            try:
                detalii = calculeaza_detalii_plata(rand)
                total_activ += detalii[9]  # detalii[9] este suma_plata
            except ValueError:
                continue
        return total_activ

    def actualizeaza_statistici():
        # Recalculeaza si actualizeaza textul din cele 4 celule ale tabelului de statistici din dreapta-jos
        ocupate = len(tabel.get_children())  # Numarul de masini din tabel
        libere = CAPACITATE_MAXIMA - ocupate  # Locurile ramase libere

        incasari_totale = date.calculeaza_incasari_totale()  # Totalul din istoric_incasari.csv
        de_incasat_active = calculeaza_suma_masini_active()  # Totalul estimat pentru masinile active

        lbl_ocupate_val.config(text=f"Locuri ocupate: {ocupate} / {CAPACITATE_MAXIMA}")
        lbl_libere_val.config(text=f"Locuri libere: {libere}")
        lbl_incasari_totale.config(text=f"Incasari totale: {incasari_totale:.2f} lei")
        lbl_de_incasat.config(text=f"Parcare activa: {de_incasat_active:.2f} lei")

    def actualizare_automata():
        # Recalculeaza automat sumele in timp real la fiecare 10 secunde (10000 ms)
        actualizeaza_statistici()
        root.after(10000, actualizare_automata)  # Reprogrameaza aceeasi functie peste 10 secunde

    def salveaza_raport_pdf():
        # Importa reportlab abia cand utilizatorul cere export PDF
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
        # Deschide fereastra de dialog in care utilizatorul alege unde salveaza PDF-ul
        cale_fisier = filedialog.asksaveasfilename(
            title="Salveaza datele parcarii (PDF)",
            defaultextension=".pdf",
            filetypes=[("Fisiere PDF", "*.pdf"), ("Toate fisierele", "*.*")],
            initialfile=f"raport_parcare_{acum.strftime('%d-%m-%Y_%H-%M')}.pdf"
        )
        if not cale_fisier:  # Daca utilizatorul a apasat Cancel, oprim functia (nu resetam nimic)
            return

        doc = SimpleDocTemplate(cale_fisier, pagesize=A4)  # Initializeaza documentul PDF format A4
        stiluri = getSampleStyleSheet()  # Stiluri predefinite de text (Title, Normal etc.)
        elemente = []  # Lista de elemente (paragrafe, tabele, spatii) care vor fi desenate in PDF

        elemente.append(Paragraph("Raport Gestiune Parcare", stiluri["Title"]))  # Titlul raportului
        elemente.append(Spacer(1, 10))  # Spatiu vertical de 10 puncte

        # 1. Chenar separat pentru Data generarii si Ora generarii
        tabel_meta = Table(
            [
                [f"Data generarii: {acum.strftime('%d-%m-%Y')}", f"Ora generarii: {acum.strftime('%H:%M')}"]
            ],
            colWidths=[235.5, 235.5]
        )
        tabel_meta.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.75, colors.grey),  # Chenar exterior
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),  # Linie despartitoare interioara
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),  # Fundal gri foarte deschis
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
        date_tabel = [[  # Antetul tabelului
            "Nr. inmatriculare", "Tip vehicul", "Ora intrare",
            "Data intrare", "Loc", "Suma curenta (lei)"
        ]]

        for rand in tabel.get_children():  # Adauga fiecare vehicul activ in tabelul PDF
            valori = tabel.item(rand)["values"]
            if len(valori) >= 5:
                nr, tip, ora_in, data_in, loc = valori[0], valori[1], valori[2], valori[3], valori[4]
                try:
                    detalii = calculeaza_detalii_plata(rand)
                    suma_curenta = f"{detalii[9]:.2f}"
                except ValueError:
                    suma_curenta = "0.00"
                date_tabel.append([str(nr), str(tip).capitalize(), str(ora_in), str(data_in), str(loc), suma_curenta])

        if len(date_tabel) == 1:  # Daca nu exista vehicule in parcare, adauga un mesaj informativ
            date_tabel.append(["Nu exista vehicule active in parcare.", "", "", "", "", ""])

        tabel_pdf = Table(date_tabel, colWidths=[105, 80, 68, 78, 45, 95])
        stil_tabel = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2980b9")),  # Fundal albastru pentru antet
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),  # Text alb in antet
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.75, colors.grey),  # Liniile intregului tabel
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f4")]),  # Randuri alternante
            ("FONTSIZE", (0, 1), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]
        if len(tabel.get_children()) == 0:
            stil_tabel.append(("SPAN", (0, 1), (-1, 1)))  # Uneste celulele pe randul cu mesajul "Nu exista..."
        tabel_pdf.setStyle(TableStyle(stil_tabel))
        elemente.append(tabel_pdf)

        elemente.append(Spacer(1, 16))

        # 3. Chenar separat pentru statistici (cu "Parcare activa")
        incasari_totale = date.calculeaza_incasari_totale()
        de_incasat_active = calculeaza_suma_masini_active()
        ocupate = len(tabel.get_children())

        date_sumar = [
            [Paragraph(f"<b>Locuri ocupate:</b> {ocupate} / {CAPACITATE_MAXIMA}  |  <b>Locuri libere:</b> {CAPACITATE_MAXIMA - ocupate}", stiluri["Normal"])],
            [Paragraph(f"<b>Incasari totale:</b> {incasari_totale:.2f} lei", stiluri["Normal"])],
            [Paragraph(f"<b>Parcare activa:</b> {de_incasat_active:.2f} lei", stiluri["Normal"])],
        ]
        tabel_sumar = Table(date_sumar, colWidths=[471])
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

        doc.build(elemente)  # Scrie efectiv fisierul PDF pe disc

        # Reseteaza doar incasarile totale dupa salvarea PDF-ului
        # (vehiculele active si suma din "Parcare activa" raman neatinse)
        date.reseteaza_istoric()
        actualizeaza_statistici()

    def deseneaza_harta(event=None):
        fereastra = stare_harta["fereastra"]
        canvas = stare_harta["canvas"]
        # Nu face nimic daca fereastra hartii nu este deschisa
        if not fereastra or not fereastra.winfo_exists() or not canvas:
            return

        # Construim un dictionar: {numar_loc: nr_inmatriculare}
        harta_locuri = {}
        for rand in tabel.get_children():
            valori = tabel.item(rand)["values"]
            if len(valori) >= 5:
                try:
                    loc = int(str(valori[4]).upper().replace("P", "").strip())
                    harta_locuri[loc] = str(valori[0])
                except ValueError:
                    continue

        nr_ocupate = len(harta_locuri)
        nr_libere = CAPACITATE_MAXIMA - nr_ocupate

        stare_harta["lbl_ocupate"].config(text=f"Locuri ocupate: {nr_ocupate}")
        stare_harta["lbl_libere"].config(text=f"Locuri libere: {nr_libere}")

        canvas.delete("all")  # Sterge desenul vechi inainte de redesenare

        # Folosim un numar impar de coloane pentru simetrie (mereu exista un mijloc exact)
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

        randuri = math.ceil(CAPACITATE_MAXIMA / coloane)  # Numarul de randuri necesare

        latime_tinta = 820
        inaltime_tinta = 500
        spatiu_gap_x = 12 if coloane >= 7 else 22  # Spatiul orizontal intre locuri
        spatiu_gap_y = 10 if randuri >= 6 else 16  # Spatiul vertical intre randuri
        margine = 20

        # Dreptunghi orientat VERTICAL (inaltimea mai mare decat latimea)
        latime = max(48, min(72, (latime_tinta - 2 * margine - (coloane - 1) * spatiu_gap_x) // coloane))
        inaltime_totala = max(72, min(116, (inaltime_tinta - 2 * margine - (randuri - 1) * spatiu_gap_y) // randuri))
        if inaltime_totala <= latime:
            inaltime_totala = int(latime * 1.45)

        inaltime_loc = int(inaltime_totala * 0.72)  # Partea colorata de sus (P1, P2...)
        inaltime_nr = inaltime_totala - inaltime_loc  # Caseta alba de jos pentru numarul de inmatriculare

        spatiu_x = latime + spatiu_gap_x
        spatiu_y = inaltime_totala + spatiu_gap_y

        # Dimensiunea maxima a grilei (pe un rand complet)
        latime_grila = coloane * latime + (coloane - 1) * spatiu_gap_x
        inaltime_grila = randuri * inaltime_totala + (randuri - 1) * spatiu_gap_y

        # Dimensiunea actuala a canvas-ului
        canvas.update_idletasks()
        cw = max(canvas.winfo_width(), latime_grila + 2 * margine)
        ch = max(canvas.winfo_height(), inaltime_grila + 2 * margine)

        # Centram grila pe verticala
        offset_y = (ch - inaltime_grila) / 2

        font_loc = 8 if latime < 56 else 10
        font_nr = 6 if latime < 58 else 7

        # Deseneaza fiecare loc de parcare pe rand
        for i in range(CAPACITATE_MAXIMA):
            numar_loc = i + 1
            rand = i // coloane
            col = i % coloane

            # Calculam cate locuri sunt pe acest rand si il centram pe mijloc
            nr_pe_rand = min(coloane, CAPACITATE_MAXIMA - rand * coloane)
            latime_rand = nr_pe_rand * latime + (nr_pe_rand - 1) * spatiu_gap_x
            offset_x_rand = (cw - latime_rand) / 2

            x1 = offset_x_rand + col * spatiu_x
            y1 = offset_y + rand * spatiu_y
            x2 = x1 + latime
            y2 = y1 + inaltime_loc
            y3 = y2 + inaltime_nr

            este_ocupat = numar_loc in harta_locuri
            culoare = "#e74c3c" if este_ocupat else "#3498db"  # rosu = ocupat, albastru = liber

            # Dreptunghiul de sus (colorat) cu eticheta locului (P1, P2...)
            canvas.create_rectangle(x1, y1, x2, y2, fill=culoare, outline="#333333", width=1.5)
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2,
                text=f"P{numar_loc}", fill="white", font=("Arial", font_loc, "bold")
            )

            # Dreptunghiul de jos (alb) cu numarul de inmatriculare daca locul e ocupat
            canvas.create_rectangle(x1, y2, x2, y3, fill="#f8f9fa", outline="#333333", width=1.5)
            if este_ocupat:
                canvas.create_text(
                    (x1 + x2) / 2, (y2 + y3) / 2,
                    text=harta_locuri[numar_loc], fill="#333333", font=("Arial", font_nr, "bold")
                )

        # Actualizeaza zona de derulare pentru scrollbar
        canvas.config(scrollregion=(0, 0, cw, ch))

    def actualizeaza_harta_daca_deschisa():
        # Redeseneaza harta automat cand intra/iese o masina (doar daca fereastra e deschisa)
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            deseneaza_harta()

    def salveaza_stare_tabel():
        # Extrage toate randurile din Treeview si le salveaza in parcare_activa.csv
        masini = [list(tabel.item(rand)["values"]) for rand in tabel.get_children()]
        date.salveaza_masini_active(masini)

    def incarca_date_initiale():
        # Goleste tabelul si il reincarca cu datele din parcare_activa.csv
        tabel.delete(*tabel.get_children())
        for masina in date.incarca_masini_active():
            if len(masina) == 5:
                masina[1] = str(masina[1]).capitalize()
                loc_text = str(masina[4]).upper().replace("P", "").strip()
                masina[4] = f"P{loc_text}"
                tabel.insert("", tk.END, values=masina)
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def intrare_masina():
        nr = e_nr.get().strip().upper()  # Preia textul, elimina spatiile inutile si il face majuscule
        tip = cb_tip.get().capitalize()

        if not nr:  # Verifica daca campul numarului este gol
            messagebox.showwarning("Atentie", "Introduceti numarul de inmatriculare.")
            return

        if not date.valideaza_numar_inmatriculare(nr):  # Valideaza formatul cu regex
            messagebox.showerror(
                "Numar invalid",
                "Formatul numarului de inmatriculare este invalid!\n"
            )
            return

        loc_liber = gaseste_primul_loc_liber()  # Aloca automat cel mai mic loc liber
        if loc_liber is None:
            messagebox.showerror("Parcare plina", "Nu mai exista locuri disponibile in parcare.")
            return

        for rand in tabel.get_children():  # Previne inregistrarea dubla a aceleiasi masini
            if tabel.item(rand)["values"][0] == nr:
                messagebox.showwarning("Atentie", f"Vehiculul {nr} se afla deja in parcare.")
                return

        acum = datetime.now()
        ora_intrare = acum.strftime(FORMAT_ORA)
        data_intrare = acum.strftime(FORMAT_DATA)

        tabel.insert("", tk.END, values=(nr, tip, ora_intrare, data_intrare, f"P{loc_liber}"))
        salveaza_stare_tabel()  # Salveaza imediat in CSV
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

        e_nr.delete(0, tk.END)  # Goleste caseta de text dupa inregistrare

    def iesire_masina():
        selectat = tabel.selection()  # Ia ID-ul randului selectat din tabel
        if not selectat:  # Daca nu e nimic selectat, nu face nimic
            return

        try:
            (
                nr, tip, ora_intrare_str, data_intrare_str,
                ora_iesire_str, data_iesire_str, minute, ore_taxate, tarif_ora, suma_plata
            ) = calculeaza_detalii_plata(selectat[0])
        except ValueError:
            messagebox.showerror("Eroare", "Formatul orei sau datei de intrare este invalid.")
            return

        tabel.delete(selectat[0])  # Sterge masina din tabelul activ
        salveaza_stare_tabel()  # Actualizeaza parcare_activa.csv
        date.adauga_in_istoric(  # Adauga tranzactia in istoric_incasari.csv
            nr, tip, ora_intrare_str, data_intrare_str,
            ora_iesire_str, data_iesire_str, ore_taxate, suma_plata
        )
        actualizeaza_statistici()
        actualizeaza_harta_daca_deschisa()

    def arata_harta_parcare():
        # Daca fereastra exista deja, o aduce in fata fara sa deschida una noua
        if stare_harta["fereastra"] and stare_harta["fereastra"].winfo_exists():
            stare_harta["fereastra"].lift()
            deseneaza_harta()
            return

        fereastra_harta = tk.Toplevel(root)  # Creeaza fereastra secundara
        fereastra_harta.title("Harta parcare - Status locuri")
        fereastra_harta.geometry("880x640")
        fereastra_harta.minsize(540, 320)

        def la_inchidere():  # Curata referintele cand utilizatorul apasa X
            stare_harta["fereastra"] = None
            stare_harta["canvas"] = None
            stare_harta["lbl_ocupate"] = None
            stare_harta["lbl_libere"] = None
            fereastra_harta.destroy()

        fereastra_harta.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(
            fereastra_harta,
            text="Parcare",
            font=("Arial", 16, "bold")
        ).pack(pady=(10, 4))

        cadru_status = tk.Frame(fereastra_harta)
        cadru_status.pack(pady=(0, 8))

        lbl_ocupate = tk.Label(
            cadru_status, text="", font=("Arial", 10, "bold"), fg="#c0392b"
        )
        lbl_ocupate.pack(side=tk.LEFT, padx=15)

        lbl_libere = tk.Label(
            cadru_status, text="", font=("Arial", 10, "bold"), fg="#2980b9"
        )
        lbl_libere.pack(side=tk.LEFT, padx=15)

        cadru_canvas = tk.Frame(fereastra_harta)
        cadru_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)

        canvas = tk.Canvas(
            cadru_canvas, bg="white", highlightthickness=1, highlightbackground="#cccccc"
        )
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

        canvas.bind("<Configure>", deseneaza_harta)  # Redeseneaza harta la redimensionarea ferestrei
        deseneaza_harta()

    def deschide_manual_ajutor():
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
            cadru_text,
            wrap=tk.WORD,  # Rupe liniile intre cuvinte, nu in mijlocul lor
            font=("Arial", 10),
            padx=12,
            pady=10,
            bg="#f8f9fa",
            relief="solid",
            borderwidth=1
        )
        scroll = ttk.Scrollbar(cadru_text, orient=tk.VERTICAL, command=text_ajutor.yview)
        text_ajutor.configure(yscrollcommand=scroll.set)

        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text_ajutor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Stiluri pentru titlurile de sectiune si textul normal
        text_ajutor.tag_configure("titlu", font=("Arial", 11, "bold"), foreground="#2980b9", spacing1=8, spacing3=3)
        text_ajutor.tag_configure("normal", font=("Arial", 10), spacing3=4)

        continut = [
            ("titlu", "1. Pașii de bază (Intrare și Ieșire vehicule)\n"),
            ("normal", (
                "• Pentru a înregistra o mașină: completează numărul de înmatriculare, alege tipul "
                "vehiculului și apasă „Intrare mașină”. Aplicația alocă automat primul loc liber (P1, P2, ...).\n"
                "• Pentru a scoate o mașină: selectează rândul din tabel și apasă „Ieșire mașină”. "
                "Locul ei devine liber (albastru pe hartă), iar celelalte mașini rămân pe locurile lor.\n"
            )),
            ("titlu", "2. Reguli, validări și tarife orare\n"),
            ("normal", (
                "• Formatul numărului de înmatriculare: 1–2 litere, 1–3 cifre, 1–3 litere (ex: B 123 ABC).\n"
                "• Tarife orare:\n"
                "   - Autoturism: 5.00 lei / oră\n"
                "   - Motocicletă: 3.00 lei / oră\n"
                "   - Dubă: 8.00 lei / oră\n"
                "• Timpul de staționare se calculează automat și se rotunjește în sus la oră întreagă.\n"
                "• Sumele din „Parcare activă” se actualizează automat la fiecare 10 secunde.\n"
            )),
            ("titlu", "3. Meniuri și butoane\n"),
            ("normal", (
                "• Fișier → Salvează: generează un raport PDF cu data și ora generării, tabelul "
                "vehiculelor active și sumarul financiar.\n"
                "• Fișier → Actualizează: reîncarcă datele direct din parcare_activa.csv și actualizează harta.\n"
                "• Fișier → Ieșire: închide aplicația.\n"
                "• Harta parcare: afișează grafic locurile (albastru = liber, roșu = ocupat) în timp real.\n"
            )),
            ("titlu", "4. Unde se salvează datele\n"),
            ("normal", (
                "• parcare_activa.csv: păstrează mașinile aflate în prezent în parcare și locurile lor.\n"
                "• istoric_incasari.csv: păstrează istoricul complet al vehiculelor ieșite și sumele încasate.\n"
                "Atenție: nu șterge aceste fișiere dacă vrei să păstrezi datele.\n"
            )),
            ("titlu", "5. Rezolvarea erorilor frecvente\n"),
            ("normal", (
                "• Eroare la export PDF („reportlab lipsă”): rulează în terminal comanda:\n"
                "  pip install reportlab\n"
                "• „Număr invalid”: verifică să nu existe caractere speciale și să respecte formatul standard.\n"
            )),
        ]

        for tag, paragraf in continut:
            text_ajutor.insert(tk.END, paragraf, tag)

        text_ajutor.config(state=tk.DISABLED)  # Blocheaza editarea textului de catre utilizator

        tk.Button(
            fereastra_ajutor,
            text="Închide",
            command=la_inchidere,
            width=14,
            bg="#e0e0e0"
        ).pack(pady=(4, 12))

        stare_ajutor["fereastra"] = fereastra_ajutor

    def despre():
        if stare_despre["fereastra"] and stare_despre["fereastra"].winfo_exists():
            stare_despre["fereastra"].lift()
            return

        fereastra_despre = tk.Toplevel(root)
        fereastra_despre.title("Despre")
        fereastra_despre.geometry("420x210")
        fereastra_despre.resizable(False, False)  # Nu permite redimensionarea ferestrei Despre

        def la_inchidere():
            stare_despre["fereastra"] = None
            fereastra_despre.destroy()

        fereastra_despre.protocol("WM_DELETE_WINDOW", la_inchidere)

        tk.Label(
            fereastra_despre,
            text="Gestiunea unei parcări",
            font=("Arial", 14, "bold"),
            fg="#1f618d"
        ).pack(pady=(20, 4))

        tk.Label(
            fereastra_despre,
            text="Versiunea 1.0",
            font=("Arial", 10, "bold"),
            fg="#555555"
        ).pack(pady=(0, 12))

        tk.Label(
            fereastra_despre,
            text=(
                "Aplicație pentru evidența locurilor de parcare,\n"
                "monitorizarea în timp real a vehiculelor \n"
                "si calculul automat al tarifelor"
            ),
            font=("Arial", 10),
            justify="center"
        ).pack(padx=20, pady=(0, 18))

        tk.Button(
            fereastra_despre,
            text="Închide",
            command=la_inchidere,
            width=12,
            bg="#e0e0e0"
        ).pack()

        stare_despre["fereastra"] = fereastra_despre

    # ---------------- MENIU ----------------
    meniu = tk.Menu(root)  # Bara de meniu principala din partea de sus

    m_fisier = tk.Menu(meniu, tearoff=0)  # tearoff=0 elimina linia punctata de detasare a meniului
    m_fisier.add_command(label="Salvează raport", command=salveaza_raport_pdf)
    m_fisier.add_command(label="Actualizează", command=incarca_date_initiale)
    m_fisier.add_separator()  # Linie orizontala de separare in meniu
    m_fisier.add_command(label="Ieșire", command=root.destroy)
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

    tk.Label(cadru_intrare, text="Numar inmatriculare:").grid(row=0, column=0, sticky="w", padx=4)
    e_nr = tk.Entry(cadru_intrare, width=18)  # Caseta de text pentru numarul de inmatriculare
    e_nr.grid(row=0, column=1, padx=4)

    tk.Label(cadru_intrare, text="Tip vehicul:").grid(row=0, column=2, sticky="w", padx=4)
    cb_tip = ttk.Combobox(  # Lista derulanta pentru tipul de vehicul
        cadru_intrare,
        values=[tip.capitalize() for tip in TARIFE_ORARE.keys()],
        state="readonly",  # Impiedica utilizatorul sa scrie manual alt tip
        width=15
    )
    cb_tip.current(0)  # Selecteaza implicit prima optiune (Autoturism)
    cb_tip.grid(row=0, column=3, padx=4)

    tk.Button(
        cadru_intrare, text="Intrare masina", command=intrare_masina, bg="lightgreen", width=15
    ).grid(row=0, column=4, padx=10)

    # ---------------- ZONA 2: TABEL MASINI ACTIVE ----------------
    cadru_tabel = tk.Frame(root)
    cadru_tabel.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    tabel = ttk.Treeview(  # Tabelul principal cu 5 coloane
        cadru_tabel,
        columns=("nr", "tip", "ora_intrare", "data_intrare", "loc"),
        show="headings",  # Afiseaza doar capul de tabel (ascunde coloana goala implicita)
        height=12
    )
    tabel.heading("nr", text="Numar inmatriculare")
    tabel.heading("tip", text="Tip vehicul")
    tabel.heading("ora_intrare", text="Ora intrarii")
    tabel.heading("data_intrare", text="Data intrarii")
    tabel.heading("loc", text="Loc")

    tabel.column("nr", width=190, anchor="center")
    tabel.column("tip", width=150, anchor="center")
    tabel.column("ora_intrare", width=130, anchor="center")
    tabel.column("data_intrare", width=150, anchor="center")
    tabel.column("loc", width=70, anchor="center")
    tabel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scrollbar = ttk.Scrollbar(cadru_tabel, orient=tk.VERTICAL, command=tabel.yview)
    tabel.configure(yscroll=scrollbar.set)  # Leaga bara de derulare de tabel
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # ---------------- ZONA 3: IESIRE, HARTA SI STATISTICI (TIP TABEL) ----------------
    cadru_jos = tk.Frame(root, padx=10, pady=10)
    cadru_jos.pack(fill=tk.X)

    tk.Button(
        cadru_jos, text="Iesire masina si \n achitarea platii", command=iesire_masina, bg="#ffcccc", width=20
    ).pack(side=tk.LEFT)

    tk.Button(
        cadru_jos, text="Harta parcare", command=arata_harta_parcare, bg="#cce5ff", width=16
    ).pack(side=tk.LEFT, padx=12)

    cadru_stats = tk.Frame(cadru_jos, bg="black")  # Fundal negru care formeaza liniile de 1px ale tabelului
    cadru_stats.pack(side=tk.RIGHT)

    # Chenare tip tabel cu linii uniforme de exact 1px peste tot (bd=0 si spatiere din grid)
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

    incarca_date_initiale()  # Populeaza tabelul cu datele salvate la pornirea aplicatiei
    actualizare_automata()  # Porneste actualizarea automata la fiecare 10 secunde

    return root