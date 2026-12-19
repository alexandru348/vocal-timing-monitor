# Asistentul de ritm vocal 0.2.70

Versiune preliminară pentru Max for Live în Ableton Live 12. Interfața este în limba română. Varianta standard îți permite să alegi pistele din propriul proiect.

[Descarcă dispozitivul AMXD](https://github.com/alexandru348/vocal-timing-monitor/releases/download/assistant-v0.2.70/Vocal_Timing_Monitor_Asistent_Ritm_Vocal_Semnal_v0_2_70.amxd) · [Versiunea precedentă](https://github.com/alexandru348/vocal-timing-monitor/releases/tag/assistant-v0.2.69)

## Prima folosire

1. Deschide o copie a proiectului. Încarcă dispozitivul pe o pistă dedicată analizei vocale. Folosește o singură instanță activă. Dispozitivul transmite liniște la ieșire, așa că evită pista Main și pista instrumentalului.
2. Alege microfonul la intrarea pistei de analiză și verifică nivelul în Live. Deschide **Surse și probe**, alege **Intrare live** și verifică intrarea pistei.
3. Apasă **Deschide monitorul**, apoi **Setări**. Alege pista instrumentalului și punctul de preluare, de exemplu **Post Mixer**. Pornește redarea și verifică dacă apar ambele forme de undă când vorbești.
4. Pentru calibrare, lasă REC și **Oprire auto** pe OFF. Redă doar instrumentalul la volumul obișnuit. În **Setări avansate** poți folosi **Măsoară întârzierea**. Dacă schimbi traseul audio, verifică din nou compensarea.
5. Salvează proiectul cu Ctrl+S. La reîncărcare, **Oprire auto** pornește pe OFF.

## Cum citești monitorul

Butonul temei schimbă aspectul dispozitivului și al ambelor ferestre. Pe aceeași axă de șase secunde vezi microfonul în verde turcoaz, grila în auriu și instrumentalul în violet. Mărirea formelor de undă schimbă doar afișajul.

Cercul indică o intrare aproape de grilă, rombul un decalaj moderat, iar triunghiul o depășire a toleranței. O valoare negativă indică o intrare devreme, iar una pozitivă o intrare târzie. Dacă apare **Semnal neclar**, microfonul poate capta și instrumentalul. Verifică sursele înainte să interpretezi rezultatul.

Activează **Urmăresc grila** înainte de înregistrare. După oprire, citește rezumatul și folosește **Devreme** sau **Târziu** pentru a ajunge la măsurile evidențiate în Arrangement. Poți asculta pasajele în buclă.

## Probe și oprire automată

În **Surse și probe**, alege **Probă de frază** pentru a urmări începuturile de sunet timp de 12 secunde. Pentru **Probă de ritm**, setează proiectul la 100 BPM și urmărește cele patru repere vizuale. **Salvează raportul** păstrează local setările și rezultatele, fără înregistrări audio.

Pentru oprire automată, activează **Oprire auto**, pornește REC în Arrangement și apasă **Probă de ritm**. O abatere vocală confirmată dincolo de toleranța de 100 ms și de marja de incertitudine de 35 ms poate opri redarea și înregistrarea. Un avertisment roșu în monitor, luat separat, nu declanșează oprirea. Sunetul difuzoarelor captat de microfon și semnalul saturat pot afecta detectarea.

## Verificări

În Ableton Live 12 Suite pe Windows au fost verificate ambele teme, formele de undă, setările și fereastra **Surse și probe** cu ediția R3 preconfigurată. Varianta standard 0.2.70 păstrează analiza, calibrarea și logica opririi automate din 0.2.69. Detectarea repetabilă cu voce live în varianta publică rămâne de verificat.

Pentru a reconstrui varianta standard, instalează dependențele din `requirements-dev.txt` și rulează `python assistant_ui.py`. Fișierele .amxd și .maxpat apar în `dist/`. Rulează testele cu `python -m unittest discover -s tests`.
