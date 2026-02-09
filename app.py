"""
Aplikacja webowa Gradio do analizy plików SOR z urządzeń OTDR.
Użytkownik może:
1. Uploadować plik SOR
2. Wypełnić formularz (job_id, contractor, customer, operator)
3. Wybrać zdarzenia A i B z listy
4. Wyświetlić trace OTDR z zaznaczonymi zdarzeniami
5. Wygenerować raport HTML
"""

import gradio as gr
import pandas as pd
from sor_parser import parse_sor_file, SorData
from trace_plotter import create_trace_plot
from report_generator import generate_report


# Stan aplikacji
app_state = {
    'sor_data': None,
    'events_list': [],
    'filename': '',
    'event_a_offset': 0.0,   # Przesunięcie Event A w km
    'event_b_offset': 0.0,   # Przesunięcie Event B w km
}


def parse_sor(uploaded_file):
    """Parsuje przesłany plik SOR i zwraca dane."""
    if uploaded_file is None:
        # Zwróć puste wartości dla wszystkich komponentów
        empty_df = pd.DataFrame(columns=['Parametr', 'Wartość'])
        empty_events_df = pd.DataFrame(columns=['Numer', 'Typ', 'Odległość (km)', 
                                                'Nachylenie (dB/km)', 'Strata splicingu (dB)', 
                                                'Strata odbicia (dB)'])
        return (empty_df, empty_events_df, 
                gr.update(choices=["-- Wybierz zdarzenie --"]), 
                gr.update(choices=["-- Wybierz zdarzenie --"]),
                "Proszę przesłać plik SOR.", None)
    
    try:
        # Parse the SOR file
        sor_data = parse_sor_file(uploaded_file.name)
        
        # Przechowaj dane w stanie
        app_state['sor_data'] = sor_data
        app_state['filename'] = sor_data.filename
        
        # Przygotuj dane dla tabel
        info_df = sor_data.to_info_dataframe()
        events_df = sor_data.to_events_dataframe()
        
        # Lista zdarzeń dla dropdownów
        events_list = sor_data.get_events_for_dropdown()
        app_state['events_list'] = events_list
        
        # Aktualizuj dropdowny z gr.update
        dropdown_choices = ["-- Wybierz zdarzenie --"] + events_list
        dropdown_update = gr.update(choices=dropdown_choices)
        
        return (
            info_df,
            events_df,
            dropdown_update,
            dropdown_update,
            None,  # Brak błędu
            sor_data.filename
        )
    
    except Exception as e:
        empty_df = pd.DataFrame(columns=['Parametr', 'Wartość'])
        empty_events_df = pd.DataFrame(columns=['Numer', 'Typ', 'Odległość (km)', 
                                                'Nachylenie (dB/km)', 'Strata splicingu (dB)', 
                                                'Strata odbicia (dB)'])
        return (empty_df, empty_events_df,
                gr.update(choices=["-- Wybierz zdarzenie --"]),
                gr.update(choices=["-- Wybierz zdarzenie --"]),
                f"Błąd podczas przetwarzania pliku SOR: {str(e)}", None)


def safe_float(val, decimals=3):
    """Bezpieczna konwersja na float z formatowaniem."""
    if val is None:
        return "N/A"
    try:
        return f"{float(val):.{decimals}f}"
    except (ValueError, TypeError):
        return str(val) if val else "N/A"


def reset_offsets():
    """Resetuje przesunięcia zdarzeń do zera."""
    app_state['event_a_offset'] = 0.0
    app_state['event_b_offset'] = 0.0
    return 0.0, 0.0


def update_offsets(delta_a: float, delta_b: float):
    """Aktualizuje offsety zdarzeń i zwraca nowe wartości."""
    app_state['event_a_offset'] = app_state.get('event_a_offset', 0.0) + delta_a
    app_state['event_b_offset'] = app_state.get('event_b_offset', 0.0) + delta_b
    return app_state['event_a_offset'], app_state['event_b_offset']


