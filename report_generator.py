"""
Moduł do generowania raportów HTML z danych OTDR.
Wykorzystuje szablon Jinja2 do renderowania raportów.
"""

import math
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from typing import Optional

from sor_parser import SorData, SorEvent
from trace_plotter import create_static_trace_plot, export_fig_to_base64


def safe_float(val, decimals=3):
    """Bezpieczna konwersja na float z formatowaniem."""
    if val is None:
        return ""
    try:
        return f"{float(val):.{decimals}f}"
    except (ValueError, TypeError):
        return str(val)


def format_date_from_sor(date_str: str) -> str:
    """Konwertuje datę z pliku SOR na format dzień.miesiąc.rok."""
    if not date_str:
        return datetime.now().strftime("%d.%m.%Y")
    try:
        # Sprawdź czy to format z sekundami unix
        import re
        unix_match = re.search(r'\((\d+) sec\)', date_str)
        if unix_match:
            unix_ts = int(unix_match.group(1))
            dt = datetime.fromtimestamp(unix_ts)
            return dt.strftime("%d.%m.%Y")
        
        # Próbuj różne formaty daty
        for fmt in ["%a %b %d %H:%M:%S %Y", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d"]:
            try:
                dt = datetime.strptime(date_str, fmt)
                return dt.strftime("%d.%m.%Y")
            except ValueError:
                continue
        # Jeśli nie udało się, zwróć oryginalny format
        return date_str
    except Exception:
        return datetime.now().strftime("%d.%m.%Y")


def format_range_to_meters(range_str: str) -> str:
    """Konwertuje range z km na metry i zaokrągla w górę."""
    if not range_str:
        return ""
    try:
        # Wyciągnij liczbę z stringa lub użyj bezpośrednio
        val = float(range_str)
        meters = val * 1000
        return str(math.ceil(meters))
    except (ValueError, TypeError):
        try:
            import re
            match = re.search(r'([\d.]+)', str(range_str))
            if match:
                km = float(match.group(1))
                meters = km * 1000
                return str(math.ceil(meters))
        except Exception:
            pass
        return str(range_str)


def format_resolution(res_str: str) -> str:
    """Zaokrągla resolution do 3 miejsc po przecinku."""
    if not res_str:
        return ""
    try:
        # Wyciągnij liczbę z stringa lub użyj bezpośrednio
        val = float(res_str)
        return f"{val:.3f}"
    except (ValueError, TypeError):
        try:
            import re
            match = re.search(r'([\d.]+)', str(res_str))
            if match:
                val = float(match.group(1))
                return f"{val:.3f}"
        except Exception:
            pass
        return str(res_str)


def generate_report(sor_data: SorData,
                    form_data: dict,
                    event_a_idx: Optional[int] = None,
                    event_b_idx: Optional[int] = None,
                    event_a_custom_distance: Optional[float] = None,
                    event_b_custom_distance: Optional[float] = None,
                    output_dir: str = "reports") -> str:
    """
    Generuje raport HTML na podstawie danych SOR i formularza.
    
    Args:
        sor_data: Dane z parsera SOR
        form_data: Dane z formularza (job_id, contractor, customer, operator)
        event_a_idx: Indeks zdarzenia A
        event_b_idx: Indeks zdarzenia B
        event_a_custom_distance: Opcjonalna customowa odległość dla Event A
        event_b_custom_distance: Opcjonalna customowa odległość dla Event B
        output_dir: Katalog do zapisu raportów
    
    Returns:
        str: Ścieżka do wygenerowanego pliku HTML
    """
    # Utwórz katalog output jeśli nie istnieje
    os.makedirs(output_dir, exist_ok=True)
    
    # Oblicz statystyki A-B
    stats = sor_data.calculate_event_pair_stats(event_a_idx, event_b_idx)
    
    # Wygeneruj obrazek trace z custom distances
    fig = create_static_trace_plot(
        sor_data, event_a_idx, event_b_idx,
        event_a_custom_distance=event_a_custom_distance,
        event_b_custom_distance=event_b_custom_distance
    )
    trace_base64 = export_fig_to_base64(fig, width=1000, height=400)
    
    # Przygotuj dane dla szablonu
    # Nazwa pliku wyjściowego = nazwa pliku SOR z .html
    sor_filename = sor_data.filename
    if sor_filename.endswith('.sor'):
        output_filename = sor_filename[:-4] + '.html'
    else:
        # Jeśli nazwa nie ma rozszerzenia, dodaj .html
        output_filename = sor_filename + '.html'
    
    # Sanityzacja nazwy pliku (usuń niedozwolone znaki)
    output_filename = "".join(c for c in output_filename if c.isalnum() or c in ('_', '-', '.'))
    
    output_path = os.path.join(output_dir, output_filename)
    
    # Pobierz obiekty zdarzeń
    event_a = stats.get('event_a')
    event_b = stats.get('event_b')
    
    # Nadpisz odległości jeśli podane custom distances
    if event_a_custom_distance is not None and event_a:
        event_a = SorEvent(
            number=event_a.number,
            event_type=event_a.event_type,
            distance=event_a_custom_distance,
            slope=event_a.slope,
            splice_loss=event_a.splice_loss,
            refl_loss=event_a.refl_loss
        )
    
    if event_b_custom_distance is not None and event_b:
        event_b = SorEvent(
            number=event_b.number,
            event_type=event_b.event_type,
            distance=event_b_custom_distance,
            slope=event_b.slope,
            splice_loss=event_b.splice_loss,
            refl_loss=event_b.refl_loss
        )
    
    # Oblicz distance między przesuniętymi zdarzeniami
    custom_distance = None
    if event_a and event_b:
        custom_distance = abs(event_b.distance - event_a.distance)
    
    # Przelicz straty dla przesuniętych pozycji (z interpolacją)
    custom_loss_a = None
    custom_loss_b = None
    custom_total_loss = None
    custom_slope = None
    
    if event_a and event_b:
        power_a = sor_data._find_power_at_distance(event_a.distance)
        power_b = sor_data._find_power_at_distance(event_b.distance)
        custom_loss_a = power_a
        custom_loss_b = power_b
        if power_a is not None and power_b is not None:
            custom_total_loss = abs(power_b - power_a)
            if custom_distance and custom_distance > 0:
                custom_slope = (power_b - power_a) / custom_distance
    
    # Przygotuj dane dla szablonu
    template_data = {
        # Z formularza
        "job_id": form_data.get("job_id", ""),
        "contractor": form_data.get("contractor", ""),
        "customer": form_data.get("customer", ""),
        "operator": form_data.get("operator", ""),
        
        # Z pliku SOR - sformatowane
        "file": sor_data.filename,
        "date": format_date_from_sor(sor_data.date_time),
        "wavelength": sor_data.wavelength,
        "pulse": sor_data.pulse_width,
        "average": sor_data.num_data_points,
        "range": format_range_to_meters(sor_data.range_km),
        "backscatter": sor_data.backscatter or "Auto",
        "index": sor_data.index or "Auto",
        "resolution": format_resolution(sor_data.resolution) if sor_data.resolution else "",
        
        # Origin/End (z formularza)
        "origin_location": form_data.get("origin_location", ""),
        "origin_cable": form_data.get("origin_cable", ""),
        "origin_fiber": form_data.get("origin_fiber", ""),
        "end_location": form_data.get("end_location", ""),
        "end_cable": form_data.get("end_cable", ""),
        "end_fiber": form_data.get("end_fiber", ""),
        
        "comment": form_data.get("comment", ""),
        
        # Trace image jako base64
        "trace_image_base64": trace_base64,
        
        # Statystyki A-B z jednostkami (użyj custom lub oryginalnych)
        "event_a_location": f"{event_a.distance:.3f}" if event_a else "",
        "event_b_location": f"{event_b.distance:.3f}" if event_b else "",
        "event_distance": f"{safe_float(custom_distance if custom_distance else stats.get('distance'))}" if (custom_distance or stats.get('distance')) else "",
        "event_a_loss": f"{safe_float(custom_loss_a if custom_loss_a is not None else stats.get('loss_a'))}" if (custom_loss_a is not None or stats.get('loss_a')) else "",
        "event_b_loss": f"{safe_float(custom_loss_b if custom_loss_b is not None else stats.get('loss_b'))}" if (custom_loss_b is not None or stats.get('loss_b')) else "",
        "event_ab_loss": f"{safe_float(custom_total_loss if custom_total_loss is not None else stats.get('total_loss'))}" if (custom_total_loss is not None or stats.get('total_loss')) else "",
        "event_slope": f"{safe_float(custom_slope, 4) if custom_slope is not None else safe_float(stats.get('slope'), 4)}" if (custom_slope is not None or stats.get('slope')) else "",
    }
    
    # Renderuj szablon
    env = Environment(loader=FileSystemLoader("."))
    template = env.get_template("report_template.html")
    html_content = template.render(**template_data)
    
    # Zapisz plik
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    return output_path


def generate_report_with_external_image(sor_data: SorData,
                                         form_data: dict,
                                         event_a_idx: Optional[int] = None,
                                         event_b_idx: Optional[int] = None,
                                         event_a_custom_distance: Optional[float] = None,
                                         event_b_custom_distance: Optional[float] = None,
                                         output_dir: str = "reports") -> str:
    """
    Generuje raport z zewnętrznym plikiem obrazka (PNG).
    Używa tej metody jeśli base64 nie działa.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Oblicz statystyki A-B
    stats = sor_data.calculate_event_pair_stats(event_a_idx, event_b_idx)
    
    # Nazwa pliku wyjściowego
    sor_filename = sor_data.filename
    if sor_filename.endswith('.sor'):
        output_filename = sor_filename[:-4] + '.html'
    else:
        output_filename = sor_filename + '.html'
    
    output_filename = "".join(c for c in output_filename if c.isalnum() or c in ('_', '-', '.'))
    output_path = os.path.join(output_dir, output_filename)
    
    # Nazwa pliku obrazka
    image_filename = sor_filename
    if image_filename.endswith('.sor'):
        image_filename = image_filename[:-4] + '.png'
    else:
        image_filename += '.png'
    image_path = os.path.join(output_dir, image_filename)
    
    # Wygeneruj obrazek z custom distances
    fig = create_static_trace_plot(
        sor_data, event_a_idx, event_b_idx,
        event_a_custom_distance=event_a_custom_distance,
        event_b_custom_distance=event_b_custom_distance
    )
    
    try:
        fig.write_image(image_path, width=1200, height=600, scale=2)
        trace_image_path = image_filename
    except Exception as e:
        print(f"Ostrzeżenie: Nie można zapisać obrazka PNG: {e}")
        trace_image_path = ""
    
    # Pobierz obiekty zdarzeń
    event_a = stats.get('event_a')
    event_b = stats.get('event_b')
    
    # Nadpisz odległości jeśli podane custom distances
    if event_a_custom_distance is not None and event_a:
        event_a = SorEvent(
            number=event_a.number,
            event_type=event_a.event_type,
            distance=event_a_custom_distance,
            slope=event_a.slope,
            splice_loss=event_a.splice_loss,
            refl_loss=event_a.refl_loss
        )
    
    if event_b_custom_distance is not None and event_b:
        event_b = SorEvent(
            number=event_b.number,
            event_type=event_b.event_type,
            distance=event_b_custom_distance,
            slope=event_b.slope,
            splice_loss=event_b.splice_loss,
            refl_loss=event_b.refl_loss
        )
    
    # Oblicz distance między przesuniętymi zdarzeniami
    custom_distance = None
    if event_a and event_b:
        custom_distance = abs(event_b.distance - event_a.distance)
    
    # Przelicz straty dla przesuniętych pozycji (z interpolacją)
    custom_loss_a = None
    custom_loss_b = None
    custom_total_loss = None
    custom_slope = None
    
    if event_a and event_b:
        power_a = sor_data._find_power_at_distance(event_a.distance)
        power_b = sor_data._find_power_at_distance(event_b.distance)
        custom_loss_a = power_a
        custom_loss_b = power_b
        if power_a is not None and power_b is not None:
            custom_total_loss = abs(power_b - power_a)
            if custom_distance and custom_distance > 0:
                custom_slope = (power_b - power_a) / custom_distance
    
    # Przygotuj dane dla szablonu
    template_data = {
        "job_id": form_data.get("job_id", ""),
        "contractor": form_data.get("contractor", ""),
        "customer": form_data.get("customer", ""),
        "operator": form_data.get("operator", ""),
        "file": sor_data.filename,
        "date": format_date_from_sor(sor_data.date_time),
        "wavelength": sor_data.wavelength,
        "pulse": sor_data.pulse_width,
        "average": sor_data.num_data_points,
        "range": format_range_to_meters(sor_data.range_km),
        "backscatter": sor_data.backscatter or "Auto",
        "index": sor_data.index or "Auto",
        "resolution": format_resolution(sor_data.resolution) if sor_data.resolution else "",
        "origin_location": form_data.get("origin_location", ""),
        "origin_cable": form_data.get("origin_cable", ""),
        "origin_fiber": form_data.get("origin_fiber", ""),
        "end_location": form_data.get("end_location", ""),
        "end_cable": form_data.get("end_cable", ""),
        "end_fiber": form_data.get("end_fiber", ""),
        "comment": form_data.get("comment", ""),
        "trace_image": trace_image_path,
        "event_a_location": f"{event_a.distance:.3f}" if event_a else "",
        "event_b_location": f"{event_b.distance:.3f}" if event_b else "",
        "event_distance": f"{safe_float(custom_distance if custom_distance else stats.get('distance'))}" if (custom_distance or stats.get('distance')) else "",
        "event_a_loss": f"{safe_float(custom_loss_a if custom_loss_a is not None else stats.get('loss_a'))}" if (custom_loss_a is not None or stats.get('loss_a')) else "",
        "event_b_loss": f"{safe_float(custom_loss_b if custom_loss_b is not None else stats.get('loss_b'))}" if (custom_loss_b is not None or stats.get('loss_b')) else "",
        "event_ab_loss": f"{safe_float(custom_total_loss if custom_total_loss is not None else stats.get('total_loss'))}" if (custom_total_loss is not None or stats.get('total_loss')) else "",
        "event_slope": f"{safe_float(custom_slope, 4) if custom_slope is not None else safe_float(stats.get('slope'), 4)}" if (custom_slope is not None or stats.get('slope')) else "",
    }
    
    # Renderuj szablon
    env = Environment(loader=FileSystemLoader("."))
    template = env.get_template("report_template.html")
    html_content = template.render(**template_data)
    
    # Zapisz plik
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    
    return output_path
