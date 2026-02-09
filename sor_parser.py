"""
Moduł parsowania plików SOR z urządzeń OTDR.
Wykorzystuje bibliotekę pyotdr do ekstrakcji danych z plików .sor
"""

from dataclasses import dataclass, asdict
from typing import Optional
from pyotdr import sorparse


@dataclass
class SorEvent:
    """Reprezentacja pojedynczego zdarzenia w trace OTDR."""
    number: int
    event_type: str
    distance: float
    slope: Optional[float] = None
    splice_loss: Optional[float] = None
    refl_loss: Optional[float] = None
    
    def to_dict(self) -> dict:
        return {
            'Numer': self.number,
            'Typ': self.event_type,
            'Odległość (km)': self.distance,
            'Nachylenie (dB/km)': self.slope if self.slope is not None else '',
            'Strata splicingu (dB)': self.splice_loss if self.splice_loss is not None else '',
            'Strata odbicia (dB)': self.refl_loss if self.refl_loss is not None else ''
        }
    
    def to_dropdown_option(self) -> str:
        """Format opcji dla dropdowna: '1: 0.123 km - splice loss'"""
        type_short = self.event_type.split()[0] if self.event_type else 'Event'
        return f"{self.number}: {self.distance:.3f} km - {type_short}"


@dataclass
class SorData:
    """Wszystkie dane wyekstrahowane z pliku SOR."""
    filename: str
    format_version: str
    wavelength: str
    date_time: str
    num_data_points: int
    pulse_width: str
    sample_spacing: str
    range_km: str
    scaling_factor: float = 1.0  # Dodane do przeskalowania wartości
    backscatter: Optional[str] = None
    index: Optional[str] = None
    resolution: Optional[str] = None
    events: list = None
    distances: list = None
    powers: list = None
    
    def __post_init__(self):
        if self.events is None:
            self.events = []
        if self.distances is None:
            self.distances = []
        if self.powers is None:
            self.powers = []
    
    def to_info_dataframe(self):
        """Zwraca dane do wyświetlenia w tabeli informacyjnej."""
        import pandas as pd
        info_data = [
            {"Parametr": "Nazwa pliku", "Wartość": self.filename},
            {"Parametr": "Format", "Wartość": self.format_version},
            {"Parametr": "Długość fali", "Wartość": self.wavelength},
            {"Parametr": "Data/Czas", "Wartość": self.date_time},
            {"Parametr": "Liczba punktów danych", "Wartość": self.num_data_points},
            {"Parametr": "Szerokość impulsu", "Wartość": self.pulse_width},
            {"Parametr": "Odstęp próbkowania", "Wartość": self.sample_spacing},
            {"Parametr": "Zakres", "Wartość": self.range_km},
        ]
        if self.backscatter:
            info_data.append({"Parametr": "Współczynnik backscatter", "Wartość": self.backscatter})
        if self.index:
            info_data.append({"Parametr": "Współczynnik załamania", "Wartość": self.index})
        if self.resolution:
            info_data.append({"Parametr": "Rozdzielczość", "Wartość": self.resolution})
        return pd.DataFrame(info_data)
    
    def to_events_dataframe(self):
        """Zwraca dane zdarzeń do wyświetlenia w tabeli."""
        import pandas as pd
        events_data = [event.to_dict() for event in self.events]
        if events_data:
            return pd.DataFrame(events_data)
        return pd.DataFrame(columns=['Numer', 'Typ', 'Odległość (km)', 'Nachylenie (dB/km)', 
                                     'Strata splicingu (dB)', 'Strata odbicia (dB)'])
    
    def get_events_for_dropdown(self) -> list:
        """Zwraca listę opcji dla dropdowna zdarzeń."""
        return [event.to_dropdown_option() for event in self.events]
    
    def get_event_by_index(self, index: int) -> Optional[SorEvent]:
        """Pobiera zdarzenie po numerze (1-based index w SOR)."""
        for event in self.events:
            if event.number == index:
                return event
        return None
    
    def calculate_event_pair_stats(self, event_a_idx: int, event_b_idx: int) -> dict:
        """
        Oblicza statystyki między dwoma zdarzeniami.
        
        Args:
            event_a_idx: Indeks zdarzenia A (1-based)
            event_b_idx: Indeks zdarzenia B (1-based)
        
        Returns:
            dict z distance, loss, slope itp.
        """
        event_a = self.get_event_by_index(event_a_idx)
        event_b = self.get_event_by_index(event_b_idx)
        
        if event_a is None or event_b is None:
            return {
                'distance': None,
                'loss_a': None,
                'loss_b': None,
                'total_loss': None,
                'slope': None,
                'error': 'Nie znaleziono jednego ze zdarzeń'
            }
        
        # Oblicz dystans A-B
        distance_ab = abs(event_b.distance - event_a.distance)
        
        # Znajdź wartości mocy (Y) dla zdarzeń z trace
        power_a = self._find_power_at_distance(event_a.distance)
        power_b = self._find_power_at_distance(event_b.distance)
        
        # loss_a i loss_b to wartości power z wykresu
        loss_a = power_a
        loss_b = power_b
        
        # Oblicz tłumienie (różnica A-B)
        total_loss = abs(power_b - power_a) if power_a is not None and power_b is not None else None
        
        # Oblicz nachylenie (slope) = total_loss / distance_ab (dB/km)
        slope = (total_loss / distance_ab) if distance_ab > 0 and total_loss is not None else None
        
        return {
            'distance': distance_ab,
            'loss_a': loss_a,
            'loss_b': loss_b,
            'total_loss': total_loss,
            'slope': slope,
            'event_a': event_a,
            'event_b': event_b,
            'power_a': power_a,
            'power_b': power_b,
            'error': None
        }
    
    def _find_power_at_distance(self, target_distance: float) -> Optional[float]:
        """
        Znajduje wartość mocy dla podanej odległości poprzez interpolację liniową.
        
        Args:
            target_distance: Docelowa odległość w km
            
        Returns:
            Interpolowana wartość mocy lub None
        """
        if not self.distances or not self.powers:
            return None
        
        # Znajdź pozycję gdzie target_distance mieści się między punktami
        prev_dist = None
        prev_power = None
        
        for dist, power in zip(self.distances, self.powers):
            if dist >= target_distance:
                # Znaleźliśmy punkt graniczny
                if prev_dist is not None:
                    # Interpolacja liniowa między poprzednim i obecnym punktem
                    t = (target_distance - prev_dist) / (dist - prev_dist) if dist != prev_dist else 0
                    interpolated_power = prev_power + t * (power - prev_power)
                    return interpolated_power
                else:
                    # target_distance jest mniejsze niż pierwszy punkt
                    return power
            prev_dist = dist
            prev_power = power
        
        # target_distance jest większe niż ostatni punkt
        return prev_power