def calculate_stats_with_offsets(sor_data, event_a_idx, event_b_idx, offset_a, offset_b):
    """Oblicza statystyki A-B z uwzględnieniem offsetów i interpolacji."""
    if not event_a_idx or not event_b_idx:
        return "Wybierz zdarzenia A i B aby zobaczyć statystyki."
    
    # Pobierz zdarzenia
    event_a = sor_data.get_event_by_index(event_a_idx)
    event_b = sor_data.get_event_by_index(event_b_idx)
    
    if not event_a or not event_b:
        return "Błąd: nie znaleziono zdarzeń."
    
    # Oblicz pozycje z offsetami
    dist_a = event_a.distance + offset_a
    dist_b = event_b.distance + offset_b
    
    # Oblicz odległość A-B
    distance_ab = abs(dist_b - dist_a)
    
    # Pobierz interpolowane moce na przesuniętych pozycjach
    power_a = sor_data._find_power_at_distance(dist_a)
    power_b = sor_data._find_power_at_distance(dist_b)
    
    # Loss A i B to interpolowane wartości mocy na nowych pozycjach
    loss_a = power_a
    loss_b = power_b
    
    # Całkowita strata = różnica mocy między A i B
    total_loss = abs(power_b - power_a) if power_a is not None and power_b is not None else None
    
    # Nachylenie (dB/km) = total_loss / distance_ab
    slope = None
    if power_a is not None and power_b is not None and distance_ab > 0:
        slope = (power_b - power_a) / distance_ab
    
    offset_text_a = f"[+{offset_a:.3f}]" if offset_a > 0 else f"[{offset_a:.3f}]" if offset_a < 0 else ""
    offset_text_b = f"[+{offset_b:.3f}]" if offset_b > 0 else f"[{offset_b:.3f}]" if offset_b < 0 else ""
    
    return (
        f"Statystyki A-B (z korektą):\n"
        f"Pozycja A: {dist_a:.3f} km {offset_text_a}\n"
        f"Pozycja B: {dist_b:.3f} km {offset_text_b}\n"
        f"Odległość: {distance_ab:.3f} km\n"
        f"Moc A: {safe_float(loss_a)} dB\n"
        f"Moc B: {safe_float(loss_b)} dB\n"
        f"Całkowita strata: {safe_float(total_loss)} dB\n"
        f"Nachylenie: {safe_float(slope, 4)} dB/km"
    )


def update_trace(event_a_choice: str, event_b_choice: str):
    """Aktualizuje wykres trace na podstawie wybranych zdarzeń."""
    sor_data = app_state.get('sor_data')
    if sor_data is None:
        return None, "Proszę najpierw przesłać plik SOR.", 0.0, 0.0
    
    # Parsuj indeksy z wyboru
    event_a_idx = _parse_event_choice(event_a_choice)
    event_b_idx = _parse_event_choice(event_b_choice)
    
    # Pobierz offsety
    offset_a = app_state.get('event_a_offset', 0.0)
    offset_b = app_state.get('event_b_offset', 0.0)
    
    # Oblicz custom distances = base + offset
    event_a_custom_dist = None
    event_b_custom_dist = None
    
    if event_a_idx:
        event_a = sor_data.get_event_by_index(event_a_idx)
        if event_a:
            event_a_custom_dist = event_a.distance + offset_a
    
    if event_b_idx:
        event_b = sor_data.get_event_by_index(event_b_idx)
        if event_b:
            event_b_custom_dist = event_b.distance + offset_b
    
    # Stwórz wykres
    fig = create_trace_plot(
        sor_data, event_a_idx, event_b_idx,
        event_a_custom_distance=event_a_custom_dist,
        event_b_custom_distance=event_b_custom_dist
    )
    
    # Oblicz statystyki A-B jeśli oba wybrane
    stats_text = calculate_stats_with_offsets(sor_data, event_a_idx, event_b_idx, offset_a, offset_b)
    
    return fig, stats_text, offset_a, offset_b


