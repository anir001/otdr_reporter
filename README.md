# OTDR Reporter

Aplikacja webowa do analizy plików SOR z urządzeń OTDR i generowania raportów pomiarowych.

## Funkcjonalności

- 📁 Upload plików SOR (.sor)
- 📊 Wizualizacja trace OTDR z wykresem
- 📋 Wybór zdarzeń A i B z listy
- 📄 Generowanie raportów HTML
- 📈 Statystyki pomiarów (odległość, strata, nachylenie)

## Wymagania

- Python 3.8+
- Windows 10/11

## Instalacja

1. Uruchom `install.bat`
2. Poczekaj na zainstalowanie zależności

## Uruchomienie

1. Uruchom `run.bat`
2. Otworzy się interfejs webowy w przeglądarce (http://127.0.0.1:7860)

## Obsługa

1. **Upload pliku SOR** - prześlij plik .sor
2. **Wypełnij dane zlecenia**:
   - Job ID
   - Contractor
   - Customer
   - Operator
3. **Wypełnij Origin/End**:
   - Location (A/B)
   - Cable (C1/C2)
   - Fiber (F1)
4. **Wybierz zdarzenia**:
   - Event A (start)
   - Event B (koniec)
5. **Kliknij "Aktualizuj trace"** - zobaczysz wykres
6. **Kliknij "Generuj raport HTML"** - pobierz raport

## Struktura projektu

```
├── app.py                  # Główna aplikacja Gradio
├── sor_parser.py           # Parser plików SOR
├── trace_plotter.py        # Generowanie wykresów
├── report_generator.py     # Generator raportów HTML
├── report_template.html    # Szablon raportu
├── requirements.txt       # Zależności Python
├── install.bat            # Skrypt instalacji
└── run.bat                # Skrypt uruchomienia
```

## Format danych

| Parametr | Opis |
|----------|------|
| Range | Przeliczany na metry |
| Resolution | Zaokrąglane do 3 miejsc |
| Date | Format DD.MM.RRRR |
| Loss | Wartości w dB |
| Slope | Wartości w dB/km |

## Autor

Wygenerowano automatycznie.