def parse_sor_file(file_path: str) -> SorData:
    """
    Parsuje plik SOR i zwraca wszystkie dane.
    
    Args:
        file_path: Ścieżka do pliku .sor
    
    Returns:
        SorData: Obiekt z wszystkimi danymi z pliku SOR
    """
    try:
        # Parse the SOR file using pyotdr
        sor_data = sorparse(file_path)
        info = sor_data[1]
        
        gen_params = info.get('GenParams', {})
        fxd_params = info.get('FxdParams', {})
        key_events = info.get('KeyEvents', {})
        
        # Ekstrakcja parametrów
        filename = info.get('filename', 'Brak danych')
        format_version = info.get('format', 'Brak danych')
        wavelength = gen_params.get('wavelength', 'Brak danych')
        date_time = fxd_params.get('date/time', 'Brak danych')
        num_data_points = fxd_params.get('num data points', 'Brak danych')
        pulse_width = fxd_params.get('pulse width', 'Brak danych')
        sample_spacing = fxd_params.get('sample spacing', 'Brak danych')
        range_km = fxd_params.get('range', 'Brak danych')
        backscatter = fxd_params.get('backscatter coeff', None)
        index = fxd_params.get('index', None)
        resolution = fxd_params.get('resolution', None)
        
        # Ekstrakcja scaling_factor z DataPts block (jeśli dostępny)
        scaling_factor = 1.0
        if 'DataPts' in info:
            datapts_params = info['DataPts'].get('_datapts_params', {})
            scaling_factor = datapts_params.get('xscaling', 1.0)
        
        # Ekstrakcja zdarzeń
        events = []
        num_events = key_events.get('num events', 0)
        
        for i in range(1, num_events + 1):
            event = key_events.get(f'event {i}', {})
            events.append(SorEvent(
                number=i,
                event_type=event.get('type', 'Brak danych'),
                distance=float(event.get('distance', 0)),
                slope=event.get('slope'),
                splice_loss=event.get('splice loss'),
                refl_loss=event.get('refl loss')
            ))
        
        # Ekstrakcja danych trace (odległości i moce)
        raw_data = sor_data[2]
        distances = []
        powers = []
        
        for line in raw_data:
            dist, power = map(float, line.strip().split('\t'))
            distances.append(dist)
            powers.append(power)
        
        return SorData(
            filename=filename,
            format_version=format_version,
            wavelength=wavelength,
            date_time=date_time,
            num_data_points=num_data_points,
            pulse_width=pulse_width,
            sample_spacing=sample_spacing,
            range_km=range_km,
            scaling_factor=scaling_factor,
            backscatter=backscatter,
            index=index,
            resolution=resolution,
            events=events,
            distances=distances,
            powers=powers
        )
    
    except Exception as e:
        raise ValueError(f"Błąd podczas parsowania pliku SOR: {str(e)}")
