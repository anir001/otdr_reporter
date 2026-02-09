"""
Moduł do generowania wykresów trace OTDR z wykorzystaniem Plotly.
Obsługuje zaznaczanie zdarzeń A i B na wykresie.
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Optional
import base64
from io import BytesIO

from sor_parser import SorData, SorEvent


def create_trace_plot(sor_data: SorData, 
                      event_a_idx: Optional[int] = None, 
                      event_b_idx: Optional[int] = None,
                      show_all_events: bool = True,
                      event_a_custom_distance: Optional[float] = None,
                      event_b_custom_distance: Optional[float] = None) -> go.Figure:
    """
    Tworzy interaktywny wykres trace OTDR.
    
    Args:
        sor_data: Dane z parsera SOR
        event_a_idx: Indeks zdarzenia A do podświetlenia (1-based)
        event_b_idx: Indeks zdarzenia B do podświetlenia (1-based)
        show_all_events: Czy pokazywać wszystkie zdarzenia jako szare linie
        event_a_custom_distance: Opcjonalna customowa odległość dla Event A (dla przesunięć)
        event_b_custom_distance: Opcjonalna customowa odległość dla Event B (dla przesunięć)
    
    Returns:
        go.Figure: Obiekt wykresu Plotly
    """
    distances = sor_data.distances
    powers = sor_data.powers
    events = sor_data.events
    
    # Znajdź zdarzenia A i B
    event_a = sor_data.get_event_by_index(event_a_idx) if event_a_idx else None
    event_b = sor_data.get_event_by_index(event_b_idx) if event_b_idx else None
    
    # Użyj custom distance jeśli podane (dla przesuniętych zdarzeń)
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
    
    # Dla zdarzeń A i B z custom distance, użyj innego koloru
    marker_color_a = 'orange' if event_a_custom_distance is not None else 'green'
    marker_color_b = 'orange' if event_b_custom_distance is not None else 'red'
    
    # Utwórz wykres
    fig = go.Figure()
    
    # Główna linia trace
    fig.add_trace(go.Scatter(
        x=distances,
        y=powers,
        mode='lines',
        name='Trace OTDR',
        line=dict(color='blue', width=1),
        hovertemplate='%{x:.3f} km<br>%{y:.3f} dB'
    ))
    
    # Dodaj markery dla wszystkich zdarzeń (jeśli wymagane)
    if show_all_events and events:
        event_distances = [e.distance for e in events]
        event_powers = [sor_data._find_power_at_distance(e.distance) for e in events]
        
        # Wszystkie zdarzenia jako szare
        fig.add_trace(go.Scatter(
            x=event_distances,
            y=event_powers,
            mode='markers',
            name='Zdarzenia',
            marker=dict(color='gray', size=8, symbol='diamond'),
            hovertemplate='Zdarzenie %{text}<br>%{x:.3f} km<br>%{y:.3f} dB',
            text=[f"{e.number}" for e in events]
        ))
    
    y_top = max(powers) + 3 if powers else -10
    
    # Zdarzenie A - zielony (lub orange jeśli custom) z etykietą "A"
    if event_a:
        power_a = sor_data._find_power_at_distance(event_a.distance)
        fig.add_trace(go.Scatter(
            x=[event_a.distance],
            y=[power_a] if power_a else [None],
            mode='markers',
            name='Event A',
            marker=dict(color=marker_color_a, size=12, symbol='star'),
            hovertemplate=f'Event A<br>%{{x:.3f}} km<br>%{{y:.3f}} dB'
        ))
        # Linia pionowa dla A
        fig.add_vline(
            x=event_a.distance,
            line=dict(color='green', dash='dash', width=2)
        )
        # Etykieta "A" nad linią
        fig.add_annotation(
            x=event_a.distance,
            y=y_top,
            text="<b>A</b>",
            showarrow=False,
            font=dict(size=14, color='green'),
            bgcolor='white',
            bordercolor='green',
            borderwidth=1,
            borderpad=4
        )
    
    # Zdarzenie B - czerwony (lub orange jeśli custom) z etykietą "B"
    if event_b:
        power_b = sor_data._find_power_at_distance(event_b.distance)
        fig.add_trace(go.Scatter(
            x=[event_b.distance],
            y=[power_b] if power_b else [None],
            mode='markers',
            name='Event B',
            marker=dict(color=marker_color_b, size=12, symbol='star'),
            hovertemplate=f'Event B<br>%{{x:.3f}} km<br>%{{y:.3f}} dB'
        ))
        # Linia pionowa dla B
        fig.add_vline(
            x=event_b.distance,
            line=dict(color='red', dash='dash', width=2)
        )
        # Etykieta "B" nad linią
        fig.add_annotation(
            x=event_b.distance,
            y=y_top,
            text="<b>B</b>",
            showarrow=False,
            font=dict(size=14, color='red'),
            bgcolor='white',
            bordercolor='red',
            borderwidth=1,
            borderpad=4
        )
    
    # Podświetl obszar A-B jeśli oba zdarzenia wybrane
    if event_a and event_b:
        start_x = min(event_a.distance, event_b.distance)
        end_x = max(event_a.distance, event_b.distance)
        y_min = min(powers) - 2 if powers else -30
        y_max = max(powers) + 5 if powers else -10
        
        # Dodaj prostokąt podświetlający obszar A-B
        fig.add_vrect(
            x0=start_x,
            x1=end_x,
            fillcolor='yellow',
            opacity=0.1,
            layer='below',
            line_width=0,
            annotation_text=f'A-B: {abs(event_b.distance - event_a.distance):.3f} km',
            annotation_position='inside top',
            annotation_font=dict(size=10)
        )
    
    # Aktualizuj layout
    y_range = [min(powers) - 2, max(powers) + 5] if powers else [-30, -10]
    
    fig.update_layout(
        title='Trace OTDR',
        xaxis_title='km',
        yaxis_title='dB',
        showlegend=True,
        hovermode='closest',
        template='plotly_white',
        yaxis=dict(range=y_range),
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01
        ),
        margin=dict(l=50, r=20, t=50, b=50)
    )
    
    return fig


def export_fig_to_base64(fig: go.Figure, width: int = 1200, height: int = 600) -> str:
    """
    Eksportuje wykres Plotly do base64 PNG.
    
    Args:
        fig: Obiekt wykresu Plotly
        width: Szerokość obrazka
        height: Wysokość obrazka
    
    Returns:
        str: Base64 string obrazka PNG
    """
    try:
        # Spróbuj użyć kaleido (preferowane)
        try:
            img_bytes = fig.to_image(format='png', width=width, height=height, scale=2)
            return base64.b64encode(img_bytes).decode('utf-8')
        except Exception as kaleido_error:
            # Fallback - zapisz tymczasowo i odczytaj
            import tempfile
            import os
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            
            try:
                fig.write_image(tmp_path, width=width, height=height, scale=2)
                with open(tmp_path, 'rb') as f:
                    img_bytes = f.read()
                base64_str = base64.b64encode(img_bytes).decode('utf-8')
                os.unlink(tmp_path)
                return base64_str
            except Exception as write_error:
                print(f"Ostrzeżenie: Nie można eksportować do PNG: {write_error}")
                return ""
    except Exception as e:
        print(f"Błąd podczas eksportu wykresu: {e}")
        return ""


def create_trace_image_html(fig: go.Figure) -> str:
    """
    Tworzy HTML img tag z osadzonym obrazkiem base64.
    
    Args:
        fig: Obiekt wykresu Plotly
    
    Returns:
        str: HTML img tag z base64 src
    """
    base64_img = export_fig_to_base64(fig)
    if base64_img:
        return f'<img src="data:image/png;base64,{base64_img}" style="max-width:100%; max-height:100%;">'
    return '<p>Błąd generowania obrazka</p>'


def create_static_trace_plot(sor_data: SorData, 
                             event_a_idx: Optional[int] = None, 
                             event_b_idx: Optional[int] = None,
                             event_a_custom_distance: Optional[float] = None,
                             event_b_custom_distance: Optional[float] = None) -> go.Figure:
    """
    Tworzy statyczny wykres do eksportu (bez hover).
    Używany do generowania raportu HTML.
    
    Args:
        sor_data: Dane z parsera SOR
        event_a_idx: Indeks zdarzenia A
        event_b_idx: Indeks zdarzenia B
        event_a_custom_distance: Opcjonalna customowa odległość dla Event A
        event_b_custom_distance: Opcjonalna customowa odległość dla Event B
    """
    distances = sor_data.distances
    powers = sor_data.powers
    
    # Pobierz zdarzenia
    event_a = sor_data.get_event_by_index(event_a_idx) if event_a_idx else None
    event_b = sor_data.get_event_by_index(event_b_idx) if event_b_idx else None
    
    # Użyj custom distance jeśli podane (dla przesuniętych zdarzeń)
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
    
    # Dla zdarzeń A i B z custom distance, użyj innego koloru
    marker_color_a = 'orange' if event_a_custom_distance is not None else 'green'
    marker_color_b = 'orange' if event_b_custom_distance is not None else 'red'
    
    fig = go.Figure()
    
    # Główna linia
    fig.add_trace(go.Scatter(
        x=distances,
        y=powers,
        mode='lines',
        name='Trace',
        line=dict(color='blue', width=1)
    ))
    
    y_top = max(powers) + 3 if powers else -10
    
    # Zdarzenie A - zielony (lub orange jeśli custom) z etykietą "A"
    if event_a:
        power_a = sor_data._find_power_at_distance(event_a.distance)
        fig.add_vline(
            x=event_a.distance,
            line=dict(color='green', dash='dash', width=1.5)
        )
        # Etykieta "A" nad linią
        fig.add_annotation(
            x=event_a.distance,
            y=y_top,
            text="<b>A</b>",
            showarrow=False,
            font=dict(size=14, color=marker_color_a),
            bgcolor='white',
            bordercolor=marker_color_a,
            borderwidth=1,
            borderpad=4
        )
    
    # Zdarzenie B - czerwony (lub orange jeśli custom) z etykietą "B"
    if event_b:
        power_b = sor_data._find_power_at_distance(event_b.distance)
        fig.add_vline(
            x=event_b.distance,
            line=dict(color='red', dash='dash', width=1.5)
        )
        # Etykieta "B" nad linią
        fig.add_annotation(
            x=event_b.distance,
            y=y_top,
            text="<b>B</b>",
            showarrow=False,
            font=dict(size=14, color=marker_color_b),
            bgcolor='white',
            bordercolor=marker_color_b,
            borderwidth=1,
            borderpad=4
        )
    
    fig.update_layout(
        xaxis_title='km',
        yaxis_title='dB',
        template='plotly_white',
        yaxis=dict(range=[min(powers) - 2, max(powers) + 5]) if powers else {},
        margin=dict(l=50, r=20, t=20, b=40),
        showlegend=False
    )
    
    return fig