def generate_report_action(job_id: str, contractor: str, customer: str, operator: str,
                           origin_location: str, origin_cable: str, origin_fiber: str,
                           end_location: str, end_cable: str, end_fiber: str,
                           event_a_choice: str, event_b_choice: str):
    """Generuje raport HTML na podstawie danych formularza."""
    sor_data = app_state.get('sor_data')
    if sor_data is None:
        return "Błąd: Brak danych z pliku SOR", None
    
    # Parsuj indeksy
    event_a_idx = _parse_event_choice(event_a_choice)
    event_b_idx = _parse_event_choice(event_b_choice)
    
    # Pobierz offsety
    offset_a = app_state.get('event_a_offset', 0.0)
    offset_b = app_state.get('event_b_offset', 0.0)
    
    # Oblicz custom distances = base + offset
    event_a_custom_dist = None
    event_b_custom_dist = None
    
    if event_a_idx:
        event_a = sor_data.get_event_by_index(event_a_idx)
        if event_a:
            event_a_custom_dist = event_a.distance + offset_a
    
    if event_b_idx:
        event_b = sor_data.get_event_by_index(event_b_idx)
        if event_b:
            event_b_custom_dist = event_b.distance + offset_b
    
    # Przygotuj dane formularza
    form_data = {
        "job_id": job_id,
        "contractor": contractor,
        "customer": customer,
        "operator": operator,
        "origin_location": origin_location,
        "origin_cable": origin_cable,
        "origin_fiber": origin_fiber,
        "end_location": end_location,
        "end_cable": end_cable,
        "end_fiber": end_fiber,
    }
    
    try:
        # Wygeneruj raport z custom distances
        output_path = generate_report(
            sor_data, form_data, event_a_idx, event_b_idx,
            event_a_custom_distance=event_a_custom_dist,
            event_b_custom_distance=event_b_custom_dist
        )
        
        # Pobierz tylko nazwę pliku z ścieżki
        import os
        filename = os.path.basename(output_path)
        
        # Pokaż DownloadButton z plikiem
        return f"Raport wygenerowany: {output_path}", gr.update(value=output_path, visible=True, label=f"📥 {filename}")
    
    except Exception as e:
        return f"Błąd podczas generowania raportu: {str(e)}", gr.update(visible=False)


def _parse_event_choice(choice: str) -> int:
    """Parsuje wybór z dropdowna i zwraca indeks zdarzenia."""
    if not choice or choice.startswith("--"):
        return None
    try:
        # Format: "1: 0.123 km - splice loss" -> "1"
        return int(choice.split(":")[0].strip())
    except (ValueError, IndexError):
        return None


def create_interface():
    """Tworzy interfejs Gradio."""
    
    with gr.Blocks(title="Parser i wizualizator plików SOR") as demo:
        gr.Markdown("# 📡 Parser i wizualizator plików SOR")
        gr.Markdown("Uploaduj plik SOR, wypełnij dane, wybierz zdarzenia i wygeneruj raport.")
        
        # --- Sekcja 1: Upload pliku SOR ---
        with gr.Row():
            file_input = gr.File(
                label="Prześlij plik SOR", 
                file_types=[".sor"],
                type="filepath"
            )
            submit_button = gr.Button("Przetwórz plik SOR", variant="primary")
        
        filename_output = gr.Textbox(label="Nazwa pliku", visible=False)
        
        # --- Sekcja 2: Formularz danych ---
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 📋 Dane zlecenia")
                job_id_input = gr.Textbox(label="Job ID", placeholder="np. SER-2025-001")
                contractor_input = gr.Textbox(label="Contractor", placeholder="np. AIUT")
                customer_input = gr.Textbox(label="Customer", placeholder="np. Valmet")
                operator_input = gr.Textbox(label="Operator", placeholder="np. Jan Kowalski")
            
            with gr.Column(scale=1):
                gr.Markdown("### 🏁 Origin / End")
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("**Origin**")
                        origin_location_input = gr.Textbox(label="Location", placeholder="np. A", value="A")
                        origin_cable_input = gr.Textbox(label="Cable", placeholder="np. C1", value="C1")
                        origin_fiber_input = gr.Textbox(label="Fiber", placeholder="np. F1", value="F1")
                    with gr.Column():
                        gr.Markdown("**End**")
                        end_location_input = gr.Textbox(label="Location", placeholder="np. B", value="B")
                        end_cable_input = gr.Textbox(label="Cable", placeholder="np. C2", value="C2")
                        end_fiber_input = gr.Textbox(label="Fiber", placeholder="np. F1", value="F1")
            
            with gr.Column(scale=2):
                gr.Markdown("### ℹ️ Informacje o pliku SOR")
                info_table = gr.Dataframe(label="Parametry pliku SOR")
        
        # --- Sekcja 3: Tabela zdarzeń ---
        gr.Markdown("### 📊 Zdarzenia wykryte w trace")
        events_table = gr.Dataframe(label="Tabela zdarzeń")
        
        # --- Sekcja 4: Wybór zdarzeń A i B ---
        with gr.Row():
            with gr.Column():
                event_a_dropdown = gr.Dropdown(
                    label="Zdarzenie A (Start)",
                    choices=["-- Wybierz zdarzenie --"],
                    value="-- Wybierz zdarzenie --",
                    info="Wybierz początkowe zdarzenie dla pomiaru"
                )
            with gr.Column():
                event_b_dropdown = gr.Dropdown(
                    label="Zdarzenie B (Koniec)",
                    choices=["-- Wybierz zdarzenie --"],
                    value="-- Wybierz zdarzenie --",
                    info="Wybierz końcowe zdarzenie dla pomiaru"
                )
        
        with gr.Row():
            update_trace_button = gr.Button("🔄 Aktualizuj trace", variant="secondary")
        
        # --- NOWA SEKCJA: Korekta pozycji zdarzeń ---
        gr.Markdown("### 🎚️ Korekta pozycji zdarzeń")
        with gr.Row():
            with gr.Column():
                gr.Markdown("**Event A**")
                with gr.Row():
                    event_a_minus = gr.Button("◀ -0.001 km", size="sm")
                    event_a_plus = gr.Button("+0.001 km ▶", size="sm")
                event_a_offset_display = gr.Textbox(
                    label="Przesunięcie A", 
                    value="0.000 km", 
                    interactive=False,
                    scale=2
                )
            with gr.Column():
                gr.Markdown("**Event B**")
                with gr.Row():
                    event_b_minus = gr.Button("◀ -0.001 km", size="sm")
                    event_b_plus = gr.Button("+0.001 km ▶", size="sm")
                event_b_offset_display = gr.Textbox(
                    label="Przesunięcie B", 
                    value="0.000 km", 
                    interactive=False,
                    scale=2
                )
        
        with gr.Row():
            reset_offsets_button = gr.Button("🔄 Resetuj przesunięcia", variant="secondary")
        
        # --- Sekcja 5: Trace OTDR ---
        gr.Markdown("### 📈 Trace OTDR")
        trace_plot = gr.Plot(label="Trace OTDR")
        stats_text = gr.Textbox(label="Statystyki A-B", lines=6, interactive=False)
        
        # --- Sekcja 6: Generowanie raportu ---
        with gr.Row():
            generate_button = gr.Button("📄 Generuj raport HTML", variant="primary")
        
        report_status = gr.Textbox(label="Status", interactive=False)
        report_download = gr.DownloadButton(label="📥 Pobierz raport HTML", visible=False)
        
        # --- Obsługa zdarzeń (Callbacks) ---
        
        # 1. Upload i parsowanie pliku - aktualizuje dropdowny z choices
        submit_button.click(
            fn=parse_sor,
            inputs=[file_input],
            outputs=[info_table, events_table, event_a_dropdown, event_b_dropdown, 
                      gr.Textbox(label="Błąd", visible=True), filename_output]
        )
        
        # 2. Aktualizacja trace po wyborze zdarzeń
        update_trace_button.click(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
        
        # 3. Generowanie raportu
        generate_button.click(
            fn=generate_report_action,
            inputs=[job_id_input, contractor_input, customer_input, operator_input,
                    origin_location_input, origin_cable_input, origin_fiber_input,
                    end_location_input, end_cable_input, end_fiber_input,
                    event_a_dropdown, event_b_dropdown],
            outputs=[report_status, report_download]
        )
        
        # --- NOWE: Obsługa przycisków korekty pozycji ---
        
        # Event A -
        event_a_minus.click(
            fn=lambda: update_offsets(-0.001, 0.0),
            outputs=[event_a_offset_display, event_b_offset_display]
        ).then(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
        
        # Event A +
        event_a_plus.click(
            fn=lambda: update_offsets(0.001, 0.0),
            outputs=[event_a_offset_display, event_b_offset_display]
        ).then(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
        
        # Event B -
        event_b_minus.click(
            fn=lambda: update_offsets(0.0, -0.001),
            outputs=[event_a_offset_display, event_b_offset_display]
        ).then(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
        
        # Event B +
        event_b_plus.click(
            fn=lambda: update_offsets(0.0, 0.001),
            outputs=[event_a_offset_display, event_b_offset_display]
        ).then(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
        
        # Reset offsetów
        reset_offsets_button.click(
            fn=reset_offsets,
            outputs=[event_a_offset_display, event_b_offset_display]
        ).then(
            fn=update_trace,
            inputs=[event_a_dropdown, event_b_dropdown],
            outputs=[trace_plot, stats_text, event_a_offset_display, event_b_offset_display]
        )
    
    return demo


# Uruchom aplikację
if __name__ == "__main__":
    demo = create_interface()
    demo.launch(share=False)
